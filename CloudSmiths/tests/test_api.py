import hashlib
import sqlite3

import pytest

from backend.app import create_app
from backend.db import connect

PASSWORD = "correct-horse-battery"

DONOR_A = {  # O+ donor near Vijayawada
    "name": "Ravi Kumar", "email": "ravi@example.com", "password": PASSWORD,
    "contact": "+91 98765 43210", "blood_group": "O+", "age": 27,
    "latitude": 16.5062, "longitude": 80.6480, "last_donation_month": "2025-06",
}
DONOR_B = {  # AB- donor further away (Hyderabad)
    "name": "Meera Iyer", "email": "meera@example.com", "password": PASSWORD,
    "contact": "9000012345", "blood_group": "AB-", "age": 34,
    "latitude": 17.3850, "longitude": 78.4867,
}
RECEIVER = {
    "name": "Anita Rao", "email": "anita@example.com", "password": PASSWORD,
    "contact": "9123456789", "hospital_name": "City Care Hospital",
    "blood_group": "O+", "latitude": 16.5193, "longitude": 80.6305,
}
HOSPITAL = {
    "hospital_id": "HOSP-001", "name": "Sunrise Blood Bank", "email": "bank@example.com",
    "password": PASSWORD, "contact": "0866-2222222", "latitude": 16.5, "longitude": 80.65,
}


@pytest.fixture()
def app(tmp_path):
    return create_app({"TESTING": True, "DATABASE": str(tmp_path / "test.db")})


@pytest.fixture()
def client(app):
    return app.test_client()


def register(client, role, payload):
    resp = client.post(f"/api/auth/register/{role}", json=payload)
    assert resp.status_code == 201, resp.get_json()
    return resp


def login(client, role, email, password=PASSWORD):
    return client.post("/api/auth/login", json={"role": role, "email": email, "password": password})


def logged_in_client(app, role, payload):
    """Return a fresh test client that is logged in as the given account."""
    client = app.test_client()
    register(client, role, payload)
    assert login(client, role, payload["email"]).status_code == 200
    return client


@pytest.fixture()
def world(app):
    """Donor A (O+), donor B (AB-), a receiver needing O+ and a hospital."""
    donor_a = logged_in_client(app, "donor", DONOR_A)
    donor_b = logged_in_client(app, "donor", DONOR_B)
    receiver = logged_in_client(app, "receiver", RECEIVER)
    hospital = logged_in_client(app, "hospital", HOSPITAL)
    donor_a_id = donor_a.get("/api/auth/me").get_json()["user"]["id"]
    donor_b_id = donor_b.get("/api/auth/me").get_json()["user"]["id"]
    return {"donor_a": donor_a, "donor_b": donor_b, "receiver": receiver,
            "hospital": hospital, "donor_a_id": donor_a_id, "donor_b_id": donor_b_id}


# ------------------------------------------------------------------ auth

def test_health(client):
    assert client.get("/api/health").get_json() == {"status": "ok"}


def test_register_normalises_and_hides_password(client):
    resp = register(client, "donor", {**DONOR_A, "email": "  RAVI@Example.COM "})
    assert resp.get_json()["role"] == "donor"
    assert login(client, "donor", "ravi@example.com").status_code == 200


def test_duplicate_email_is_rejected(client):
    register(client, "donor", DONOR_A)
    resp = client.post("/api/auth/register/donor", json=DONOR_A)
    assert resp.status_code == 409
    assert resp.get_json()["field"] == "email"


def test_duplicate_hospital_id_is_rejected(client):
    register(client, "hospital", HOSPITAL)
    resp = client.post("/api/auth/register/hospital",
                       json={**HOSPITAL, "email": "other@example.com"})
    assert resp.status_code == 409
    assert resp.get_json()["field"] == "hospital_id"


def test_password_is_hashed_in_database(app, client):
    register(client, "donor", DONOR_A)
    conn = connect(app.config["DATABASE"])
    stored = conn.execute("SELECT password FROM donors").fetchone()["password"]
    conn.close()
    assert stored != PASSWORD
    assert stored.startswith("scrypt:") or stored.startswith("pbkdf2:")


def test_login_wrong_password_and_unknown_user(client):
    register(client, "donor", DONOR_A)
    assert login(client, "donor", DONOR_A["email"], "wrong-password").status_code == 401
    assert login(client, "donor", "nobody@example.com").status_code == 401


def test_login_wrong_role_does_not_find_account(client):
    register(client, "donor", DONOR_A)
    assert login(client, "receiver", DONOR_A["email"]).status_code == 401


def test_legacy_sha256_password_still_works_and_is_upgraded(app, client):
    legacy = hashlib.sha256(PASSWORD.encode()).hexdigest()
    conn = connect(app.config["DATABASE"])
    conn.execute(
        "INSERT INTO donors (name, email, password, contact, blood_group, age, latitude, longitude)"
        " VALUES ('Old User', 'old@example.com', ?, '9876543210', 'A+', 40, 16.5, 80.6)", (legacy,))
    conn.commit()
    conn.close()

    assert login(client, "donor", "old@example.com").status_code == 200
    conn = connect(app.config["DATABASE"])
    upgraded = conn.execute("SELECT password FROM donors").fetchone()["password"]
    conn.close()
    assert upgraded != legacy
    assert upgraded.startswith(("scrypt:", "pbkdf2:"))


def test_me_and_logout(client):
    assert client.get("/api/auth/me").get_json() == {"user": None}
    register(client, "hospital", HOSPITAL)
    login(client, "hospital", HOSPITAL["email"])
    assert client.get("/api/auth/me").get_json()["user"]["role"] == "hospital"
    client.post("/api/auth/logout")
    assert client.get("/api/auth/me").get_json() == {"user": None}


def test_protected_routes_require_login_and_correct_role(app, world):
    anonymous = app.test_client()
    assert anonymous.get("/api/donor/requests").status_code == 401
    # A donor must not reach receiver or hospital endpoints.
    assert world["donor_a"].get("/api/receiver/donors").status_code == 403
    assert world["donor_a"].get("/api/hospital/donors").status_code == 403


# ------------------------------------------------------------ validation

@pytest.mark.parametrize("override, field", [
    ({"age": 17}, "age"),
    ({"age": "abc"}, "age"),
    ({"blood_group": "C+"}, "blood_group"),
    ({"latitude": 120}, "latitude"),
    ({"contact": "12"}, "contact"),
    ({"password": "short"}, "password"),
    ({"email": "not-an-email"}, "email"),
    ({"last_donation_month": "2999-01"}, "last_donation_month"),
    ({"last_donation_month": "2025-13"}, "last_donation_month"),
])
def test_donor_validation_errors(client, override, field):
    resp = client.post("/api/auth/register/donor", json={**DONOR_A, **override})
    assert resp.status_code == 400
    assert resp.get_json()["field"] == field


def test_non_json_body_is_rejected(client):
    resp = client.post("/api/auth/register/donor", data="hello", content_type="text/plain")
    assert resp.status_code == 400


def test_unknown_role_returns_404(client):
    assert client.post("/api/auth/register/admin", json={}).status_code == 404


# ---------------------------------------------------------------- donor

def test_donor_profile_update(world):
    donor = world["donor_a"]
    resp = donor.put("/api/donor/profile", json={**DONOR_A, "contact": "9999999999", "age": 30,
                                                 "password": "ignored"})
    assert resp.status_code == 200
    assert resp.get_json()["user"]["age"] == 30
    assert donor.get("/api/donor/profile").get_json()["user"]["contact"] == "9999999999"
    # Password is unchanged.
    assert login(world["donor_a"].application.test_client(), "donor", DONOR_A["email"]).status_code == 200


def test_donor_responds_to_request_once(world):
    world["receiver"].post("/api/receiver/requests", json={"donor_id": world["donor_a_id"]})
    requests = world["donor_a"].get("/api/donor/requests").get_json()["requests"]
    assert len(requests) == 1 and requests[0]["status"] == "pending"
    req_id = requests[0]["id"]
    assert requests[0]["receiver_name"] == RECEIVER["name"]
    assert "receiver_contact" not in requests[0]  # hidden until accepted

    resp = world["donor_a"].patch(f"/api/donor/requests/{req_id}", json={"status": "accepted"})
    assert resp.status_code == 200
    assert resp.get_json()["status"] == "accepted"

    again = world["donor_a"].patch(f"/api/donor/requests/{req_id}", json={"status": "rejected"})
    assert again.status_code == 409


def test_donor_cannot_respond_to_other_donors_request(world):
    world["receiver"].post("/api/receiver/requests", json={"donor_id": world["donor_a_id"]})
    req_id = world["donor_a"].get("/api/donor/requests").get_json()["requests"][0]["id"]
    resp = world["donor_b"].patch(f"/api/donor/requests/{req_id}", json={"status": "accepted"})
    assert resp.status_code == 404


def test_donor_respond_rejects_bad_status(world):
    world["receiver"].post("/api/receiver/requests", json={"donor_id": world["donor_a_id"]})
    req_id = world["donor_a"].get("/api/donor/requests").get_json()["requests"][0]["id"]
    resp = world["donor_a"].patch(f"/api/donor/requests/{req_id}", json={"status": "pending"})
    assert resp.status_code == 400


# ------------------------------------------------------------- receiver

def test_receiver_sees_only_compatible_donors_by_default(world):
    # Receiver needs O+: O+ donor is compatible, AB- donor is not.
    donors = world["receiver"].get("/api/receiver/donors").get_json()
    assert donors["scope"] == "compatible"
    assert [d["blood_group"] for d in donors["donors"]] == ["O+"]
    assert "contact" not in donors["donors"][0]

    everyone = world["receiver"].get("/api/receiver/donors?scope=all").get_json()
    assert everyone["scope"] == "all"
    assert len(everyone["donors"]) == 2


def test_receiver_donor_list_sorted_by_distance(app):
    receiver = logged_in_client(app, "receiver", RECEIVER)
    near = {**DONOR_A, "name": "Near Donor", "email": "near@example.com", "blood_group": "O-",
            "latitude": 16.52, "longitude": 80.63}
    far = {**DONOR_A, "name": "Far Donor", "email": "far@example.com", "blood_group": "O-",
           "latitude": 17.38, "longitude": 78.48}
    register(app.test_client(), "donor", far)   # registered first, but farther away
    register(app.test_client(), "donor", near)
    donors = receiver.get("/api/receiver/donors?scope=all").get_json()["donors"]
    assert [d["name"] for d in donors] == ["Near Donor", "Far Donor"]
    assert donors[0]["distance_km"] < 5


def test_receiver_blood_group_filter(world):
    resp = world["receiver"].get("/api/receiver/donors?scope=all&blood_group=ab-").get_json()
    assert [d["blood_group"] for d in resp["donors"]] == ["AB-"]
    assert world["receiver"].get("/api/receiver/donors?blood_group=XX").status_code == 400


def test_receiver_request_flow_and_contact_sharing(world):
    send = world["receiver"].post("/api/receiver/requests", json={"donor_id": world["donor_a_id"]})
    assert send.status_code == 201

    dup = world["receiver"].post("/api/receiver/requests", json={"donor_id": world["donor_a_id"]})
    assert dup.status_code == 409

    listing = world["receiver"].get("/api/receiver/requests").get_json()["requests"]
    assert listing[0]["status"] == "pending" and "donor_contact" not in listing[0]

    donor_req = world["donor_a"].get("/api/donor/requests").get_json()["requests"][0]
    world["donor_a"].patch(f"/api/donor/requests/{donor_req['id']}", json={"status": "accepted"})

    listing = world["receiver"].get("/api/receiver/requests").get_json()["requests"]
    assert listing[0]["status"] == "accepted"
    assert listing[0]["donor_contact"] == DONOR_A["contact"]


def test_receiver_cannot_request_incompatible_donor(world):
    resp = world["receiver"].post("/api/receiver/requests", json={"donor_id": world["donor_b_id"]})
    assert resp.status_code == 400
    assert "AB-" in resp.get_json()["error"]


def test_receiver_request_unknown_donor_and_bad_id(world):
    assert world["receiver"].post("/api/receiver/requests", json={"donor_id": 9999}).status_code == 404
    assert world["receiver"].post("/api/receiver/requests", json={"donor_id": "abc"}).status_code == 400


def test_receiver_profile_update_changes_distance_order(world):
    before = world["receiver"].get("/api/receiver/donors?scope=all").get_json()["donors"]
    resp = world["receiver"].put("/api/receiver/profile", json={**RECEIVER, "blood_group": "AB-",
                                                                "latitude": 17.38, "longitude": 78.48})
    assert resp.status_code == 200
    donors = world["receiver"].get("/api/receiver/donors").get_json()
    assert donors["needed_blood_group"] == "AB-"
    assert [d["blood_group"] for d in donors["donors"]] == ["AB-"]
    assert before  # sanity: list was non-empty before the change


# ------------------------------------------------------------- hospital

def test_hospital_lists_donors_with_totals(world):
    resp = world["hospital"].get("/api/hospital/donors").get_json()
    assert len(resp["donors"]) == 2
    assert resp["donors"][0]["distance_km"] <= resp["donors"][1]["distance_km"]
    assert resp["totals"]["all"] == 2
    assert resp["totals"]["O+"] == 1 and resp["totals"]["AB-"] == 1 and resp["totals"]["A+"] == 0


def test_hospital_filter_and_search(world):
    by_group = world["hospital"].get("/api/hospital/donors?blood_group=O%2B").get_json()
    assert [d["name"] for d in by_group["donors"]] == [DONOR_A["name"]]
    by_name = world["hospital"].get("/api/hospital/donors?q=iyer").get_json()
    assert [d["name"] for d in by_name["donors"]] == [DONOR_B["name"]]
    # LIKE wildcards in the search must be treated literally.
    assert world["hospital"].get("/api/hospital/donors?q=%25").get_json()["donors"] == []


def test_hospital_profile_update_keeps_hospital_id(world):
    resp = world["hospital"].put("/api/hospital/profile",
                                 json={**HOSPITAL, "hospital_id": "CHANGED", "name": "New Name"})
    assert resp.status_code == 200
    user = resp.get_json()["user"]
    assert user["name"] == "New Name" and user["hospital_id"] == HOSPITAL["hospital_id"]


# ------------------------------------------------------------- database

def test_migration_adds_blood_group_to_legacy_receivers(tmp_path):
    path = tmp_path / "legacy.db"
    legacy = sqlite3.connect(path)
    legacy.executescript("""
        CREATE TABLE receivers (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE, password TEXT NOT NULL, contact TEXT NOT NULL,
            hospital_name TEXT NOT NULL, latitude REAL NOT NULL, longitude REAL NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
    """)
    legacy.commit()
    legacy.close()

    app = create_app({"TESTING": True, "DATABASE": str(path)})
    conn = connect(app.config["DATABASE"])
    cols = {row["name"] for row in conn.execute("PRAGMA table_info(receivers)")}
    conn.close()
    assert "blood_group" in cols


def test_unknown_api_route_returns_json(client):
    resp = client.get("/api/does-not-exist")
    assert resp.status_code == 404
    assert resp.is_json and "error" in resp.get_json()
