"""Update stock.json (this repo) and prices.json (the prices repo) from a QuickBooks item list.

usage: python3 -I update.py <items_search output file> <path of the prices repo>
Public files get item code, quantity and sales price only. If the data looks wrong,
it prints STOP, exits 1 and writes nothing, so the site keeps its last good numbers.
"""
import datetime, json, os, re, sys

here = os.path.dirname(os.path.abspath(__file__))
stock_path, price_path = os.path.join(here, "stock.json"), os.path.join(sys.argv[2], "prices.json")
norm = lambda s: re.sub(r"\s+", "", s or "").upper()
load = lambda p, k: json.load(open(p))[k] if os.path.exists(p) else {}

raw = open(sys.argv[1], encoding="utf-8").read()
data = json.loads(raw[raw.index("{"):raw.rindex("}") + 1])
if data.get("next_cursor"):
    sys.exit("STOP: the item list has more pages; it must be fetched whole")
qb = {norm(i.get("sku")): i for i in data["items"]
      if i.get("type") == "Inventory" and i.get("sku") and i.get("quantity_on_hand") is not None}
catalog = json.load(open(os.path.join(here, "catalog.json"), encoding="utf-8"))
codes = [norm(r[0]) for s in catalog["sections"] for r in s["items"]]
found = [c for c in codes if c in qb]
if len(found) < 0.95 * len(codes):
    sys.exit(f"STOP: only {len(found)} of {len(codes)} item codes found in QuickBooks")

old_q, old_p = load(stock_path, "q"), load(price_path, "p")
q = {c: max(0, int(qb[c]["quantity_on_hand"])) for c in found}
gone = [c for c in q if old_q.get(c, 0) > 0 and q[c] == 0]
if len(gone) > 40:
    sys.exit(f"STOP: {len(gone)} items fell to zero at once; check QuickBooks")
p, held, changed = {}, [], []
for c in found:
    new, old = float(qb[c].get("unit_price") or 0), float(old_p.get(c) or 0)
    if old and (new <= 0 or abs(new - old) / old > 0.30):
        held.append(f"{c} {old:.2f}->{new:.2f}"); new = old
    elif old and new != old:
        changed.append(f"{c} {old:.2f}->{new:.2f}")
    p[c] = f"{new:.2f}"

now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
json.dump({"updated": now, "q": q}, open(stock_path, "w"), indent=0)
json.dump({"updated": now, "p": p}, open(price_path, "w"), indent=0)
print(f"OK {len(q)} items, {sum(old_q.get(c) != v for c, v in q.items())} quantities changed")
print("Newly out of stock:", gone or "none")
print("Prices changed:", changed or "none")
print("Prices HELD, ask the owner:", held or "none")
print("Codes missing in QuickBooks:", [c for c in codes if c not in qb] or "none")
