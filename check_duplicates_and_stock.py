import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, r"c:\Users\Korisnik\Downloads\vamos-merchantpro-sync")

from vamos_client import VamosClient
from mapping import should_include
from collections import Counter

v = VamosClient()
prods = v.get_products()
stocks = v.get_stocks()
xml_cat = v.get_xml_enrichment()

in_stock_candidates = []
zero_stock_count = 0

for p in prods:
    code = str(p.get("productCode", "")).strip()
    xml = xml_cat.get(code.upper())
    inc, reason = should_include(p, xml)
    if not inc:
        continue
    pid = p.get("productId")
    qty = stocks.get(pid, 0)
    if qty <= 0:
        zero_stock_count += 1
        continue
    in_stock_candidates.append((p, xml, qty))

print(f"\nArtikala koji ispunjavaju filtere i NEMAJU lager (lager == 0): {zero_stock_count} (ISKLJUČUJU SE)")
print(f"Artikala koji ispunjavaju filtere I IMAJU LAGER > 0: {len(in_stock_candidates)}")

# 1. Provera duplikata po SKU
skus = [p[0].get("productCode", "").strip().upper() for p in in_stock_candidates]
sku_counts = Counter(skus)
dup_skus = {k: v for k, v in sku_counts.items() if v > 1}
print(f"\nDuplikata po SKU šifri: {len(dup_skus)}")

# 2. Provera duplikata po EAN (Barkodu)
eans = []
for p, xml, qty in in_stock_candidates:
    ean = str(p.get("barcode") or (xml.get("ean") if xml else "")).strip()
    if ean and ean != "0":
        eans.append(ean)
ean_counts = Counter(eans)
dup_eans = {k: v for k, v in ean_counts.items() if v > 1}
print(f"Duplikata po EAN/Barkodu: {len(dup_eans)}")
for ean, cnt in list(dup_eans.items())[:10]:
    items = [
        f"[{prod.get('productCode')}] {prod.get('productName')} (Lager: {q})"
        for prod, xml, q in in_stock_candidates
        if str(prod.get("barcode") or (xml.get("ean") if xml else "")).strip() == ean
    ]
    print(f"  • EAN {ean} ({cnt}x): {items}")

# 3. Provera duplikata po Nazivu
titles = [
    str(xml.get("title") if xml else prod.get("productName")).strip().lower()
    for prod, xml, qty in in_stock_candidates
]
title_counts = Counter(titles)
dup_titles = {k: v for k, v in title_counts.items() if v > 1}
print(f"\nDuplikata po istom nazivu: {len(dup_titles)}")
for t, cnt in list(dup_titles.items())[:10]:
    items = [
        f"[{prod.get('productCode')}] Lager: {q}"
        for prod, xml, q in in_stock_candidates
        if str(xml.get("title") if xml else prod.get("productName")).strip().lower() == t
    ]
    print(f"  • Naziv '{t}' ({cnt}x): {items}")
