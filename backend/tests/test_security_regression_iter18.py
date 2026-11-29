"""Iteration 18: security hardening phase 1 regression (auth, sessions, CSRF, policy, news sanitize, 3mf, core CRUD).
Run against PREVIEW only. Env: REACT_APP_BACKEND_URL, MONGO_URL, DB_NAME."""
import io
import os
import secrets
import zipfile
from datetime import date

import pytest
import requests
from pymongo import MongoClient

BASE = os.environ.get("TEST_BASE_URL", "").rstrip("/")
API = f"{BASE}/api"
ADMIN_EMAIL, ADMIN_PW = os.environ["TEST_USER_EMAIL"], os.environ["TEST_USER_PASSWORD"]
PREFIX = "sectest_"


@pytest.fixture(scope="module")
def mdb():
    db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    db.rate_limits.delete_many({})
    yield db
    db.rate_limits.delete_many({})


@pytest.fixture(scope="module")
def created():
    return {"users": [], "filaments": [], "sales": [], "news": []}


@pytest.fixture(scope="module")
def admin(mdb, created):
    s = requests.Session()
    s.headers["Origin"] = BASE
    r = s.post(f"{API}/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PW})
    assert r.status_code == 200, r.text
    yield s
    for fid in created["filaments"]:
        s.delete(f"{API}/filaments/{fid}")
    for sid in created["sales"]:
        s.delete(f"{API}/sales/{sid}")
    for nid in created["news"]:
        s.delete(f"{API}/admin/news/{nid}")
    for uid in created["users"]:
        s.delete(f"{API}/admin/users/{uid}")


def _register(mdb, created, pw=None):
    s = requests.Session()
    s.headers["Origin"] = BASE
    email = f"{PREFIX}{secrets.token_hex(4)}@example.com"
    pw = pw or f"lampada verde {secrets.token_hex(3)} stampa vasi"
    r = s.post(f"{API}/auth/register", json={"email": email, "password": pw, "name": "TEST_Sec"})
    mdb.rate_limits.delete_many({})
    assert r.status_code == 200, r.text
    created["users"].append(r.json()["id"])
    return s, email, pw


# --- Auth: legacy login + argon2 + cookies
def test_admin_login_argon2_and_cookies(mdb):
    r = requests.post(f"{API}/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PW})
    assert r.status_code == 200 and r.json()["is_admin"] is True
    sc = r.headers.get("set-cookie", "").lower()
    assert "access_token=" in sc and "refresh_token=" in sc and "httponly" in sc
    assert mdb.users.find_one({"email": ADMIN_EMAIL})["password_hash"].startswith("$argon2id$")


# --- Smoke main GET endpoints
@pytest.mark.parametrize("path", ["/auth/me", "/dashboard/stats", "/stats/analytics", "/filaments", "/sales", "/purchases",
                                  "/clients", "/printers", "/product-categories", "/admin/users", "/admin/stats",
                                  "/cricut/meta", "/cricut/materials", "/accessories", "/equipment", "/quotes",
                                  "/public/listino", "/public/news", "/business-settings", "/export/sales"])
def test_smoke_get(admin, path):
    r = admin.get(f"{API}{path}")
    assert r.status_code == 200, f"{path}: {r.status_code} {r.text[:200]}"


# --- Filament CRUD + 404 for foreign id
def test_filament_crud_and_404(admin, created):
    r = admin.post(f"{API}/filaments", json={"material_type": "PLA", "color": "TEST_Rosso", "brand": "TEST", "spool_weight_g": 1000, "spool_price": 20})
    assert r.status_code == 200
    fid = r.json()["id"]
    created["filaments"].append(fid)
    r = admin.put(f"{API}/filaments/{fid}", json={"color": "TEST_Blu"})
    assert r.status_code == 200
    assert any(f["id"] == fid and f["color"] == "TEST_Blu" for f in admin.get(f"{API}/filaments").json())
    fake = "0123456789abcdef01234567"
    assert admin.put(f"{API}/filaments/{fake}", json={"color": "x"}).status_code == 404
    assert admin.delete(f"{API}/filaments/{fake}").status_code == 404
    assert admin.delete(f"{API}/filaments/{fid}").status_code == 200
    created["filaments"].remove(fid)
    assert all(f["id"] != fid for f in admin.get(f"{API}/filaments").json())


# --- Calculator + sale create/patch/delete
def test_calculate_and_sale(admin, created):
    printers = admin.get(f"{API}/printers").json()
    fils = admin.get(f"{API}/filaments").json()
    if not printers or not fils:
        pytest.skip("no printers/filaments for testuser")
    calc = admin.post(f"{API}/calculate", json={"filaments": [{"filament_id": fils[0]["id"], "grams_used": 10}],
                                                "print_time_hours": 1, "printer_id": printers[0]["id"], "margin_percent": 30})
    assert calc.status_code == 200, calc.text
    r = admin.post(f"{API}/sales", json={"date": date.today().isoformat(), "product_name": "TEST_SecSale", "sale_price": 9.5,
                                         "filaments": [], "print_time_hours": 0, "printer_id": "", "source_module": "manuale"})
    assert r.status_code == 200, r.text
    sid = r.json()["items"][0]["id"]
    created["sales"].append(sid)
    r = admin.patch(f"{API}/sales/{sid}", json={"product_name": "TEST_SecSale2"})
    assert r.status_code == 200, r.text
    assert any(s["id"] == sid and s["product_name"] == "TEST_SecSale2" for s in admin.get(f"{API}/sales").json())


# --- Password policy on register
@pytest.mark.parametrize("pw", ["short", "password123", "passwordpassword1", "123456789012345", "aaaaaaaaaaaaaaaaaaaa", "x" * 129])
def test_register_weak_rejected(mdb, pw):
    r = requests.post(f"{API}/auth/register", json={"email": f"{PREFIX}weak{secrets.token_hex(2)}@example.com", "password": pw, "name": "x"})
    mdb.rate_limits.delete_many({})
    assert r.status_code == 400
    assert any(w in r.json()["detail"] for w in ("caratteri", "prevedibile", "violazioni"))


def test_register_passphrase_ok(mdb, created):
    s, email, _ = _register(mdb, created, pw="lampada verde stampa vasi 2026 qa")
    assert s.get(f"{API}/auth/me").json()["email"] == email


# --- Change password: policy + other sessions revoked, current kept
def test_change_password_revokes_others(mdb, created):
    s1, email, pw = _register(mdb, created)
    s2 = requests.Session()
    s2.headers["Origin"] = BASE
    assert s2.post(f"{API}/auth/login", json={"email": email, "password": pw}).status_code == 200
    assert s1.post(f"{API}/auth/change-password", json={"current_password": "wrong wrong wrong!", "new_password": "nuova frase molto lunga 77"}).status_code == 400
    assert s1.post(f"{API}/auth/change-password", json={"current_password": pw, "new_password": "short"}).status_code == 400
    new_pw = f"nuova frase sicura {secrets.token_hex(3)} ok"
    r = s1.post(f"{API}/auth/change-password", json={"current_password": pw, "new_password": new_pw})
    assert r.status_code == 200, r.text
    assert s1.get(f"{API}/auth/me").status_code == 200
    assert s2.get(f"{API}/auth/me").status_code == 401
    assert s2.post(f"{API}/auth/refresh").status_code == 401
    mdb.rate_limits.delete_many({})
    assert requests.post(f"{API}/auth/login", json={"email": email, "password": new_pw}).status_code == 200
    assert requests.post(f"{API}/auth/login", json={"email": email, "password": pw}).status_code == 401
    mdb.rate_limits.delete_many({})


# --- Refresh after access cookie removal; logout revocation
def test_refresh_and_logout(mdb, created):
    s, _, _ = _register(mdb, created)
    refresh = s.cookies.get("refresh_token")
    s2 = requests.Session()
    s2.headers["Origin"] = BASE
    s2.cookies.set("refresh_token", refresh, domain=BASE.split("//")[1])
    assert s2.get(f"{API}/auth/me").status_code == 401
    assert s2.post(f"{API}/auth/refresh").status_code == 200
    assert s2.get(f"{API}/auth/me").status_code == 200
    old = {c.name: c.value for c in s2.cookies}
    assert s2.post(f"{API}/auth/logout").status_code == 200
    assert requests.get(f"{API}/auth/me", cookies=old).status_code == 401
    assert requests.post(f"{API}/auth/refresh", cookies=old, headers={"Origin": BASE}).status_code == 401


# --- Login rate limit
def test_login_rate_limit_message(mdb):
    email = f"{PREFIX}rl{secrets.token_hex(2)}@example.com"
    codes = []
    for _ in range(6):
        r = requests.post(f"{API}/auth/login", json={"email": email, "password": "y" * 20})
        codes.append(r.status_code)
    assert codes == [401] * 5 + [429]
    assert "Troppi tentativi" in r.json()["detail"]
    mdb.rate_limits.delete_many({})


# --- Forgot/reset
def test_forgot_generic_and_reset_invalid(mdb):
    a = requests.post(f"{API}/auth/forgot-password", json={"email": f"{PREFIX}nobody@example.com"})
    assert a.status_code == 200 and "Se l'email" in a.json()["message"]
    r = requests.post(f"{API}/auth/reset-password", json={"token": "invalid", "new_password": "lampada verde stampa vasi 2026 qa"})
    assert r.status_code == 400
    mdb.rate_limits.delete_many({})


def test_reset_flow_policy(mdb, created):
    s, email, _ = _register(mdb, created)
    import hashlib
    tok = secrets.token_urlsafe(32)
    uid = created["users"][-1]
    from datetime import datetime, timedelta, timezone
    mdb.password_resets.insert_one({"user_id": uid, "email": email, "token_hash": hashlib.sha256(tok.encode()).hexdigest(),
                                    "expires_at": (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(), "used": False})
    assert requests.post(f"{API}/auth/reset-password", json={"token": tok, "new_password": "short"}).status_code == 400
    new = f"reset frase valida {secrets.token_hex(3)} ok"
    assert requests.post(f"{API}/auth/reset-password", json={"token": tok, "new_password": new}).status_code == 200
    assert s.get(f"{API}/auth/me").status_code == 401  # sessions revoked
    assert requests.post(f"{API}/auth/reset-password", json={"token": tok, "new_password": new + "x"}).status_code == 400
    mdb.password_resets.delete_many({"user_id": uid})
    mdb.rate_limits.delete_many({})


# --- CSRF
def test_csrf(admin):
    assert admin.post(f"{API}/clients", json={"name": "x"}, headers={"Origin": "https://evil.example"}).status_code == 403
    assert admin.post(f"{API}/auth/logout", headers={"Origin": "https://evil.example"}).status_code == 403
    assert admin.get(f"{API}/auth/me").status_code == 200
    pre = requests.options(f"{API}/auth/me", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"})
    assert pre.headers.get("access-control-allow-origin") != "https://evil.example"


# --- News sanitize
def test_news_sanitized(admin, created, mdb):
    evil = '<p>ok</p><script>alert(1)</script><img src="x" onerror="alert(1)"><a href="javascript:alert(1)">l</a><iframe src="https://evil.example"></iframe>'
    r = admin.post(f"{API}/admin/news", json={"title": f"TEST_Sec {secrets.token_hex(3)}", "content_html": evil, "is_published": True})
    assert r.status_code == 200
    n = r.json()
    created["news"].append(n["id"])
    for h in (n["content_html"], mdb.news.find_one({"slug": n["slug"]})["content_html"]):
        low = h.lower()
        assert "<script" not in low and "onerror" not in low and "javascript:" not in low and "evil.example" not in low and "<p>ok</p>" in low
    pub = requests.get(f"{API}/public/news/{n['slug']}").json()
    assert "<script" not in pub["content_html"].lower()


# --- 3mf
def test_3mf(admin):
    import json
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("Metadata/plate_1.json", json.dumps({"prediction": 3600, "weight": 12.5, "filaments": []}))
    r = admin.post(f"{API}/import/3mf", files={"file": ("ok.3mf", buf.getvalue(), "application/octet-stream")})
    assert r.status_code == 200, r.text
    r = admin.post(f"{API}/import/3mf", files={"file": ("bad.3mf", b"notazip", "application/octet-stream")})
    assert r.status_code == 400 and "Traceback" not in r.text
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("Metadata/plate_1.json", "{not json")
    r = admin.post(f"{API}/import/3mf", files={"file": ("bad2.3mf", buf.getvalue(), "application/octet-stream")})
    assert r.status_code == 400 and "Error" not in r.json()["detail"]
