import os
import requests
BASE = "https://filament-profit.preview.emergentagent.com"
s = requests.Session()
s.post(f"{BASE}/api/auth/login", json={"email": os.environ["TEST_USER_EMAIL"], "password": os.environ["TEST_USER_PASSWORD"]})
for sid in ["6b0bffff9eecad94c7d95b52", "6b0bffff9eecad94c7d95b53", "6b0bffff9eecad94c7d95b54", "6b0c00619eecad94c7d95b61"]:
    print("del", sid, s.delete(f"{BASE}/api/sales/{sid}").status_code)
fils = {f["id"]: f for f in s.get(f"{BASE}/api/filaments").json()}
for fid in ["6ac7f8eb693213fac2200be9", "6ac7f8eb693213fac2200bea"]:
    f = dict(fils[fid]); f.pop("id", None); f["remaining_grams"] = 1000.0
    r = s.put(f"{BASE}/api/filaments/{fid}", json=f)
    print("fil restore", fid, r.status_code, r.text[:150])
accs = {a["id"]: a for a in s.get(f"{BASE}/api/accessories").json()}
a = dict(accs["69c8071afd5f63ad51045a80"]); a.pop("id", None); a["stock_quantity"] = 100
r = s.put(f"{BASE}/api/accessories/69c8071afd5f63ad51045a80", json=a)
print("acc restore", r.status_code, r.text[:150])
print([(f["color"], f["remaining_grams"]) for f in s.get(f"{BASE}/api/filaments").json()])
print([(x["name"], x["stock_quantity"]) for x in s.get(f"{BASE}/api/accessories").json()])
print("sales left", [x["product_name"] for x in s.get(f"{BASE}/api/sales").json()])
