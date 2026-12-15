"""API tests for the LifeLink backend (run from CloudSmiths/: `pytest`)."""

import sqlite3
from datetime import date, timedelta

import pytest

from backend import app as app_module
from backend.app import create_app
from backend.db import init_db
from backend.validation import haversine_km, to_e164

PASSWORD = "correct-horse-battery"
TOMORROW = (date.today() + timedelta(days=3)).isoformat()

DONOR_A = {  # O+, about 2 km from the receiver
    "name": "Ravi Kumar", "email": "ravi@example.com", "password": PASSWORD,
    "contact": "+91 98765 43210", "blood_group": "O+", "age": 27,
    "latitude": 16.5062, "longitude": 80.6480, "last_donation_month": "2025-06",
}
DONOR_C = {  # O-, about 3 km away, can also give to O+
    "name": "Sana Begum", "email": "sana@example.com", "password": PASSWORD,
    "contact": "9876500011", "blood_group": "O-", "age": 31,
    "latitude": 16.5300, "longitude": 80.6600,
}
DONOR_FAR = {  # O+, about 67 km away: outside the 50 km radius
    "name": "Far Donor", "email": "far@example.com", "password": PASSWORD,
    "contact": "9876500022", "blood_group": "O+", "age": 40,
    "latitude": 15.9, "longitude": 80.6,
}
DONOR_B = {  # AB-, Hyderabad: far away and not compatible with O+
    "name": "Meera Iyer", "email": "meera@example.com", "password": PASSWORD,
    "contact": "9000012345", "blood_group": "AB-", "age": 34,
    "latitude": 17.3850, "longitude": 78.4867,
}
RECEIVER = {
    "name": "Anita Rao", "email": "anita@example.com", "password": PASSWORD,
    "contact": "9123456789", "hospital_name": "City Care Hospital",
    "latitude": 16.5193, "longitude": 80.6305,
}
HOSPITAL = {
    "hospital_id": "HOSP-001", "name": "Sunrise Blood Bank", "email": "bank@example.com",
    "password": PASSWORD, "contact": "0866-2222222", "address": "Benz Circle, Vijayawada",
    "facility_type": "blood_bank", "latitude": 16.5, "longitude": 80.65,
}


@pytest.fixture()
def app(tmp_path, monkeypatch):
    sent = []
    monkeypatch.setattr(app_module, "deliver_sms", lambda messages: sent.extend(messages))
    application = create_app({"TESTING": True, "DATABASE": str(tmp_path / "test.db")})
    application.sms_log = sent
    return application


def register(client, role, payload):
    resp = client.post(f"/api/auth/register/{role}", json=payload)
    assert resp.status_code == 201, resp.get_json()
    return resp


def login(client, role, email, password=PASSWORD):
    return client.post("/api/auth/login", json={"role": role, "email": email, "password": password})


def logged_in(app, role, payload):
    client = app.test_client()
    register(client, role, payload)
    assert login(client, role, payload["email"]).status_code == 200
    return client


def user_id(client):
    return client.get("/api/auth/me").get_json()["user"]["id"]


def create_request(receiver, **overrides):
    body = {"blood_group": "O+", "units": 2, "urgency": "urgent", "needed_by": TOMORROW, "notes": "Ward 4"}
    body.update(overrides)
    return receiver.post("/api/receiver/requests", json=body)


@pytest.fixture()
def world(app):
    w = {
        "donor_a": logged_in(app, "donor", DONOR_A),
        "donor_c": logged_in(app, "donor", DONOR_C),
        "donor_far": logged_in(app, "donor", DONOR_FAR),
        "donor_b": logged_in(app, "donor", DONOR_B),
        "receiver": logged_in(app, "receiver", RECEIVER),
        "hospital": logged_in(app, "hospital", HOSPITAL),
    }
    w["anon"] = app.test_client()
    return w


# ------------------------------------------------------------------ helpers

def test_haversine_and_phone_normalisation():
    assert 240 < haversine_km(16.5062, 80.6480, 17.3850, 78.4867) < 260
    assert to_e164("9876543210") == "+919876543210"
    assert to_e164("+91 98765 43210") == "+919876543210"
    assert to_e164("098765-43210") == "+919876543210"
    assert to_e164("12") is None


# -------------------------------------------------------------- auth & roles

def test_health_and_json_404(app):
    client = app.test_client()
    assert client.get("/api/health").get_json() == {"status": "ok"}
    resp = client.get("/api/does-not-exist")
    assert resp.status_code == 404 and resp.is_json


def test_register_normalises_and_never_returns_password(app):
    client = app.test_client()
    resp = register(client, "donor", {**DONOR_A, "email": "  RAVI@Example.COM "})
    assert "password" not in str(resp.get_json())
    assert login(client, "donor", "ravi@example.com").status_code == 200


def test_duplicate_email_and_hospital_id_conflict(app):
    client = app.test_client()
    register(client, "donor", DONOR_A)
    resp = client.post("/api/auth/register/donor", json=DONOR_A)
    assert resp.status_code == 409 and resp.get_json()["field"] == "email"
    register(client, "hospital", HOSPITAL)
    resp = client.post("/api/auth/register/hospital", json={**HOSPITAL, "email": "other@example.com"})
    assert resp.status_code == 409 and resp.get_json()["field"] == "hospital_id"


def test_hospital_requires_address_and_valid_type(app):
    client = app.test_client()
    resp = client.post("/api/auth/register/hospital", json={**HOSPITAL, "address": ""})
    assert resp.status_code == 400 and resp.get_json()["field"] == "address"
    resp = client.post("/api/auth/register/hospital", json={**HOSPITAL, "facility_type": "clinic"})
    assert resp.status_code == 400 and resp.get_json()["field"] == "facility_type"


def test_receiver_blood_group_is_optional(app):
    client = app.test_client()
    payload = {k: v for k, v in RECEIVER.items()}
    payload.pop("blood_group", None)
    register(client, "receiver", {**payload, "email": "nogroup@example.com"})


def test_login_errors_and_session(app):
    client = app.test_client()
    register(client, "donor", DONOR_A)
    assert login(client, "donor", DONOR_A["email"], "wrong-password").status_code == 401
    assert login(client, "receiver", DONOR_A["email"]).status_code == 401
    resp = login(client, "donor", DONOR_A["email"])
    assert resp.status_code == 200 and resp.get_json()["user"]["role"] == "donor"
    assert client.get("/api/auth/me").get_json()["user"]["email"] == DONOR_A["email"]
    client.post("/api/auth/logout")
    assert client.get("/api/auth/me").get_json() == {"user": None}


def test_legacy_sha256_password_still_logs_in_and_is_upgraded(app):
    import hashlib
    client = app.test_client()
    register(client, "donor", DONOR_A)
    legacy = hashlib.sha256(PASSWORD.encode()).hexdigest()
    conn = sqlite3.connect(app.config["DATABASE"])
    conn.execute("UPDATE donors SET password = ? WHERE email = ?", (legacy, DONOR_A["email"]))
    conn.commit()
    conn.close()

    assert login(client, "donor", DONOR_A["email"]).status_code == 200
    conn = sqlite3.connect(app.config["DATABASE"])
    stored = conn.execute("SELECT password FROM donors WHERE email = ?", (DONOR_A["email"],)).fetchone()[0]
    conn.close()
    assert stored.startswith("scrypt:") or stored.startswith("pbkdf2:")


def test_role_guards(world):
    assert world["anon"].get("/api/receiver/requests").status_code == 401
    resp = world["donor_a"].get("/api/receiver/requests")
    assert resp.status_code == 403
    assert world["receiver"].get("/api/donor/requests").status_code == 403


# ------------------------------------------------------------- donor side

def test_availability_toggle_is_persisted(world):
    donor = world["donor_a"]
    assert donor.get("/api/auth/me").get_json()["user"]["is_available"] is True
    resp = donor.patch("/api/donor/availability", json={"is_available": False})
    assert resp.status_code == 200 and resp.get_json()["user"]["is_available"] is False
    assert donor.patch("/api/donor/availability", json={"is_available": "no"}).status_code == 400


def test_unavailable_donor_is_not_matched(world):
    world["donor_a"].patch("/api/donor/availability", json={"is_available": False})
    resp = create_request(world["receiver"])
    assert resp.status_code == 201
    assert resp.get_json()["matched"] == 1  # only donor C remains


def test_donor_profile_update(world):
    donor = world["donor_a"]
    payload = {"name": "Ravi K", "contact": "9876543210", "blood_group": "B+", "age": 28,
               "latitude": 16.51, "longitude": 80.64, "last_donation_month": ""}
    resp = donor.put("/api/donor/profile", json=payload)
    assert resp.status_code == 200
    assert resp.get_json()["user"]["blood_group"] == "B+"


# ---------------------------------------------------------- request matching

def test_request_matches_compatible_nearby_donors_nearest_first(world, app):
    resp = create_request(world["receiver"])
    assert resp.status_code == 201, resp.get_json()
    body = resp.get_json()
    assert body["matched"] == 2  # A (O+) and C (O-); not Far (too far), not B (incompatible)

    inbox = world["donor_a"].get("/api/donor/requests").get_json()["requests"]
    assert len(inbox) == 1 and inbox[0]["status"] == "pending"
    assert inbox[0]["request"]["urgency"] == "urgent"
    assert inbox[0]["request"]["units"] == 2
    assert "receiver_contact" not in inbox[0]

    far_inbox = world["donor_far"].get("/api/donor/requests").get_json()["requests"]
    assert far_inbox == []
    assert world["donor_b"].get("/api/donor/requests").get_json()["requests"] == []

    listing = world["receiver"].get("/api/receiver/requests").get_json()["requests"][0]
    distances = [r["distance_km"] for r in listing["responses"]]
    assert distances == sorted(distances)
    assert listing["pending_count"] == 2


def test_matched_donors_get_in_app_notifications_and_sms(world, app):
    create_request(world["receiver"])
    inbox = world["donor_a"].get("/api/notifications").get_json()
    assert inbox["unread"] == 1
    assert "O+" in inbox["notifications"][0]["message"]
    assert any(phone == "+919876543210" for phone, _ in app.sms_log)
    assert all(phone != "+919876500022" for phone, _ in app.sms_log)  # far donor not texted

    world["donor_a"].post("/api/notifications/read")
    assert world["donor_a"].get("/api/notifications").get_json()["unread"] == 0


def test_request_validation(world):
    rec = world["receiver"]
    assert create_request(rec, units=0).status_code == 400
    assert create_request(rec, units=11).status_code == 400
    assert create_request(rec, units="two").status_code == 400
    assert create_request(rec, urgency="whenever").status_code == 400
    assert create_request(rec, blood_group="Z+").status_code == 400
    resp = create_request(rec, needed_by="2000-01-01")
    assert resp.status_code == 400 and resp.get_json()["field"] == "needed_by"


def test_request_with_no_donors_still_posts(app):
    receiver = logged_in(app, "receiver", RECEIVER)
    resp = create_request(receiver, blood_group="AB-")
    assert resp.status_code == 201
    assert resp.get_json()["matched"] == 0
    assert "no compatible donors" in resp.get_json()["message"]


# ------------------------------------------------------- accept / consent

def test_contact_is_hidden_until_donor_accepts(world, app):
    create_request(world["receiver"])
    response_id = world["donor_a"].get("/api/donor/requests").get_json()["requests"][0]["id"]

    listing = world["receiver"].get("/api/receiver/requests").get_json()["requests"][0]
    assert all("donor_contact" not in r for r in listing["responses"])

    resp = world["donor_a"].patch(f"/api/donor/requests/{response_id}", json={"status": "accepted"})
    assert resp.status_code == 200

    listing = world["receiver"].get("/api/receiver/requests").get_json()["requests"][0]
    accepted = [r for r in listing["responses"] if r["status"] == "accepted"]
    assert len(accepted) == 1
    assert accepted[0]["donor_contact"] == "+91 98765 43210"
    assert accepted[0]["donor_location"].startswith("https://www.openstreetmap.org/")

    donor_view = world["donor_a"].get("/api/donor/requests").get_json()["requests"][0]
    assert donor_view["receiver_contact"] == "9123456789"

    notes = world["receiver"].get("/api/notifications").get_json()["notifications"]
    assert any("accepted" in n["message"] for n in notes)
    assert any(phone == "+919123456789" for phone, _ in app.sms_log)


def test_decline_keeps_contact_private(world):
    create_request(world["receiver"])
    response_id = world["donor_a"].get("/api/donor/requests").get_json()["requests"][0]["id"]
    assert world["donor_a"].patch(f"/api/donor/requests/{response_id}", json={"status": "rejected"}).status_code == 200
    listing = world["receiver"].get("/api/receiver/requests").get_json()["requests"][0]
    statuses = {r["donor_name"]: r["status"] for r in listing["responses"]}
    assert statuses["Ravi Kumar"] == "rejected"
    assert all("donor_contact" not in r for r in listing["responses"])


def test_cannot_answer_twice_or_someone_elses_request(world):
    create_request(world["receiver"])
    response_id = world["donor_a"].get("/api/donor/requests").get_json()["requests"][0]["id"]
    donor = world["donor_a"]
    assert donor.patch(f"/api/donor/requests/{response_id}", json={"status": "accepted"}).status_code == 200
    assert donor.patch(f"/api/donor/requests/{response_id}", json={"status": "rejected"}).status_code == 409
    assert world["donor_b"].patch(f"/api/donor/requests/{response_id}", json={"status": "accepted"}).status_code == 404
    assert donor.patch(f"/api/donor/requests/{response_id}", json={"status": "maybe"}).status_code == 400


def test_request_fulfils_after_enough_units_and_closes_to_others(world):
    create_request(world["receiver"], units=1)
    ids = {}
    for name, client in (("a", world["donor_a"]), ("c", world["donor_c"])):
        ids[name] = client.get("/api/donor/requests").get_json()["requests"][0]["id"]

    assert world["donor_a"].patch(f"/api/donor/requests/{ids['a']}", json={"status": "accepted"}).status_code == 200
    listing = world["receiver"].get("/api/receiver/requests").get_json()["requests"][0]
    assert listing["status"] == "fulfilled"

    late = world["donor_c"].patch(f"/api/donor/requests/{ids['c']}", json={"status": "accepted"})
    assert late.status_code == 409


def test_receiver_can_cancel_open_request(world):
    create_request(world["receiver"])
    request_id = world["receiver"].get("/api/receiver/requests").get_json()["requests"][0]["id"]
    resp = world["receiver"].patch(f"/api/receiver/requests/{request_id}", json={"status": "cancelled"})
    assert resp.status_code == 200
    response_id = world["donor_a"].get("/api/donor/requests").get_json()["requests"][0]["id"]
    late = world["donor_a"].patch(f"/api/donor/requests/{response_id}", json={"status": "accepted"})
    assert late.status_code == 409
    again = world["receiver"].patch(f"/api/receiver/requests/{request_id}", json={"status": "fulfilled"})
    assert again.status_code == 409


def test_receiver_cannot_change_another_receivers_request(app, world):
    create_request(world["receiver"])
    request_id = world["receiver"].get("/api/receiver/requests").get_json()["requests"][0]["id"]
    other = logged_in(app, "receiver", {**RECEIVER, "email": "other.r@example.com"})
    assert other.patch(f"/api/receiver/requests/{request_id}", json={"status": "cancelled"}).status_code == 404


# ---------------------------------------------------- directories & privacy

def test_receiver_donor_list_hides_contact_and_filters_compatible(world):
    everyone = world["receiver"].get("/api/receiver/donors").get_json()["donors"]
    assert {d["name"] for d in everyone} >= {"Ravi Kumar", "Sana Begum", "Meera Iyer"}
    assert all("contact" not in d and "email" not in d for d in everyone)

    o_plus = world["receiver"].get("/api/receiver/donors?blood_group=O%2B").get_json()
    assert {d["blood_group"] for d in o_plus["donors"]} <= {"O+", "O-"}
    assert o_plus["compatible_groups"] == ["O+", "O-"]
    distances = [d["distance_km"] for d in o_plus["donors"]]
    assert distances == sorted(distances)


def test_hospital_directory_hides_donor_phone_numbers(world):
    body = world["hospital"].get("/api/hospital/donors").get_json()
    assert body["totals"]["registered"] == 4
    assert body["totals"]["available"] == 4
    assert body["totals"]["O+"] == 2
    assert all("contact" not in d for d in body["donors"])
    assert "contact" not in str(body)


def test_hospital_directory_search_escapes_wildcards(world):
    assert world["hospital"].get("/api/hospital/donors?q=%25").get_json()["donors"] == []
    names = [d["name"] for d in world["hospital"].get("/api/hospital/donors?q=ravi").get_json()["donors"]]
    assert names == ["Ravi Kumar"]


def test_nearby_facilities_for_receiver(world, app):
    other_hospital = {**HOSPITAL, "hospital_id": "HOSP-002", "email": "h2@example.com",
                      "name": "Far Hospital", "address": "Guntur main road", "facility_type": "hospital",
                      "latitude": 16.3, "longitude": 80.45}
    logged_in(app, "hospital", other_hospital)
    items = world["receiver"].get("/api/receiver/hospitals").get_json()["hospitals"]
    assert [h["name"] for h in items] == ["Sunrise Blood Bank", "Far Hospital"]
    assert items[0]["facility_type"] == "blood_bank"
    assert items[0]["address"] == "Benz Circle, Vijayawada"


def test_hospital_profile_update_requires_valid_address(world):
    hospital = world["hospital"]
    payload = {"name": "Sunrise Blood Bank", "contact": "0866-2222222", "address": "New Address Road",
               "facility_type": "hospital", "latitude": 16.5, "longitude": 80.65}
    resp = hospital.put("/api/hospital/profile", json=payload)
    assert resp.status_code == 200 and resp.get_json()["user"]["facility_type"] == "hospital"
    resp = hospital.put("/api/hospital/profile", json={**payload, "address": "x"})
    assert resp.status_code == 400


# ------------------------------------------------------------- persistence

def test_legacy_database_is_migrated_in_place(tmp_path):
    path = str(tmp_path / "legacy.db")
    conn = sqlite3.connect(path)
    conn.executescript("""
        CREATE TABLE donors (id INTEGER PRIMARY KEY, name TEXT, email TEXT UNIQUE, password TEXT,
            contact TEXT, blood_group TEXT, age INTEGER, latitude REAL, longitude REAL, last_donation_month TEXT);
        CREATE TABLE receivers (id INTEGER PRIMARY KEY, name TEXT, email TEXT UNIQUE, password TEXT,
            contact TEXT, hospital_name TEXT, latitude REAL, longitude REAL);
        CREATE TABLE hospitals (id INTEGER PRIMARY KEY, hospital_id TEXT UNIQUE, name TEXT, email TEXT UNIQUE,
            password TEXT, contact TEXT, latitude REAL, longitude REAL);
        CREATE TABLE requests (id INTEGER PRIMARY KEY, donor_id INTEGER, receiver_id INTEGER);
        INSERT INTO donors (name, email, password, contact, blood_group, age, latitude, longitude)
            VALUES ('Old Donor', 'old@example.com', 'x', '9876543210', 'O+', 30, 16.5, 80.6);
    """)
    conn.commit()
    conn.close()

    init_db(path)
    init_db(path)  # idempotent

    conn = sqlite3.connect(path)
    donor_cols = {row[1] for row in conn.execute("PRAGMA table_info(donors)")}
    tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    available = conn.execute("SELECT is_available FROM donors").fetchone()[0]
    conn.close()
    assert "is_available" in donor_cols
    assert {"blood_requests", "request_responses", "notifications", "legacy_requests"} <= tables
    assert "requests" not in tables
    assert available == 1
