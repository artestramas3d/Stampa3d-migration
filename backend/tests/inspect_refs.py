import os, requests, json, sys
BASE = "https://filament-profit.preview.emergentagent.com"
s = requests.Session()
r = s.post(f"{BASE}/api/auth/login", json={"email": os.environ["TEST_USER_EMAIL"], "password": os.environ["TEST_USER_PASSWORD"]})
print("login", r.status_code)
fil = s.get(f"{BASE}/api/filaments").json()
for f in fil:
    print("FIL", f["id"], f.get("material_type"), f.get("variant"), f.get("color"), f.get("brand"), f.get("remaining_grams"), f.get("color_hex"))
for p in s.get(f"{BASE}/api/printers").json():
    print("PRN", p["id"], p.get("name"))
for a in s.get(f"{BASE}/api/accessories").json():
    print("ACC", a["id"], a.get("name"), a.get("stock_quantity"), a.get("unit_cost"))
sales = s.get(f"{BASE}/api/sales").json()
print("sales count", len(sales))
if sales:
    print(json.dumps(sales[0], indent=1)[:1500])
rec = s.get(f"{BASE}/api/sales/recent").json()
print("recent", len(rec), rec[0].keys() if rec else None)
