"""LifeLink JSON API (Flask).

Run locally from the CloudSmiths directory:
    python -m backend.app          # http://127.0.0.1:8000

Request lifecycle
-----------------
1. A recipient creates a blood request (group, units, urgency, needed-by date).
2. The server matches available, blood-compatible donors within MATCH_RADIUS_KM
   (nearest first, at most MAX_MATCHES) and creates a pending response for each.
3. Every matched donor gets an in-app notification and an SNS SMS.
4. A donor accepts or rejects. Accepting is the donor's consent to share contact details:
   only then does the recipient receive the donor's phone and location.
5. Enough acceptances fulfil the request; the recipient can also close it.
"""

import logging
import os
import secrets
import sqlite3
from datetime import timedelta

from flask import Blueprint, Flask, abort, jsonify, request, send_from_directory, session
from werkzeug.exceptions import HTTPException

from . import db
from .notifications import create_notification, deliver_sms, map_link
from .security import ROLES, current_session, hash_password, login_user, require_role, verify_password
from .validation import (
    BLOOD_GROUPS,
    MATCH_RADIUS_KM,
    MAX_MATCHES,
    ValidationError,
    clean_availability,
    clean_blood_request,
    clean_donor,
    clean_hospital,
    clean_receiver,
    clean_request_status,
    clean_response_status,
    clean_search_blood_group,
    compatible_donor_groups,
    haversine_km,
    to_e164,
)

CLOUDSMITHS_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FRONTEND_DIST = os.path.join(CLOUDSMITHS_DIR, 'frontend', 'dist')

ROLE_TABLE = {'donor': 'donors', 'receiver': 'receivers', 'hospital': 'hospitals'}
PROFILE_COLUMNS = {
    'donor': ('id', 'name', 'email', 'contact', 'blood_group', 'age', 'latitude', 'longitude',
              'last_donation_month', 'is_available'),
    'receiver': ('id', 'name', 'email', 'contact', 'hospital_name', 'blood_group', 'latitude',
                 'longitude'),
    'hospital': ('id', 'hospital_id', 'name', 'email', 'contact', 'address', 'facility_type',
                 'latitude', 'longitude'),
}

api = Blueprint('api', __name__, url_prefix='/api')
log = logging.getLogger('lifelink')


# ------------------------------------------------------------------ helpers

def _json_body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValidationError('Request body must be a JSON object.')
    return data


def _load_profile(role, user_id):
    row = db.get_db().execute(
        f'SELECT * FROM {ROLE_TABLE[role]} WHERE id = ?', (user_id,)).fetchone()
    if row is None:
        return None
    profile = {col: row[col] for col in PROFILE_COLUMNS[role]}
    if role == 'donor':
        profile['is_available'] = bool(profile['is_available'])
    profile['role'] = role
    return profile


def _current_profile(role):
    _, user_id = current_session()
    return _load_profile(role, user_id)


def _insert(table, values):
    columns = ', '.join(values)
    placeholders = ', '.join('?' for _ in values)
    db.get_db().execute(
        f'INSERT INTO {table} ({columns}) VALUES ({placeholders})', tuple(values.values()))


def _update_profile(role, values):
    _, user_id = current_session()
    assignments = ', '.join(f'{col} = ?' for col in values)
    conn = db.get_db()
    conn.execute(f'UPDATE {ROLE_TABLE[role]} SET {assignments} WHERE id = ?',
                 (*values.values(), user_id))
    conn.commit()
    return _current_profile(role)


def _email_taken(table, email):
    return db.get_db().execute(
        f'SELECT 1 FROM {table} WHERE email = ?', (email,)).fetchone() is not None


def _distance(lat1, lon1, lat2, lon2):
    return round(haversine_km(lat1, lon1, lat2, lon2), 2)


def _compatible_sql(group):
    groups = compatible_donor_groups(group)
    return f'blood_group IN ({", ".join("?" for _ in groups)})', list(groups)


# --------------------------------------------------------------------- auth

@api.get('/health')
def health():
    return jsonify(status='ok')


@api.post('/auth/register/<role>')
def register(role):
    if role not in ROLES:
        return jsonify(error='Unknown account type.'), 404
    data = _json_body()
    table = ROLE_TABLE[role]

    if role == 'donor':
        values = clean_donor(data, with_password=True)
    elif role == 'receiver':
        values = clean_receiver(data, with_password=True)
    else:
        values = clean_hospital(data, with_password=True)

    if _email_taken(table, values['email']):
        return jsonify(error='An account with this email already exists.', field='email'), 409
    if role == 'hospital' and db.get_db().execute(
            'SELECT 1 FROM hospitals WHERE hospital_id = ?', (values['hospital_id'],)).fetchone():
        return jsonify(error='This Hospital ID is already registered.', field='hospital_id'), 409

    values['password'] = hash_password(values['password'])
    try:
        _insert(table, values)
        db.get_db().commit()
    except sqlite3.IntegrityError:
        db.get_db().rollback()
        return jsonify(error='An account with these details already exists.'), 409

    return jsonify(message='Account created. You can log in now.', role=role), 201


@api.post('/auth/login')
def login():
    data = _json_body()
    role = data.get('role')
    email = str(data.get('email') or '').strip().lower()
    password = str(data.get('password') or '')
    if role not in ROLES:
        raise ValidationError('Choose an account type.', 'role')
    if not email or not password:
        raise ValidationError('Email and password are required.')

    conn = db.get_db()
    row = conn.execute(
        f'SELECT id, password FROM {ROLE_TABLE[role]} WHERE email = ?', (email,)).fetchone()
    valid, needs_rehash = verify_password(row['password'], password) if row else (False, False)
    if not valid:
        return jsonify(error='Invalid email or password.'), 401

    if needs_rehash:  # upgrade a legacy SHA-256 hash to the current scheme
        conn.execute(f'UPDATE {ROLE_TABLE[role]} SET password = ? WHERE id = ?',
                     (hash_password(password), row['id']))
        conn.commit()

    login_user(role, row['id'])
    return jsonify(user=_load_profile(role, row['id']))


@api.post('/auth/logout')
def logout():
    session.clear()
    return jsonify(message='Logged out.')


@api.get('/auth/me')
def me():
    role, user_id = current_session()
    if user_id is None or role not in ROLES:
        return jsonify(user=None)
    profile = _load_profile(role, user_id)
    if profile is None:  # account removed while the session was still valid
        session.clear()
        return jsonify(user=None)
    return jsonify(user=profile)


# -------------------------------------------------------------------- donor

@api.get('/donor/profile')
@require_role('donor')
def donor_profile():
    return jsonify(user=_current_profile('donor'))


@api.put('/donor/profile')
@require_role('donor')
def donor_update_profile():
    values = clean_donor(_json_body(), with_password=False)
    return jsonify(user=_update_profile('donor', values))


@api.patch('/donor/availability')
@require_role('donor')
def donor_availability():
    value = clean_availability(_json_body())
    _, user_id = current_session()
    conn = db.get_db()
    conn.execute('UPDATE donors SET is_available = ? WHERE id = ?', (1 if value else 0, user_id))
    conn.commit()
    return jsonify(user=_current_profile('donor'))


@api.get('/donor/requests')
@require_role('donor')
def donor_requests():
    _, user_id = current_session()
    rows = db.get_db().execute('''
        SELECT rs.id, rs.status, rs.distance_km, rs.created_at, rs.responded_at,
               r.id AS request_id, r.blood_group, r.units, r.urgency, r.needed_by, r.notes,
               r.status AS request_status, r.created_at AS requested_at,
               rec.name AS receiver_name, rec.hospital_name, rec.contact AS receiver_contact,
               rec.email AS receiver_email
        FROM request_responses rs
        JOIN blood_requests r ON r.id = rs.request_id
        JOIN receivers rec ON rec.id = r.receiver_id
        WHERE rs.donor_id = ?
        ORDER BY rs.created_at DESC, rs.id DESC
    ''', (user_id,)).fetchall()

    items = []
    for row in rows:
        item = {
            'id': row['id'],
            'status': row['status'],
            'distance_km': row['distance_km'],
            'created_at': row['created_at'],
            'responded_at': row['responded_at'],
            'receiver_name': row['receiver_name'],
            'hospital_name': row['hospital_name'],
            'request': {
                'id': row['request_id'],
                'blood_group': row['blood_group'],
                'units': row['units'],
                'urgency': row['urgency'],
                'needed_by': row['needed_by'],
                'notes': row['notes'],
                'status': row['request_status'],
                'created_at': row['requested_at'],
            },
        }
        # Contact details are only shared once the donor has accepted (consent).
        if row['status'] == 'accepted':
            item['receiver_contact'] = row['receiver_contact']
            item['receiver_email'] = row['receiver_email']
        items.append(item)
    return jsonify(requests=items)


@api.patch('/donor/requests/<int:response_id>')
@require_role('donor')
def donor_respond(response_id):
    status = clean_response_status(_json_body().get('status'))
    _, user_id = current_session()
    conn = db.get_db()
    sms = []

    conn.execute('BEGIN IMMEDIATE')  # serialise concurrent accepts for the same request
    try:
        row = conn.execute('''
            SELECT rs.status, rs.request_id, r.status AS request_status, r.units, r.blood_group,
                   r.receiver_id
            FROM request_responses rs JOIN blood_requests r ON r.id = rs.request_id
            WHERE rs.id = ? AND rs.donor_id = ?
        ''', (response_id, user_id)).fetchone()
        if row is None:
            conn.rollback()
            return jsonify(error='Request not found.'), 404
        if row['status'] != 'pending':
            conn.rollback()
            return jsonify(error=f'You have already {row["status"]} this request.'), 409
        if row['request_status'] != 'open':
            conn.rollback()
            return jsonify(error='This request is no longer open.'), 409

        if status == 'accepted':
            accepted = conn.execute(
                "SELECT COUNT(*) FROM request_responses WHERE request_id = ? AND status = 'accepted'",
                (row['request_id'],)).fetchone()[0]
            if accepted >= row['units']:
                conn.rollback()
                return jsonify(error='Enough donors have already accepted this request.'), 409

            conn.execute("UPDATE request_responses SET status = 'accepted', responded_at = CURRENT_TIMESTAMP"
                         " WHERE id = ?", (response_id,))
            if accepted + 1 >= row['units']:
                conn.execute("UPDATE blood_requests SET status = 'fulfilled' WHERE id = ?",
                             (row['request_id'],))

            donor = conn.execute('SELECT name, contact, latitude, longitude FROM donors WHERE id = ?',
                                 (user_id,)).fetchone()
            receiver = conn.execute('SELECT contact FROM receivers WHERE id = ?',
                                    (row['receiver_id'],)).fetchone()
            text = (f'{donor["name"]} ({row["blood_group"]}) accepted your request. '
                    f'Phone: {donor["contact"]}. Location: {map_link(donor["latitude"], donor["longitude"])}')
            create_notification(conn, 'receiver', row['receiver_id'], text, link='/dashboard/receiver')
            phone = to_e164(receiver['contact'])
            if phone:
                sms.append((phone, f'LifeLink: a {row["blood_group"]} donor accepted. Call {donor["contact"]}.'))
        else:
            conn.execute("UPDATE request_responses SET status = 'rejected', responded_at = CURRENT_TIMESTAMP"
                         " WHERE id = ?", (response_id,))
        conn.commit()
    except Exception:
        conn.rollback()
        raise

    deliver_sms(sms)
    return jsonify(id=response_id, status=status)


# ----------------------------------------------------------------- receiver

@api.get('/receiver/profile')
@require_role('receiver')
def receiver_profile():
    return jsonify(user=_current_profile('receiver'))


@api.put('/receiver/profile')
@require_role('receiver')
def receiver_update_profile():
    values = clean_receiver(_json_body(), with_password=False)
    return jsonify(user=_update_profile('receiver', values))


@api.get('/receiver/donors')
@require_role('receiver')
def receiver_search_donors():
    """Search available donors. Pass ``blood_group`` to see only donors who can give to it."""
    me_row = _current_profile('receiver')
    group = clean_search_blood_group(request.args.get('blood_group'))

    clauses, params = ['is_available = 1'], []
    if group:
        sql, values = _compatible_sql(group)
        clauses.append(sql)
        params.extend(values)

    rows = db.get_db().execute(
        f'SELECT id, name, blood_group, age, latitude, longitude, last_donation_month '
        f'FROM donors WHERE {" AND ".join(clauses)}', params).fetchall()
    donors = [{
        'id': row['id'],
        'name': row['name'],
        'blood_group': row['blood_group'],
        'age': row['age'],
        'last_donation_month': row['last_donation_month'],
        'distance_km': _distance(me_row['latitude'], me_row['longitude'], row['latitude'], row['longitude']),
    } for row in rows]
    donors.sort(key=lambda d: d['distance_km'])
    return jsonify(donors=donors[:100], blood_group=group,
                   compatible_groups=list(compatible_donor_groups(group)) if group else None)


@api.get('/receiver/hospitals')
@require_role('receiver')
def receiver_hospitals():
    """Registered hospitals and blood banks near the recipient, nearest first."""
    me_row = _current_profile('receiver')
    rows = db.get_db().execute(
        'SELECT id, name, hospital_id, contact, address, facility_type, latitude, longitude FROM hospitals'
    ).fetchall()
    items = [{
        'id': row['id'],
        'name': row['name'],
        'contact': row['contact'],
        'address': row['address'],
        'facility_type': row['facility_type'],
        'latitude': row['latitude'],
        'longitude': row['longitude'],
        'distance_km': _distance(me_row['latitude'], me_row['longitude'], row['latitude'], row['longitude']),
    } for row in rows]
    items.sort(key=lambda h: h['distance_km'])
    return jsonify(hospitals=items[:50])


@api.post('/receiver/requests')
@require_role('receiver')
def receiver_create_request():
    payload = clean_blood_request(_json_body())
    _, user_id = current_session()
    me_row = _current_profile('receiver')
    conn = db.get_db()
    sql, group_values = _compatible_sql(payload['blood_group'])
    sms = []

    conn.execute('BEGIN IMMEDIATE')
    try:
        cursor = conn.execute(
            '''INSERT INTO blood_requests
               (receiver_id, blood_group, units, urgency, needed_by, notes, latitude, longitude)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)''',
            (user_id, payload['blood_group'], payload['units'], payload['urgency'],
             payload['needed_by'], payload['notes'], me_row['latitude'], me_row['longitude']))
        request_id = cursor.lastrowid

        candidates = conn.execute(
            f'SELECT id, name, blood_group, contact, latitude, longitude FROM donors '
            f'WHERE is_available = 1 AND {sql}', group_values).fetchall()
        matches = []
        for donor in candidates:
            km = _distance(me_row['latitude'], me_row['longitude'], donor['latitude'], donor['longitude'])
            if km <= MATCH_RADIUS_KM:
                matches.append((km, donor))
        matches.sort(key=lambda item: item[0])
        matches = matches[:MAX_MATCHES]

        urgent = payload['urgency'] != 'normal'
        for km, donor in matches:
            conn.execute('INSERT INTO request_responses (request_id, donor_id, distance_km) VALUES (?, ?, ?)',
                         (request_id, donor['id'], km))
            text = (f'{"URGENT: " if urgent else ""}{payload["units"]} unit(s) of {payload["blood_group"]} needed at '
                    f'{me_row["hospital_name"]}, about {km:.1f} km away. Open LifeLink to accept or decline.')
            create_notification(conn, 'donor', donor['id'], text, link='/dashboard/donor')
            phone = to_e164(donor['contact'])
            if phone:
                sms.append((phone, f'LifeLink: {text}'))
        conn.commit()
    except Exception:
        conn.rollback()
        raise

    deliver_sms(sms)
    return jsonify(id=request_id, matched=len(matches),
                   message=(f'Request created. {len(matches)} compatible donor(s) nearby were notified.'
                            if matches else
                            'Request created, but no compatible donors are available within '
                            f'{MATCH_RADIUS_KM:.0f} km right now.')), 201


@api.get('/receiver/requests')
@require_role('receiver')
def receiver_requests():
    _, user_id = current_session()
    conn = db.get_db()
    requests_rows = conn.execute(
        'SELECT * FROM blood_requests WHERE receiver_id = ? ORDER BY created_at DESC, id DESC',
        (user_id,)).fetchall()
    response_rows = conn.execute('''
        SELECT rs.id, rs.request_id, rs.status, rs.distance_km, rs.responded_at,
               d.id AS donor_id, d.name, d.blood_group, d.contact, d.email, d.latitude, d.longitude
        FROM request_responses rs
        JOIN donors d ON d.id = rs.donor_id
        JOIN blood_requests r ON r.id = rs.request_id
        WHERE r.receiver_id = ?
        ORDER BY rs.distance_km
    ''', (user_id,)).fetchall()

    by_request = {}
    for row in response_rows:
        item = {
            'id': row['id'],
            'status': row['status'],
            'distance_km': row['distance_km'],
            'donor_name': row['name'],
            'donor_blood_group': row['blood_group'],
        }
        if row['status'] == 'accepted':  # shared only after the donor's consent (acceptance)
            item.update(donor_contact=row['contact'], donor_email=row['email'],
                        donor_location=map_link(row['latitude'], row['longitude']))
        by_request.setdefault(row['request_id'], []).append(item)

    items = []
    for row in requests_rows:
        responses = by_request.get(row['id'], [])
        items.append({
            'id': row['id'],
            'blood_group': row['blood_group'],
            'units': row['units'],
            'urgency': row['urgency'],
            'needed_by': row['needed_by'],
            'notes': row['notes'],
            'status': row['status'],
            'created_at': row['created_at'],
            'accepted_count': sum(1 for r in responses if r['status'] == 'accepted'),
            'pending_count': sum(1 for r in responses if r['status'] == 'pending'),
            'responses': responses,
        })
    return jsonify(requests=items)


@api.patch('/receiver/requests/<int:request_id>')
@require_role('receiver')
def receiver_update_request(request_id):
    status = clean_request_status(_json_body().get('status'))
    _, user_id = current_session()
    conn = db.get_db()
    row = conn.execute('SELECT status FROM blood_requests WHERE id = ? AND receiver_id = ?',
                       (request_id, user_id)).fetchone()
    if row is None:
        return jsonify(error='Request not found.'), 404
    if row['status'] != 'open':
        return jsonify(error=f'This request is already {row["status"]}.'), 409
    conn.execute('UPDATE blood_requests SET status = ? WHERE id = ?', (status, request_id))
    conn.commit()
    return jsonify(id=request_id, status=status)


# ----------------------------------------------------------------- hospital

@api.get('/hospital/profile')
@require_role('hospital')
def hospital_profile():
    return jsonify(user=_current_profile('hospital'))


@api.put('/hospital/profile')
@require_role('hospital')
def hospital_update_profile():
    values = clean_hospital(_json_body(), with_password=False)
    return jsonify(user=_update_profile('hospital', values))


@api.get('/hospital/donors')
@require_role('hospital')
def hospital_donors():
    """Available donors by blood group. Contact details are deliberately not included:
    they reach a requester only through the donor's acceptance of a request."""
    me_row = _current_profile('hospital')
    group = clean_search_blood_group(request.args.get('blood_group'))
    search = (request.args.get('q') or '').strip()[:100]
    conn = db.get_db()

    clauses, params = ['is_available = 1'], []
    if group:
        clauses.append('blood_group = ?')
        params.append(group)
    if search:
        escaped = search.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')
        clauses.append("name LIKE ? ESCAPE '\\'")
        params.append(f'%{escaped}%')

    rows = conn.execute(
        f'SELECT id, name, blood_group, age, latitude, longitude, last_donation_month '
        f'FROM donors WHERE {" AND ".join(clauses)}', params).fetchall()
    donors = [{
        'id': row['id'],
        'name': row['name'],
        'blood_group': row['blood_group'],
        'age': row['age'],
        'last_donation_month': row['last_donation_month'],
        'distance_km': _distance(me_row['latitude'], me_row['longitude'], row['latitude'], row['longitude']),
    } for row in rows]
    donors.sort(key=lambda d: d['distance_km'])

    counts = {code: 0 for code in BLOOD_GROUPS}
    for row in conn.execute('SELECT blood_group, COUNT(*) AS n FROM donors WHERE is_available = 1 '
                            'GROUP BY blood_group'):
        if row['blood_group'] in counts:
            counts[row['blood_group']] = row['n']
    registered = conn.execute('SELECT COUNT(*) FROM donors').fetchone()[0]
    return jsonify(donors=donors[:200],
                   totals={'available': sum(counts.values()), 'registered': registered, **counts})


# ------------------------------------------------------------ notifications

@api.get('/notifications')
def notifications_list():
    role, user_id = current_session()
    if user_id is None:
        return jsonify(error='Please log in first.'), 401
    conn = db.get_db()
    rows = conn.execute(
        'SELECT id, message, link, created_at, read_at FROM notifications '
        'WHERE user_role = ? AND user_id = ? ORDER BY id DESC LIMIT 30', (role, user_id)).fetchall()
    unread = conn.execute(
        'SELECT COUNT(*) FROM notifications WHERE user_role = ? AND user_id = ? AND read_at IS NULL',
        (role, user_id)).fetchone()[0]
    return jsonify(notifications=[dict(row) for row in rows], unread=unread)


@api.post('/notifications/read')
def notifications_mark_read():
    role, user_id = current_session()
    if user_id is None:
        return jsonify(error='Please log in first.'), 401
    conn = db.get_db()
    conn.execute('UPDATE notifications SET read_at = CURRENT_TIMESTAMP '
                 'WHERE user_role = ? AND user_id = ? AND read_at IS NULL', (role, user_id))
    conn.commit()
    return jsonify(unread=0)


# -------------------------------------------------------------- app factory

def create_app(config=None):
    app = Flask(__name__)
    app.config.update(
        DATABASE=db.default_database_path(),
        SECRET_KEY=os.environ.get('SECRET_KEY') or secrets.token_hex(32),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE='Lax',
        SESSION_COOKIE_SECURE=bool(os.environ.get('VERCEL')),
        PERMANENT_SESSION_LIFETIME=timedelta(days=7),
        MAX_CONTENT_LENGTH=64 * 1024,
    )
    if config:
        app.config.update(config)
    app.json.sort_keys = False

    if not os.environ.get('SECRET_KEY') and not app.config.get('TESTING'):
        log.warning('SECRET_KEY is not set; using a random key. Sessions reset on restart '
                    'and will not be shared between replicas.')

    db.init_db(app.config['DATABASE'])
    app.teardown_appcontext(db.close_db)
    app.register_blueprint(api)

    # Serve the React build from the same origin when it exists (single-port deployments,
    # Docker). On Vercel the CDN serves the static build and this branch is not used.
    if os.path.isdir(FRONTEND_DIST):
        @app.get('/', defaults={'path': ''})
        @app.get('/<path:path>')
        def spa(path):
            if path == 'api' or path.startswith('api/'):
                abort(404)
            if path and os.path.isfile(os.path.join(FRONTEND_DIST, path)):
                return send_from_directory(FRONTEND_DIST, path)
            return send_from_directory(FRONTEND_DIST, 'index.html')

    @app.errorhandler(ValidationError)
    def handle_validation(exc):
        body = {'error': exc.message}
        if exc.field:
            body['field'] = exc.field
        return jsonify(body), 400

    @app.errorhandler(HTTPException)
    def handle_http(exc):
        return jsonify(error=exc.description or exc.name), exc.code

    @app.errorhandler(Exception)
    def handle_unexpected(exc):
        log.exception('Unhandled error: %s', exc)
        return jsonify(error='Something went wrong on the server. Please try again.'), 500

    return app


if __name__ == '__main__':
    create_app().run(host='0.0.0.0', port=int(os.environ.get('PORT', 8000)))
