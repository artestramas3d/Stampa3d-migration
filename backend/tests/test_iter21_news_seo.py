# Tests iter21: News SEO (fields, canonical validation, slug change 301, prerender, sitemap, robots, cover endpoint, shop host redirect)
import os
import re
import json
import uuid
import base64
import pytest
import requests

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL').rstrip('/')
EMAIL = os.environ["TEST_USER_EMAIL"]
PASSWORD = os.environ["TEST_USER_PASSWORD"]
CALC = "https://calcolatore.artestramas3d.it"
TAG = uuid.uuid4().hex[:6].lower()
CREATED_N = []
PNG = base64.b64encode(base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")).decode()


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
    body = {"title": f"TEST_Seo {TAG}", "is_published": True, "content_html": "<p>Corpo articolo di prova sulla stampa 3D.</p>"}
    body.update(kw)
    r = s.post(f"{BASE_URL}/api/admin/news", json=body)
    assert r.status_code in (200, 201), r.text
    n = r.json(); CREATED_N.append(n["id"])
    return n


# --- Create with SEO fields, persisted ---
def test_create_with_seo_fields(s):
    n = _create(s, title=f"TEST_Guida SEO {TAG}", category="Guide", cover_image=f"data:image/png;base64,{PNG}",
                cover_image_alt="Alt di prova", cover_image_title="Titolo img", cover_image_caption="Didascalia",
                meta_title="  Meta titolo  ", meta_description="Meta descrizione", focus_keyword="stampa 3d")
    assert n["slug"] == f"test-guida-seo-{TAG}"
    assert n["meta_title"] == "Meta titolo" and n["cover_image_alt"] == "Alt di prova"
    assert n["schema_type"] == "auto"
    d = s.get(f"{BASE_URL}/api/public/news/{n['slug']}").json()
    assert d["cover_image_caption"] == "Didascalia"
    seo = d["seo"]
    assert seo["canonical"] == f"{CALC}/news/{n['slug']}"
    assert seo["json_ld"]["@type"] == "Article"
    assert seo["image"] == f"{CALC}/api/public/news-cover/{n['id']}"
    assert seo["title"] == "Meta titolo" and seo["description"] == "Meta descrizione"


# --- Canonical validation ---
@pytest.mark.parametrize("url", ["https://shop.artestramas3d.it/news/x", "http://calcolatore.artestramas3d.it/news/x",
                                 "/news/x", "https://calcolatore.artestramas3d.it.evil.com/x", "https://evil.com"])
def test_canonical_rejected(s, url):
    r = s.post(f"{BASE_URL}/api/admin/news", json={"title": f"TEST_Bad {TAG}", "canonical_url": url})
    if r.status_code == 200:
        CREATED_N.append(r.json()["id"])
    assert r.status_code == 400, f"{url} -> {r.status_code}"


def test_canonical_ok_and_schema_invalid(s):
    n = _create(s, title=f"TEST_Can {TAG}", canonical_url=f"{CALC}/news/altro")
    assert n["canonical_url"] == f"{CALC}/news/altro"
    r = s.put(f"{BASE_URL}/api/admin/news/{n['id']}", json={"schema_type": "BlogPosting"})
    assert r.status_code == 400
    r = s.put(f"{BASE_URL}/api/admin/news/{n['id']}", json={"canonical_url": "https://example.com/x"})
    assert r.status_code == 400


# --- Fallbacks (non-Guide -> NewsArticle, desc from content, alt from title) ---
def test_fallbacks(s):
    n = _create(s, title=f"TEST_Fallback {TAG}", category="Novità", cover_image="https://example.com/i.jpg")
    seo = s.get(f"{BASE_URL}/api/public/news/{n['slug']}").json()["seo"]
    assert seo["json_ld"]["@type"] == "NewsArticle"
    assert seo["title"] == n["title"]
    assert seo["description"].startswith("Corpo articolo")
    assert seo["image_alt"] == n["title"]
    assert seo["json_ld"]["author"]["name"]
    assert seo["json_ld"]["datePublished"] and seo["json_ld"]["dateModified"]


# --- Slug change -> 301s ---
def test_slug_change_redirects(s):
    n = _create(s, title=f"TEST_Old {TAG}")
    old = n["slug"]
    r = s.put(f"{BASE_URL}/api/admin/news/{n['id']}", json={"slug": f"TEST New Slug {TAG}"})
    assert r.status_code == 200
    new = r.json()["slug"]
    assert new == f"test-new-slug-{TAG}"
    r = requests.get(f"{BASE_URL}/api/public/news/{old}", allow_redirects=False)
    assert r.status_code == 301 and r.headers["location"].endswith(f"/api/public/news/{new}")
    r = requests.get(f"{BASE_URL}/api/seo/render", params={"path": f"/news/{old}"}, allow_redirects=False)
    assert r.status_code == 301 and r.headers["location"] == f"{CALC}/news/{new}"
    # Another news cannot steal the old slug
    n2 = _create(s, title=f"TEST_Old {TAG}")
    assert n2["slug"] != old
    # Revert to old slug works and old_slugs cleaned
    r = s.put(f"{BASE_URL}/api/admin/news/{n['id']}", json={"slug": old})
    assert r.json()["slug"] == old
    assert requests.get(f"{BASE_URL}/api/public/news/{old}", allow_redirects=False).status_code == 200


# --- Prerender ---
def test_seo_render_article(s):
    n = _create(s, title=f"TEST_Render {TAG}", category="Guide", meta_description="Desc render",
                cover_image=f"data:image/png;base64,{PNG}", cover_image_alt="Alt render", cover_image_caption="Cap render")
    r = requests.get(f"{BASE_URL}/api/seo/render", params={"path": f"/news/{n['slug']}"})
    assert r.status_code == 200 and "text/html" in r.headers["content-type"]
    h = r.text
    assert '<title data-rh="true">TEST_Render' in h
    assert f'rel="canonical" href="{CALC}/news/{n["slug"]}"' in h
    for t in ('property="og:title"', 'property="og:description"', 'property="og:image"', 'name="twitter:card"',
              'name="description" content="Desc render"'):
        assert t in h, t
    ld = json.loads(re.search(r'<script data-rh="true" type="application/ld\+json">(.*?)</script>', h, re.S).group(1))
    assert ld["@type"] == "Article"
    root = re.search(r'<div id="root">(.*?)</div>\s*(<!--|</body>|<script)', h, re.S)
    assert root and "Corpo articolo" in root.group(1) and 'alt="Alt render"' in root.group(1) and "Cap render" in root.group(1)
    assert h.count("<title") == 1


def test_seo_render_404_and_draft(s):
    n = _create(s, title=f"TEST_Draft {TAG}", is_published=False)
    for p in (f"/news/{n['slug']}", "/news/non-esiste-xyz-123"):
        r = requests.get(f"{BASE_URL}/api/seo/render", params={"path": p})
        assert r.status_code == 404
        assert "noindex" in r.text


def test_seo_render_list(s):
    r = requests.get(f"{BASE_URL}/api/seo/render", params={"path": "/news"})
    assert r.status_code == 200
    assert '"@type": "CollectionPage"' in r.text
    assert f'rel="canonical" href="{CALC}/news"' in r.text


def test_seo_render_shop_host_redirect():
    r = requests.get("http://localhost:8001/api/seo/render", params={"path": "/news/abc"},
                     headers={"Host": "shop.artestramas3d.it"}, allow_redirects=False)
    assert r.status_code == 301 and r.headers["location"] == f"{CALC}/news/abc"


# --- Sitemap & robots ---
def test_sitemap(s):
    pub = _create(s, title=f"TEST_Map {TAG}", cover_image=f"data:image/png;base64,{PNG}")
    draft = _create(s, title=f"TEST_MapDraft {TAG}", is_published=False)
    x = requests.get(f"{BASE_URL}/api/sitemap.xml").text
    assert f"<loc>{CALC}/news/{pub['slug']}</loc>" in x
    assert draft["slug"] not in x
    assert "shop.artestramas3d.it/news" not in x
    assert "<image:image>" in x
    s.delete(f"{BASE_URL}/api/admin/news/{pub['id']}")
    x = requests.get(f"{BASE_URL}/api/sitemap.xml").text
    assert pub["slug"] not in x


def test_robots():
    t = requests.get(f"{BASE_URL}/api/robots.txt").text
    for line in ("Disallow: /warehouse", "Disallow: /print3d", "Disallow: /statistics", "Allow: /news"):
        assert line in t


# --- Cover endpoint ---
def test_news_cover(s):
    pub = _create(s, title=f"TEST_Cov {TAG}", cover_image=f"data:image/png;base64,{PNG}")
    r = requests.get(f"{BASE_URL}/api/public/news-cover/{pub['id']}")
    assert r.status_code == 200 and r.headers["content-type"] == "image/png" and r.content[:4] == b"\x89PNG"
    dr = _create(s, title=f"TEST_CovD {TAG}", is_published=False, cover_image=f"data:image/png;base64,{PNG}")
    assert requests.get(f"{BASE_URL}/api/public/news-cover/{dr['id']}").status_code == 404
    assert requests.get(f"{BASE_URL}/api/public/news-cover/bad").status_code == 404
