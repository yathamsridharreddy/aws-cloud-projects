"""LifeSaver JSON API (Flask).

Run locally from the CloudSmiths directory:
    python -m backend.app          # http://127.0.0.1:8000

On Vercel, ``api/index.py`` exposes ``create_app()`` as the serverless handler.
"""

import logging
import os
import secrets
import sqlite3
from datetime import timedelta

from flask import Blueprint, Flask, abort, jsonify, request, send_from_directory, session
from werkzeug.exceptions import HTTPException

from . import db
from .security import ROLES, current_session, hash_password, login_user, require_role, verify_password
from .validation import (
    BLOOD_GROUPS,
    ValidationError,
    clean_donor,
    clean_hospital,
    clean_receiver,
    clean_search_blood_group,
    compatible_donor_groups,
    haversine_km,
)

FRONTEND_DIST = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'frontend', 'dist')

ROLE_TABLE = {'donor': 'donors', 'receiver': 'receivers', 'hospital': 'hospitals'}
PROFILE_COLUMNS = {
    'donor': ('id', 'name', 'email', 'contact', 'blood_group', 'age', 'latitude', 'longitude',
              'last_donation_month'),
    'receiver': ('id', 'name', 'email', 'contact', 'hospital_name', 'blood_group', 'latitude',
                 'longitude'),
    'hospital': ('id', 'hospital_id', 'name', 'email', 'contact', 'latitude', 'longitude'),
}
REQUEST_STATUSES = ('pending', 'accepted', 'rejected')

api = Blueprint('api', __name__, url_prefix='/api')
log = logging.getLogger('lifesaver')


# ------------------------------------------------------------------ helpers

def _json_body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValidationError('Request body must be a JSON object.')
    return data


def _row_to_dict(row, columns):
    return {col: row[col] for col in columns}


def _load_profile(role, user_id):
    row = db.get_db().execute(
        f'SELECT * FROM {ROLE_TABLE[role]} WHERE id = ?', (user_id,)).fetchone()
    if row is None:
        return None
    profile = _row_to_dict(row, PROFILE_COLUMNS[role])
    profile['role'] = role
    return profile


def _insert(table, values):
    columns = ', '.join(values)
    placeholders = ', '.join('?' for _ in values)
    db.get_db().execute(
        f'INSERT INTO {table} ({columns}) VALUES ({placeholders})', tuple(values.values()))


def _email_taken(table, email):
    return db.get_db().execute(
        f'SELECT 1 FROM {table} WHERE email = ?', (email,)).fetchone() is not None


def _distance(lat1, lon1, lat2, lon2):
    return round(haversine_km(lat1, lon1, lat2, lon2), 2)


def _current_profile(role):
    """Profile of the logged-in user, or ``None`` if the account has been deleted."""
    _, user_id = current_session()
    return _load_profile(role, user_id)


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
    if role == 'hospital':
        exists = db.get_db().execute(
            'SELECT 1 FROM hospitals WHERE hospital_id = ?', (values['hospital_id'],)).fetchone()
        if exists:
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
    if profile is None:  # account was removed while the session was still valid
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
    _, user_id = current_session()
    assignments = ', '.join(f'{col} = ?' for col in values)
    db.get_db().execute(f'UPDATE donors SET {assignments} WHERE id = ?',
                        (*values.values(), user_id))
    db.get_db().commit()
    return jsonify(user=_current_profile('donor'))


@api.get('/donor/requests')
@require_role('donor')
def donor_requests():
    _, user_id = current_session()
    rows = db.get_db().execute('''
        SELECT r.id, r.status, r.created_at,
               rec.name AS receiver_name, rec.hospital_name, rec.blood_group AS needed_blood_group,
               rec.contact AS receiver_contact, rec.email AS receiver_email,
               rec.latitude, rec.longitude
        FROM requests r
        JOIN receivers rec ON rec.id = r.receiver_id
        WHERE r.donor_id = ?
        ORDER BY r.created_at DESC, r.id DESC
    ''', (user_id,)).fetchall()
    me_row = _current_profile('donor')
    items = []
    for row in rows:
        item = {
            'id': row['id'],
            'status': row['status'],
            'created_at': row['created_at'],
            'receiver_name': row['receiver_name'],
            'hospital_name': row['hospital_name'],
            'needed_blood_group': row['needed_blood_group'],
            'distance_km': _distance(me_row['latitude'], me_row['longitude'],
                                     row['latitude'], row['longitude']),
        }
        # Contact details are shared only once the donor has accepted.
        if row['status'] == 'accepted':
            item['receiver_contact'] = row['receiver_contact']
            item['receiver_email'] = row['receiver_email']
        items.append(item)
    return jsonify(requests=items)


@api.patch('/donor/requests/<int:request_id>')
@require_role('donor')
def donor_respond(request_id):
    status = _json_body().get('status')
    if status not in ('accepted', 'rejected'):
        raise ValidationError('Status must be "accepted" or "rejected".', 'status')
    _, user_id = current_session()
    conn = db.get_db()
    row = conn.execute('SELECT status FROM requests WHERE id = ? AND donor_id = ?',
                       (request_id, user_id)).fetchone()
    if row is None:
        return jsonify(error='Request not found.'), 404
    if row['status'] != 'pending':
        return jsonify(error=f'This request has already been {row["status"]}.'), 409
    conn.execute('UPDATE requests SET status = ? WHERE id = ?', (status, request_id))
    conn.commit()
    return jsonify(id=request_id, status=status)


# ----------------------------------------------------------------- receiver

@api.get('/receiver/profile')
@require_role('receiver')
def receiver_profile():
    return jsonify(user=_current_profile('receiver'))


@api.put('/receiver/profile')
@require_role('receiver')
def receiver_update_profile():
    values = clean_receiver(_json_body(), with_password=False)
    _, user_id = current_session()
    assignments = ', '.join(f'{col} = ?' for col in values)
    db.get_db().execute(f'UPDATE receivers SET {assignments} WHERE id = ?',
                        (*values.values(), user_id))
    db.get_db().commit()
    return jsonify(user=_current_profile('receiver'))


@api.get('/receiver/donors')
@require_role('receiver')
def receiver_donors():
    """Donors sorted by distance. Compatible donors only, unless ``scope=all``."""
    me_row = _current_profile('receiver')
    _, user_id = current_session()

    scope = request.args.get('scope', 'compatible')
    blood_filter = clean_search_blood_group(request.args.get('blood_group'))
    needed = me_row['blood_group']
    compatible = compatible_donor_groups(needed) if needed else None
    applied_scope = 'compatible' if (scope == 'compatible' and compatible) else 'all'

    clauses, params = [], [user_id]
    if applied_scope == 'compatible':
        clauses.append(f'd.blood_group IN ({", ".join("?" for _ in compatible)})')
        params.extend(compatible)
    if blood_filter:
        clauses.append('d.blood_group = ?')
        params.append(blood_filter)
    where = ('WHERE ' + ' AND '.join(clauses)) if clauses else ''

    rows = db.get_db().execute(f'''
        SELECT d.id, d.name, d.blood_group, d.age, d.latitude, d.longitude,
               d.last_donation_month, r.status AS request_status
        FROM donors d
        LEFT JOIN requests r ON r.donor_id = d.id AND r.receiver_id = ?
        {where}
    ''', params).fetchall()

    donors = [{
        'id': row['id'],
        'name': row['name'],
        'blood_group': row['blood_group'],
        'age': row['age'],
        'last_donation_month': row['last_donation_month'],
        'distance_km': _distance(me_row['latitude'], me_row['longitude'],
                                 row['latitude'], row['longitude']),
        'request_status': row['request_status'],
    } for row in rows]
    donors.sort(key=lambda d: d['distance_km'])
    return jsonify(donors=donors, scope=applied_scope, needed_blood_group=needed,
                   compatible_groups=list(compatible) if compatible else None)


@api.post('/receiver/requests')
@require_role('receiver')
def receiver_send_request():
    data = _json_body()
    donor_id = data.get('donor_id')
    if isinstance(donor_id, bool) or not isinstance(donor_id, int):
        try:
            donor_id = int(donor_id)
        except (TypeError, ValueError):
            raise ValidationError('donor_id must be a whole number.', 'donor_id')

    _, user_id = current_session()
    me_row = _current_profile('receiver')
    conn = db.get_db()
    donor = conn.execute('SELECT id, blood_group FROM donors WHERE id = ?', (donor_id,)).fetchone()
    if donor is None:
        return jsonify(error='Donor not found.'), 404

    compatible = compatible_donor_groups(me_row['blood_group']) if me_row['blood_group'] else None
    if compatible and donor['blood_group'] not in compatible:
        return jsonify(
            error=f'{donor["blood_group"]} donors cannot give to {me_row["blood_group"]} patients.'
        ), 400

    try:
        conn.execute('INSERT INTO requests (donor_id, receiver_id) VALUES (?, ?)',
                     (donor_id, user_id))
        conn.commit()
    except sqlite3.IntegrityError:
        conn.rollback()
        return jsonify(error='You have already sent a request to this donor.'), 409
    return jsonify(message='Request sent.', donor_id=donor_id), 201


@api.get('/receiver/requests')
@require_role('receiver')
def receiver_requests():
    _, user_id = current_session()
    rows = db.get_db().execute('''
        SELECT r.id, r.status, r.created_at, d.id AS donor_id, d.name AS donor_name,
               d.blood_group AS donor_blood_group, d.contact AS donor_contact,
               d.email AS donor_email, d.last_donation_month
        FROM requests r
        JOIN donors d ON d.id = r.donor_id
        WHERE r.receiver_id = ?
        ORDER BY r.created_at DESC, r.id DESC
    ''', (user_id,)).fetchall()
    items = []
    for row in rows:
        item = {
            'id': row['id'],
            'status': row['status'],
            'created_at': row['created_at'],
            'donor_id': row['donor_id'],
            'donor_name': row['donor_name'],
            'donor_blood_group': row['donor_blood_group'],
        }
        if row['status'] == 'accepted':
            item['donor_contact'] = row['donor_contact']
            item['donor_email'] = row['donor_email']
        items.append(item)
    return jsonify(requests=items)


# ----------------------------------------------------------------- hospital

@api.get('/hospital/profile')
@require_role('hospital')
def hospital_profile():
    return jsonify(user=_current_profile('hospital'))


@api.put('/hospital/profile')
@require_role('hospital')
def hospital_update_profile():
    values = clean_hospital(_json_body(), with_password=False)
    _, user_id = current_session()
    assignments = ', '.join(f'{col} = ?' for col in values)
    db.get_db().execute(f'UPDATE hospitals SET {assignments} WHERE id = ?',
                        (*values.values(), user_id))
    db.get_db().commit()
    return jsonify(user=_current_profile('hospital'))


@api.get('/hospital/donors')
@require_role('hospital')
def hospital_donors():
    me_row = _current_profile('hospital')
    blood_filter = clean_search_blood_group(request.args.get('blood_group'))
    search = (request.args.get('q') or '').strip()[:100]
    conn = db.get_db()

    clauses, params = [], []
    if blood_filter:
        clauses.append('blood_group = ?')
        params.append(blood_filter)
    if search:
        escaped = search.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')
        clauses.append("name LIKE ? ESCAPE '\\'")
        params.append(f'%{escaped}%')
    where = ('WHERE ' + ' AND '.join(clauses)) if clauses else ''

    rows = conn.execute(f'''
        SELECT id, name, blood_group, age, contact, latitude, longitude, last_donation_month
        FROM donors {where}
    ''', params).fetchall()
    donors = [{
        'id': row['id'],
        'name': row['name'],
        'blood_group': row['blood_group'],
        'age': row['age'],
        'contact': row['contact'],
        'last_donation_month': row['last_donation_month'],
        'distance_km': _distance(me_row['latitude'], me_row['longitude'],
                                 row['latitude'], row['longitude']),
    } for row in rows]
    donors.sort(key=lambda d: d['distance_km'])

    counts = {group: 0 for group in BLOOD_GROUPS}
    for row in conn.execute('SELECT blood_group, COUNT(*) AS n FROM donors GROUP BY blood_group'):
        if row['blood_group'] in counts:
            counts[row['blood_group']] = row['n']
    return jsonify(donors=donors, totals={'all': sum(counts.values()), **counts})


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
                    'and will not be shared between serverless instances.')

    db.init_db(app.config['DATABASE'])
    app.teardown_appcontext(db.close_db)
    app.register_blueprint(api)

    # When the React build exists, serve it from the same origin so one URL shows the
    # whole site. On Vercel the static build is served by the CDN and this is skipped.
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
