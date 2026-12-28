# Tests iter22: admin GET news by id, delete 404, JSON-LD author type, sitemap host split, canonical follows slug
import os
import uuid
import pytest
import requests

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL').rstrip('/')
EMAIL = os.environ["TEST_USER_EMAIL"]
PASSWORD = os.environ["TEST_USER_PASSWORD"]
CALC = "https://calcolatore.artestramas3d.it"
TAG = uuid.uuid4().hex[:6].lower()
CREATED_N = []


@pytest.fixture(scope="module")
def s():
    sess = requests.Session()
    sess.headers.update({"Origin": BASE_URL})
    r = sess.post(f"{BASE_URL}/api/auth/login", json={"email": EMAIL, "password": PASSWORD})
    if r.status_code != 200:
        pytest.skip(f"login failed {r.status_code}")
    yield sess
    for nid in CREATED_N:
        sess.delete(f"{BASE_URL}/api/admin/news/{nid}")


def _create(s, **kw):
    body = {"title": f"TEST_Iter22 {TAG}", "is_published": True, "content_html": "<p>Contenuto originale importante.</p>"}
    body.update(kw)
    r = s.post(f"{BASE_URL}/api/admin/news", json=body)
    assert r.status_code in (200, 201), r.text
    n = r.json(); CREATED_N.append(n["id"])
    return n


# --- Admin GET by id returns full content ---
def test_admin_get_news_full(s):
    n = _create(s)
    r = s.get(f"{BASE_URL}/api/admin/news/{n['id']}")
    assert r.status_code == 200
    d = r.json()
    assert "Contenuto originale importante" in d["content_html"]
    assert d["id"] == n["id"] and "_id" not in d
    assert s.get(f"{BASE_URL}/api/admin/news/badid").status_code == 404
    assert s.get(f"{BASE_URL}/api/admin/news/507f1f77bcf86cd799439011").status_code == 404


def test_admin_get_news_requires_auth():
    r = requests.get(f"{BASE_URL}/api/admin/news/507f1f77bcf86cd799439011")
    assert r.status_code in (401, 403)


# --- Simulated editor save: fetch full + PUT all fields keeps content ---
def test_edit_seo_only_keeps_content(s):
    n = _create(s, title=f"TEST_Keep {TAG}")
    full = s.get(f"{BASE_URL}/api/admin/news/{n['id']}").json()
    payload = {k: full.get(k) for k in ("title", "content_html", "category", "is_published", "cover_image")}
    payload.update({"meta_title": "Nuovo meta", "slug": f"test-keep-new-{TAG}"})
    r = s.put(f"{BASE_URL}/api/admin/news/{n['id']}", json=payload)
    assert r.status_code == 200, r.text
    pub = s.get(f"{BASE_URL}/api/public/news/test-keep-new-{TAG}").json()
    assert "Contenuto originale importante" in pub["content_html"]
    assert pub["seo"]["title"] == "Nuovo meta"


# --- Delete invalid / missing -> 404 ---
def test_delete_404(s):
    assert s.delete(f"{BASE_URL}/api/admin/news/not-an-id").status_code == 404
    assert s.delete(f"{BASE_URL}/api/admin/news/507f1f77bcf86cd799439011").status_code == 404
    n = _create(s, title=f"TEST_Del {TAG}")
    assert s.delete(f"{BASE_URL}/api/admin/news/{n['id']}").status_code == 200
    assert s.delete(f"{BASE_URL}/api/admin/news/{n['id']}").status_code == 404
    assert s.get(f"{BASE_URL}/api/admin/news/{n['id']}").status_code == 404


# --- JSON-LD author type ---
def test_jsonld_author(s):
    me = s.get(f"{BASE_URL}/api/auth/me").json()
    n = _create(s, title=f"TEST_Author {TAG}")
    seo = s.get(f"{BASE_URL}/api/public/news/{n['slug']}").json()["seo"]
    author = seo["json_ld"]["author"]
    if (me.get("name") or "").strip():
        assert author["@type"] == "Person" and author["name"] == me["name"]
    else:
        assert author["@type"] == "Organization"


def test_build_seo_author_unit():
    import sys
    sys.path.insert(0, "/app/backend")
    import news_seo
    base = {"title": "X", "slug": "x", "content_html": "<p>a</p>", "created_at": "2026-01-01"}
    a = news_seo.build_seo({**base, "author_name": ""}, CALC)["json_ld"]["author"]
    assert a["@type"] == "Organization"
    b = news_seo.build_seo({**base, "author_name": "Mario"}, CALC)["json_ld"]["author"]
    assert b == {"@type": "Person", "name": "Mario"}


# --- Sitemap host split ---
def test_sitemap_hosts(s):
    n = _create(s, title=f"TEST_Map {TAG}")
    calc = requests.get(f"{BASE_URL}/api/sitemap.xml").text
    assert "shop.artestramas3d.it" not in calc
    assert f"{CALC}/news/{n['slug']}" in calc
    shop = requests.get(f"{BASE_URL}/api/sitemap.xml", headers={"Host": "shop.artestramas3d.it"})
    if shop.status_code != 200:
        pytest.skip(f"host header override not routable ({shop.status_code})")
    t = shop.text
    if "shop.artestramas3d.it/" not in t:
        pytest.skip("ingress rewrote Host header")
    assert "/listino" in t and "/news/" not in t


# --- Canonical follows slug when equal to old default ---
def test_canonical_follows_slug(s):
    n = _create(s, title=f"TEST_Canon {TAG}")
    old = n["slug"]
    r = s.put(f"{BASE_URL}/api/admin/news/{n['id']}", json={"canonical_url": f"{CALC}/news/{old}"})
    assert r.status_code == 200
    r = s.put(f"{BASE_URL}/api/admin/news/{n['id']}", json={"slug": f"{old}-v2"})
    assert r.status_code == 200
    assert r.json()["canonical_url"] == f"{CALC}/news/{old}-v2"
    # also when canonical sent along with slug change
    r = s.put(f"{BASE_URL}/api/admin/news/{n['id']}", json={"slug": f"{old}-v3", "canonical_url": f"{CALC}/news/{old}-v2"})
    assert r.json()["canonical_url"] == f"{CALC}/news/{old}-v3"
    # custom canonical NOT touched
    r = s.put(f"{BASE_URL}/api/admin/news/{n['id']}", json={"canonical_url": f"{CALC}/news/altro"})
    r = s.put(f"{BASE_URL}/api/admin/news/{n['id']}", json={"slug": f"{old}-v4"})
    assert r.json()["canonical_url"] == f"{CALC}/news/altro"
