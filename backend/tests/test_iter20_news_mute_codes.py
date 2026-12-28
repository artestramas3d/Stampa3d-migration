# Tests iter20: news unread/read, html sanitize, low-stock mute (+reset on purchase), bulk filament codes, dashboard filter
import os
import uuid
import pytest
import requests

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL').rstrip('/')
EMAIL = os.environ["TEST_USER_EMAIL"]
PASSWORD = os.environ["TEST_USER_PASSWORD"]
TAG = uuid.uuid4().hex[:6].upper()
CREATED_F, CREATED_N, CREATED_P = [], [], []


@pytest.fixture(scope="module")
def s():
    sess = requests.Session()
    sess.headers.update({"Origin": BASE_URL})
    r = sess.post(f"{BASE_URL}/api/auth/login", json={"email": EMAIL, "password": PASSWORD})
    if r.status_code != 200:
        pytest.skip(f"login failed {r.status_code}")
    yield sess
    for fid in CREATED_F:
        sess.delete(f"{BASE_URL}/api/filaments/{fid}")
    for nid in CREATED_N:
        sess.delete(f"{BASE_URL}/api/admin/news/{nid}")
    for pid in CREATED_P:
        sess.delete(f"{BASE_URL}/api/purchases/{pid}")


def _mk(s, color, remaining=100, code=""):
    r = s.post(f"{BASE_URL}/api/filaments", json={"material_type": "PLA", "brand": f"TEST_B_{TAG}", "color": color,
               "spool_weight_g": 1000, "spool_price": 20, "remaining_grams": remaining, "code": code})
    assert r.status_code in (200, 201), r.text
    fid = r.json()["id"]
    CREATED_F.append(fid)
    return fid


def _get(s, fid):
    return next(f for f in s.get(f"{BASE_URL}/api/filaments").json() if f["id"] == fid)


# --- News unread ---
def test_news_unread_flow(s):
    s.get(f"{BASE_URL}/api/news/unread")  # ensure baseline
    r = s.post(f"{BASE_URL}/api/admin/news", json={"title": f"TEST_News {TAG}", "is_published": True,
               "content_html": "<h2>Titolo</h2><table><tr><td>a</td></tr></table><script>alert(1)</script>"})
    assert r.status_code in (200, 201), r.text
    n = r.json(); CREATED_N.append(n["id"])
    assert "<script" not in n["content_html"] and "<table" in n["content_html"] and "<h2" in n["content_html"]
    u = s.get(f"{BASE_URL}/api/news/unread").json()
    assert n["id"] in u["ids"] and u["count"] >= 1
    assert s.post(f"{BASE_URL}/api/news/{n['id']}/read").json()["ok"] is True
    assert n["id"] not in s.get(f"{BASE_URL}/api/news/unread").json()["ids"]


def test_news_draft_not_unread(s):
    r = s.post(f"{BASE_URL}/api/admin/news", json={"title": f"TEST_Draft {TAG}", "is_published": False})
    n = r.json(); CREATED_N.append(n["id"])
    assert n["id"] not in s.get(f"{BASE_URL}/api/news/unread").json()["ids"]
    s.put(f"{BASE_URL}/api/admin/news/{n['id']}", json={"is_published": True})
    assert n["id"] in s.get(f"{BASE_URL}/api/news/unread").json()["ids"]
    s.post(f"{BASE_URL}/api/news/{n['id']}/read")


def test_news_read_invalid_id(s):
    assert s.post(f"{BASE_URL}/api/news/notanid/read").status_code == 404


def test_news_unread_requires_auth():
    assert requests.get(f"{BASE_URL}/api/news/unread").status_code == 401


# --- Mute ---
def test_mute_and_dashboard_filter(s):
    fid = _mk(s, f"TEST_Low_{TAG}")
    dash = s.get(f"{BASE_URL}/api/dashboard/stats").json()
    assert fid in [f["id"] for f in dash["low_stock_filaments"]]
    assert s.post(f"{BASE_URL}/api/filaments/mute-low-stock", json={"muted": True, "ids": [fid]}).json()["updated"] == 1
    assert _get(s, fid)["low_stock_muted"] is True
    dash = s.get(f"{BASE_URL}/api/dashboard/stats").json()
    assert fid not in [f["id"] for f in dash["low_stock_filaments"]]
    s.post(f"{BASE_URL}/api/filaments/mute-low-stock", json={"muted": False, "ids": [fid]})
    assert _get(s, fid)["low_stock_muted"] is False


def test_mute_reset_on_single_purchase_with_filament_id(s):
    fid = _mk(s, f"TEST_Low2_{TAG}")
    s.post(f"{BASE_URL}/api/filaments/mute-low-stock", json={"muted": True, "ids": [fid]})
    r = s.post(f"{BASE_URL}/api/purchases", json={"date": "2026-12-01", "material_type": "PLA", "brand": f"TEST_B_{TAG}",
               "color": f"TEST_Low2_{TAG}", "quantity_spools": 1, "price_total": 20, "grams_total": 1000, "filament_id": fid})
    assert r.status_code in (200, 201), r.text
    CREATED_P.append(r.json()["id"])
    assert _get(s, fid)["low_stock_muted"] is False


def test_mute_reset_on_single_purchase_merge_by_attrs(s):
    fid = _mk(s, f"TEST_Low3_{TAG}")
    s.post(f"{BASE_URL}/api/filaments/mute-low-stock", json={"muted": True, "ids": [fid]})
    r = s.post(f"{BASE_URL}/api/purchases", json={"date": "2026-12-01", "material_type": "PLA", "brand": f"TEST_B_{TAG}",
               "color": f"TEST_Low3_{TAG}", "quantity_spools": 1, "price_total": 20, "grams_total": 1000})
    assert r.status_code in (200, 201), r.text
    CREATED_P.append(r.json()["id"])
    f = _get(s, fid)
    assert f["remaining_grams"] >= 1000
    assert f["low_stock_muted"] is False


# --- Bulk codes ---
def test_bulk_codes_save_and_dup(s):
    a = _mk(s, f"TEST_CA_{TAG}", remaining=900)
    b = _mk(s, f"TEST_CB_{TAG}", remaining=900)
    ca, cb = f"t{TAG}a", f"T{TAG}B"
    r = s.put(f"{BASE_URL}/api/filaments/codes", json={"items": [{"id": a, "code": ca}, {"id": b, "code": cb}]})
    assert r.status_code == 200, r.text
    assert _get(s, a)["code"] == ca.upper() and _get(s, b)["code"] == cb
    # duplicate
    r = s.put(f"{BASE_URL}/api/filaments/codes", json={"items": [{"id": a, "code": cb}]})
    assert r.status_code == 400 and "assegnato due volte" in r.json()["detail"]
    # swap allowed
    r = s.put(f"{BASE_URL}/api/filaments/codes", json={"items": [{"id": a, "code": cb}, {"id": b, "code": ca}]})
    assert r.status_code == 200
    assert _get(s, a)["code"] == cb and _get(s, b)["code"] == ca.upper()
    # invalid
    assert s.put(f"{BASE_URL}/api/filaments/codes", json={"items": [{"id": a, "code": "<x>"}]}).status_code == 400
    # unknown id
    assert s.put(f"{BASE_URL}/api/filaments/codes", json={"items": [{"id": "0" * 24, "code": "X"}]}).status_code == 404
