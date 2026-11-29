# Product categories CRUD, sales/product-names, sales/bulk-rename, sale category_id, analytics by_category
import os
import uuid
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
ADMIN = {"email": os.environ["TEST_USER_EMAIL"], "password": os.environ["TEST_USER_PASSWORD"]}
D = "2012-03"
TAG = uuid.uuid4().hex[:6]


@pytest.fixture(scope="module")
def s():
    ses = requests.Session()
    r = ses.post(f"{BASE_URL}/api/auth/login", json=ADMIN)
    if r.status_code != 200:
        pytest.skip("login failed")
    return ses


@pytest.fixture(scope="module")
def ctx(s):
    c = {"cats": [], "sales": []}
    yield c
    for sid in c["sales"]:
        s.delete(f"{BASE_URL}/api/sales/{sid}")
    for cid in c["cats"]:
        s.delete(f"{BASE_URL}/api/product-categories/{cid}")


def mk_cat(s, ctx, name, color="#3B82F6"):
    r = s.post(f"{BASE_URL}/api/product-categories", json={"name": name, "color": color})
    if r.status_code == 200:
        ctx["cats"].append(r.json()["id"])
    return r


def mk_sale(s, ctx, name, price=10, category_id=None, day="05"):
    body = {"date": f"{D}-{day}", "product_name": name, "sale_price": price, "source_module": "manuale"}
    if category_id is not None:
        body["category_id"] = category_id
    r = s.post(f"{BASE_URL}/api/sales", json=body)
    assert r.status_code == 200, r.text
    ids = [i["id"] for i in r.json()["items"]]
    ctx["sales"] += ids
    return ids[0]


def get_sale(s, sid):
    return next((x for x in s.get(f"{BASE_URL}/api/sales").json() if x["id"] == sid), None)


class TestCategoriesCRUD:
    def test_create_and_list(self, s, ctx):
        r = mk_cat(s, ctx, f"TEST_Cat{TAG}")
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["name"] == f"TEST_Cat{TAG}" and d["color"] == "#3B82F6" and d["sales_count"] == 0
        lst = s.get(f"{BASE_URL}/api/product-categories").json()
        assert any(c["id"] == d["id"] for c in lst)

    def test_duplicate_case_insensitive(self, s, ctx):
        r = mk_cat(s, ctx, f"test_cat{TAG}".upper())
        assert r.status_code == 400 and "categoria" in r.json()["detail"].lower()

    def test_empty_name(self, s, ctx):
        assert mk_cat(s, ctx, "   ").status_code == 400

    def test_update(self, s, ctx):
        cid = mk_cat(s, ctx, f"TEST_Upd{TAG}").json()["id"]
        r = s.put(f"{BASE_URL}/api/product-categories/{cid}", json={"name": f"TEST_Upd2{TAG}", "color": "#10B981"})
        assert r.status_code == 200
        c = next(c for c in s.get(f"{BASE_URL}/api/product-categories").json() if c["id"] == cid)
        assert c["name"] == f"TEST_Upd2{TAG}" and c["color"] == "#10B981"
        # rename to other existing name -> 400 ; same name own -> 200
        assert s.put(f"{BASE_URL}/api/product-categories/{cid}", json={"name": f"TEST_CAT{TAG}", "color": "#10B981"}).status_code == 400
        assert s.put(f"{BASE_URL}/api/product-categories/{cid}", json={"name": f"test_upd2{TAG}", "color": "#10B981"}).status_code == 200

    def test_update_invalid_and_missing(self, s):
        assert s.put(f"{BASE_URL}/api/product-categories/bad", json={"name": "x"}).status_code == 400
        assert s.put(f"{BASE_URL}/api/product-categories/{'0'*24}", json={"name": f"TEST_zz{TAG}"}).status_code == 404
        assert s.delete(f"{BASE_URL}/api/product-categories/{'0'*24}").status_code == 404

    def test_unauth(self):
        assert requests.get(f"{BASE_URL}/api/product-categories").status_code in (401, 403)


class TestSalesWithCategory:
    def test_create_sale_with_category_and_count(self, s, ctx):
        cid = mk_cat(s, ctx, f"TEST_Sc{TAG}").json()["id"]
        sid = mk_sale(s, ctx, f"TEST_Prod{TAG}", category_id=cid)
        sale = get_sale(s, sid)
        assert sale["category_id"] == cid and sale["category_name"] == f"TEST_Sc{TAG}"
        c = next(c for c in s.get(f"{BASE_URL}/api/product-categories").json() if c["id"] == cid)
        assert c["sales_count"] == 1

    def test_patch_category(self, s, ctx):
        cid = mk_cat(s, ctx, f"TEST_Pc{TAG}").json()["id"]
        sid = mk_sale(s, ctx, f"TEST_Patch{TAG}")
        assert get_sale(s, sid)["category_id"] == ""
        r = s.patch(f"{BASE_URL}/api/sales/{sid}", json={"category_id": cid})
        assert r.status_code == 200, r.text
        assert get_sale(s, sid)["category_name"] == f"TEST_Pc{TAG}"
        s.patch(f"{BASE_URL}/api/sales/{sid}", json={"category_id": ""})
        assert get_sale(s, sid)["category_id"] == ""

    def test_delete_category_clears_sales(self, s, ctx):
        cid = mk_cat(s, ctx, f"TEST_Del{TAG}").json()["id"]
        sid = mk_sale(s, ctx, f"TEST_DelP{TAG}", category_id=cid)
        assert s.delete(f"{BASE_URL}/api/product-categories/{cid}").status_code == 200
        ctx["cats"].remove(cid)
        sale = get_sale(s, sid)
        assert sale["category_id"] == "" and sale["category_name"] == ""


class TestProductNamesAndBulk:
    def test_product_names(self, s, ctx):
        cid = mk_cat(s, ctx, f"TEST_Pn{TAG}").json()["id"]
        mk_sale(s, ctx, f"TEST_Name{TAG}", day="01")
        mk_sale(s, ctx, f"TEST_Name{TAG}", category_id=cid, day="02")
        names = s.get(f"{BASE_URL}/api/sales/product-names").json()
        n = next(x for x in names if x["name"] == f"TEST_Name{TAG}")
        assert n["count"] == 2 and n["category_id"] == cid  # latest created has category

    def test_bulk_rename_merge_and_category(self, s, ctx):
        cid = mk_cat(s, ctx, f"TEST_Bk{TAG}").json()["id"]
        a = mk_sale(s, ctx, f"TEST_Portachiavi A{TAG}")
        b = mk_sale(s, ctx, f"TEST_portachiavi a {TAG}")
        r = s.post(f"{BASE_URL}/api/sales/bulk-rename", json={
            "product_names": [f"TEST_Portachiavi A{TAG}", f"TEST_portachiavi a {TAG}"],
            "new_name": f"  TEST_Merged{TAG} ", "category_id": cid})
        assert r.status_code == 200, r.text
        assert r.json()["matched"] == 2 and r.json()["updated"] == 2
        for sid in (a, b):
            sale = get_sale(s, sid)
            assert sale["product_name"] == f"TEST_Merged{TAG}" and sale["category_id"] == cid
        names = s.get(f"{BASE_URL}/api/sales/product-names").json()
        assert next(x for x in names if x["name"] == f"TEST_Merged{TAG}")["count"] == 2

    def test_bulk_category_only_and_clear(self, s, ctx):
        cid = mk_cat(s, ctx, f"TEST_Bo{TAG}").json()["id"]
        sid = mk_sale(s, ctx, f"TEST_Only{TAG}")
        r = s.post(f"{BASE_URL}/api/sales/bulk-rename", json={"product_names": [f"TEST_Only{TAG}"], "category_id": cid})
        assert r.status_code == 200 and get_sale(s, sid)["product_name"] == f"TEST_Only{TAG}"
        assert get_sale(s, sid)["category_id"] == cid
        r = s.post(f"{BASE_URL}/api/sales/bulk-rename", json={"product_names": [f"TEST_Only{TAG}"], "category_id": ""})
        assert r.status_code == 200 and get_sale(s, sid)["category_id"] == ""

    def test_bulk_validation(self, s):
        assert s.post(f"{BASE_URL}/api/sales/bulk-rename", json={"product_names": []}).status_code == 400
        assert s.post(f"{BASE_URL}/api/sales/bulk-rename", json={"product_names": ["x"]}).status_code == 400
        assert s.post(f"{BASE_URL}/api/sales/bulk-rename", json={"product_names": ["x"], "new_name": "  "}).status_code == 400
        assert s.post(f"{BASE_URL}/api/sales/bulk-rename", json={"product_names": ["x"], "category_id": "0" * 24}).status_code == 404
        assert s.post(f"{BASE_URL}/api/sales/bulk-rename", json={"product_names": ["x"], "category_id": "bad"}).status_code == 404


class TestAnalyticsByCategory:
    def test_by_category(self, s, ctx):
        day = "2012-07-10"
        cid = mk_cat(s, ctx, f"TEST_An{TAG}", "#EC4899").json()["id"]
        r1 = s.post(f"{BASE_URL}/api/sales", json={"date": day, "product_name": f"TEST_A{TAG}", "sale_price": 20, "source_module": "manuale", "category_id": cid})
        r2 = s.post(f"{BASE_URL}/api/sales", json={"date": day, "product_name": f"TEST_B{TAG}", "sale_price": 5, "source_module": "manuale"})
        ctx["sales"] += [i["id"] for r in (r1, r2) for i in r.json()["items"]]
        r = s.get(f"{BASE_URL}/api/stats/analytics", params={"start": day, "end": day})
        assert r.status_code == 200, r.text
        bc = r.json()["by_category"]
        print(bc)
        rows = bc if isinstance(bc, list) else bc.get("rows", bc)
        cat = next(x for x in rows if x.get("name") == f"TEST_An{TAG}")
        none = next(x for x in rows if x.get("name") == "Senza categoria")
        assert cat["revenue"] == 20 and cat.get("color_hex") == "#EC4899"
        assert none["revenue"] == 5
