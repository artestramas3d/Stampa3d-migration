# Tests: Filament warehouse codes (SKU) - create/update normalization+uniqueness, bulk purchase match-by-code, single purchase with code
import os
import uuid
import pytest
import requests

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL').rstrip('/')
EMAIL = os.environ["TEST_USER_EMAIL"]
PASSWORD = os.environ["TEST_USER_PASSWORD"]
TAG = uuid.uuid4().hex[:6].upper()
BRAND = f"TEST_Brand_{TAG}"
CREATED_F, CREATED_P = [], []


@pytest.fixture(scope="module")
def s():
    sess = requests.Session()
    sess.headers.update({"Origin": BASE_URL})
    r = sess.post(f"{BASE_URL}/api/auth/login", json={"email": EMAIL, "password": PASSWORD})
    if r.status_code != 200:
        pytest.skip(f"login failed {r.status_code} {r.text[:200]}")
    yield sess
    # cleanup only what this run created (ids + TAG-branded filaments/purchases from bulk)
    for f in sess.get(f"{BASE_URL}/api/filaments").json():
        if f["id"] in CREATED_F or TAG in (f.get("brand") or "") or TAG in (f.get("code") or ""):
            sess.delete(f"{BASE_URL}/api/filaments/{f['id']}")
    for p in sess.get(f"{BASE_URL}/api/purchases").json():
        if p["id"] in CREATED_P or TAG in (p.get("brand") or "") or TAG in (p.get("notes") or ""):
            sess.delete(f"{BASE_URL}/api/purchases/{p['id']}")


def _get_f(s, fid):
    return next((f for f in s.get(f"{BASE_URL}/api/filaments").json() if f["id"] == fid), None)


def _mk(s, code, color="Green", price=20.0, **kw):
    body = {"material_type": "PLA", "brand": BRAND, "color": color, "spool_weight_g": 1000,
            "spool_price": price, "variant": "Basic", "code": code, "color_hex": "#00FF00", **kw}
    return s.post(f"{BASE_URL}/api/filaments", json=body)


class TestFilamentCodeCRUD:
    def test_create_normalizes_and_get_returns(self, s):
        r = _mk(s, f"  bl{TAG}a  ")
        assert r.status_code == 200, r.text
        d = r.json(); CREATED_F.append(d["id"])
        assert d["code"] == f"BL{TAG}A"
        f = _get_f(s, d["id"])
        assert f["code"] == f"BL{TAG}A"
        assert f["last_spool_price"] == 20.0

    def test_duplicate_case_insensitive_400(self, s):
        r = _mk(s, f"bl{TAG}a", color="Red")
        assert r.status_code == 400
        assert "gia' usato" in r.json()["detail"]

    def test_invalid_chars_400(self, s):
        r = _mk(s, "BAD#CODE!", color="Blue")
        assert r.status_code == 400
        assert "non valido" in r.json()["detail"]

    def test_too_long_400(self, s):
        assert _mk(s, "A" * 41, color="Blue").status_code == 400

    def test_empty_code_allowed_multiple(self, s):
        r1 = _mk(s, "", color="E1"); r2 = _mk(s, "", color="E2")
        assert r1.status_code == 200 and r2.status_code == 200
        CREATED_F.extend([r1.json()["id"], r2.json()["id"]])

    def test_update_code_and_duplicate(self, s):
        r = _mk(s, f"UP{TAG}", color="Yellow"); fid = r.json()["id"]; CREATED_F.append(fid)
        u = s.put(f"{BASE_URL}/api/filaments/{fid}", json={"code": f" up{TAG}b "})
        assert u.status_code == 200, u.text
        assert _get_f(s, fid)["code"] == f"UP{TAG}B"
        # same code on itself -> ok
        assert s.put(f"{BASE_URL}/api/filaments/{fid}", json={"code": f"UP{TAG}B"}).status_code == 200
        # code used by other filament -> 400
        d = s.put(f"{BASE_URL}/api/filaments/{fid}", json={"code": f"BL{TAG}A"})
        assert d.status_code == 400
        assert _get_f(s, fid)["code"] == f"UP{TAG}B"
        # invalid -> 400
        assert s.put(f"{BASE_URL}/api/filaments/{fid}", json={"code": "x$y"}).status_code == 400
        # clear code
        assert s.put(f"{BASE_URL}/api/filaments/{fid}", json={"code": ""}).status_code == 200
        assert _get_f(s, fid)["code"] == ""


class TestBulkWithCode:
    def test_bulk_existing_code_merges(self, s):
        fid = next(f["id"] for f in s.get(f"{BASE_URL}/api/filaments").json() if f.get("code") == f"BL{TAG}A")
        before = _get_f(s, fid)
        # attributes typed differently, code wins
        r = s.post(f"{BASE_URL}/api/filaments/bulk", json={"date": "2011-01-05", "notes": f"TEST_{TAG}", "rows": [
            {"material_type": "PLA", "brand": BRAND, "color": "Green", "variant": "Basic", "code": f"bl{TAG}a",
             "quantity_spools": 2, "spool_weight_g": 1000, "spool_price": 26}]})
        assert r.status_code == 200, r.text
        assert r.json()["updated"] == 1 and r.json()["created"] == 0
        after = _get_f(s, fid)
        assert after["remaining_grams"] == before["remaining_grams"] + 2000
        exp = (1000 * 0.02 + 2000 * 0.026) / 3000
        assert abs(after["cost_per_gram"] - exp) < 1e-6
        assert after["last_spool_price"] == 26

    def test_bulk_new_code_creates(self, s):
        r = s.post(f"{BASE_URL}/api/filaments/bulk", json={"date": "2011-01-06", "notes": f"TEST_{TAG}", "rows": [
            {"material_type": "PETG", "brand": BRAND, "color": "Black", "code": f"nw{TAG}",
             "quantity_spools": 1, "spool_weight_g": 1000, "spool_price": 18}]})
        assert r.status_code == 200, r.text
        assert r.json()["created"] == 1
        f = next(f for f in s.get(f"{BASE_URL}/api/filaments").json() if f.get("code") == f"NW{TAG}")
        assert f["material_type"] == "PETG" and f["remaining_grams"] == 1000 and f["last_spool_price"] == 18

    def test_bulk_attr_match_with_different_code_400(self, s):
        r = s.post(f"{BASE_URL}/api/filaments/bulk", json={"date": "2011-01-07", "notes": f"TEST_{TAG}", "rows": [
            {"material_type": "PETG", "brand": BRAND, "color": "Black", "code": f"OTHER{TAG}",
             "quantity_spools": 1, "spool_weight_g": 1000, "spool_price": 18}]})
        assert r.status_code == 400
        assert "ha gia' il codice" in r.json()["detail"]

    def test_bulk_attr_match_assigns_code_when_missing(self, s):
        r = _mk(s, "", color=f"Nocode{TAG}"); fid = r.json()["id"]; CREATED_F.append(fid)
        b = s.post(f"{BASE_URL}/api/filaments/bulk", json={"date": "2011-01-08", "notes": f"TEST_{TAG}", "rows": [
            {"material_type": "PLA", "brand": BRAND, "color": f"Nocode{TAG}", "variant": "Basic", "code": f"as{TAG}",
             "quantity_spools": 1, "spool_weight_g": 1000, "spool_price": 20}]})
        assert b.status_code == 200, b.text
        assert b.json()["updated"] == 1
        assert _get_f(s, fid)["code"] == f"AS{TAG}"

    def test_bulk_without_code_regression(self, s):
        b = s.post(f"{BASE_URL}/api/filaments/bulk", json={"date": "2011-01-09", "notes": f"TEST_{TAG}", "rows": [
            {"material_type": "pla", "brand": BRAND.lower(), "color": "green", "variant": "basic",
             "quantity_spools": 1, "spool_weight_g": 1000, "spool_price": 20}]})
        assert b.status_code == 200, b.text
        assert b.json()["updated"] == 1

    def test_bulk_partial_write_on_error(self, s):
        """Row 1 valid new filament, row 2 invalid code -> does row 1 persist? (atomicity check)"""
        color = f"Partial{TAG}"
        b = s.post(f"{BASE_URL}/api/filaments/bulk", json={"date": "2011-01-10", "notes": f"TEST_{TAG}", "rows": [
            {"material_type": "PLA", "brand": BRAND, "color": color, "quantity_spools": 1, "spool_weight_g": 1000, "spool_price": 10},
            {"material_type": "PLA", "brand": BRAND, "color": "Z", "code": "BAD#", "quantity_spools": 1, "spool_weight_g": 1000, "spool_price": 10}]})
        assert b.status_code == 400
        leaked = [f for f in s.get(f"{BASE_URL}/api/filaments").json() if f["color"] == color]
        assert not leaked, "Row 1 persisted although request returned 400 (non-atomic bulk save)"


class TestPurchaseWithCode:
    def test_purchase_by_code_adds_grams_even_if_attrs_differ(self, s):
        fid = next(f["id"] for f in s.get(f"{BASE_URL}/api/filaments").json() if f.get("code") == f"NW{TAG}")
        before = _get_f(s, fid)
        r = s.post(f"{BASE_URL}/api/purchases", json={"date": "2011-02-01", "material_type": "PLA", "brand": "Whatever",
                   "color": "Other", "quantity_spools": 2, "price_total": 40, "grams_total": 2000, "code": f"nw{TAG}",
                   "notes": f"TEST_{TAG}"})
        assert r.status_code == 200, r.text
        CREATED_P.append(r.json().get("id"))
        after = _get_f(s, fid)
        assert after["remaining_grams"] == before["remaining_grams"] + 2000
        assert after["last_spool_price"] == 20

    def test_purchase_new_code_creates_filament(self, s):
        r = s.post(f"{BASE_URL}/api/purchases", json={"date": "2011-02-02", "material_type": "ABS", "brand": BRAND,
                   "color": "White", "quantity_spools": 1, "price_total": 15, "grams_total": 1000, "code": f"pc{TAG}",
                   "notes": f"TEST_{TAG}"})
        assert r.status_code == 200, r.text
        CREATED_P.append(r.json().get("id"))
        f = next((f for f in s.get(f"{BASE_URL}/api/filaments").json() if f.get("code") == f"PC{TAG}"), None)
        assert f and f["material_type"] == "ABS" and f["remaining_grams"] == 1000

    def test_purchase_invalid_code_400(self, s):
        r = s.post(f"{BASE_URL}/api/purchases", json={"date": "2011-02-03", "material_type": "ABS", "brand": BRAND,
                   "color": "Gray", "quantity_spools": 1, "price_total": 15, "grams_total": 1000, "code": "bad!",
                   "notes": f"TEST_{TAG}"})
        assert r.status_code == 400

    def test_purchase_attr_match_with_different_code(self, s):
        """Attribute-match filament has code PC{TAG}; purchase with other code -> bulk returns 400; purchase?"""
        fid = next(f["id"] for f in s.get(f"{BASE_URL}/api/filaments").json() if f.get("code") == f"PC{TAG}")
        before = _get_f(s, fid)
        r = s.post(f"{BASE_URL}/api/purchases", json={"date": "2011-02-04", "material_type": "ABS", "brand": BRAND,
                   "color": "White", "quantity_spools": 1, "price_total": 15, "grams_total": 1000, "code": f"DIFF{TAG}",
                   "notes": f"TEST_{TAG}"})
        if r.status_code == 200:
            CREATED_P.append(r.json().get("id"))
        after = _get_f(s, fid)
        print("status", r.status_code, "grams before/after", before["remaining_grams"], after["remaining_grams"])
        assert r.status_code == 400, "Inconsistent with bulk: silently merged into filament with a different code"
