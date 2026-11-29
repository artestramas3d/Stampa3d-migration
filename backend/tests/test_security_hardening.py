"""Security hardening tests: run against a PREVIEW/TEST backend only, never production.
Env: TEST_BASE_URL, MONGO_URL, DB_NAME (test database)."""
import io
import os
import secrets
import zipfile

import pytest
import requests
from pymongo import MongoClient

BASE = os.environ.get("TEST_BASE_URL", "").rstrip("/")
pytestmark = pytest.mark.skipif(not BASE or os.environ.get("ENVIRONMENT") == "production", reason="Solo su ambiente di test/anteprima")
PREFIX = "sectest_"


@pytest.fixture(scope="module")
def mdb():
    db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    db.rate_limits.delete_many({})
    yield db
    ids = [str(u["_id"]) for u in db.users.find({"email": {"$regex": f"^{PREFIX}"}})]
    for coll in ("filaments", "clients", "sales", "filament_presets", "product_categories", "sessions"):
        db[coll].delete_many({"user_id": {"$in": ids}})
    db.users.delete_many({"email": {"$regex": f"^{PREFIX}"}})
    db.rate_limits.delete_many({})


def _passphrase():
    return f"lampada verde {secrets.token_hex(4)} stampa vasi"


def _register(mdb):
    s = requests.Session()
    s.headers["Origin"] = BASE
    email, pw = f"{PREFIX}{secrets.token_hex(4)}@example.com", _passphrase()
    r = s.post(f"{BASE}/api/auth/register", json={"email": email, "password": pw, "name": "Sec Test"})
    assert r.status_code == 200, r.text
    mdb.rate_limits.delete_many({})
    return s, email, pw


@pytest.fixture(scope="module")
def two_users(mdb):
    return _register(mdb), _register(mdb)


def test_password_policy(mdb):
    for pw in ("short", "passwordpassword1", "aaaaaaaaaaaaaaaaaaaa", "123456789012345"):
        r = requests.post(f"{BASE}/api/auth/register", json={"email": f"{PREFIX}weak@example.com", "password": pw, "name": "x"})
        assert r.status_code == 400
        mdb.rate_limits.delete_many({})


def test_isolation_between_users(two_users):
    (a, _, _), (b, _, _) = two_users
    r = a.post(f"{BASE}/api/filaments", json={"material_type": "PLA", "color": "Rosso", "brand": "T", "spool_weight_g": 1000, "spool_price": 20})
    assert r.status_code == 200, r.text
    fil = r.json()
    cli = a.post(f"{BASE}/api/clients", json={"name": "Cliente A"}).json()
    assert all(f["id"] != fil["id"] for f in b.get(f"{BASE}/api/filaments").json())
    assert all(c["id"] != cli["id"] for c in b.get(f"{BASE}/api/clients").json())
    assert b.put(f"{BASE}/api/filaments/{fil['id']}", json={"color": "Hack"}).status_code in (403, 404)
    assert b.delete(f"{BASE}/api/filaments/{fil['id']}").status_code in (403, 404)
    assert any(f["id"] == fil["id"] and f["color"] == "Rosso" for f in a.get(f"{BASE}/api/filaments").json())
    assert b.get(f"{BASE}/api/admin/users").status_code == 403


def test_session_revocation_and_refresh(mdb):
    s, _, _ = _register(mdb)
    assert s.get(f"{BASE}/api/auth/me").status_code == 200
    old = dict(s.cookies)
    assert s.post(f"{BASE}/api/auth/refresh").status_code == 200
    assert requests.post(f"{BASE}/api/auth/refresh", cookies=old, headers={"Origin": BASE}).status_code == 401
    s2, _, _ = _register(mdb)
    stolen = dict(s2.cookies)
    assert s2.post(f"{BASE}/api/auth/logout").status_code == 200
    assert requests.get(f"{BASE}/api/auth/me", cookies=stolen).status_code == 401


def test_csrf_origin_blocked(two_users):
    (a, _, _), _ = two_users
    r = a.post(f"{BASE}/api/clients", json={"name": "x"}, headers={"Origin": "https://evil.example"})
    assert r.status_code == 403


def test_login_rate_limit(mdb):
    codes = [requests.post(f"{BASE}/api/auth/login", json={"email": f"{PREFIX}rl@example.com", "password": "x" * 20}).status_code for _ in range(6)]
    assert codes[:5] == [401] * 5 and codes[5] == 429
    mdb.rate_limits.delete_many({})


def test_reset_token_single_use(mdb):
    s, email, _ = _register(mdb)
    requests.post(f"{BASE}/api/auth/forgot-password", json={"email": email})
    doc = mdb.password_resets.find_one({"email": email, "used": False})
    assert doc and "token" not in doc and doc.get("token_hash")
    mdb.rate_limits.delete_many({})


def test_3mf_bomb_rejected(two_users):
    (a, _, _), _ = two_users
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("Metadata/slice_info.config", b"\0" * (40 * 1024 * 1024))
    r = a.post(f"{BASE}/api/import/3mf", files={"file": ("bomb.3mf", buf.getvalue(), "application/octet-stream")})
    assert r.status_code == 400
    xml = b'<?xml version="1.0"?><!DOCTYPE l [<!ENTITY a "aaaa"><!ENTITY b "&a;&a;&a;&a;">]><config>&b;</config>'
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("Metadata/slice_info.config", xml)
    r = a.post(f"{BASE}/api/import/3mf", files={"file": ("ent.3mf", buf.getvalue(), "application/octet-stream")})
    assert r.status_code == 400
