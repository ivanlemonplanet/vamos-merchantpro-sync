import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, r"c:\Users\Korisnik\Downloads\vamos-merchantpro-sync")
from vamos_client import VamosClient
from mapping import should_include

v = VamosClient()
prods = v.get_products()
stocks = v.get_stocks()
xml_cat = v.get_xml_enrichment()

by_cat = {}
for p in prods:
    code = str(p.get("productCode", "")).strip()
    xml = xml_cat.get(code.upper())
    inc, _ = should_include(p, xml)
    if inc and xml and xml.get("image") and stocks.get(p.get("productId"), 0) > 0:
        c = xml.get("category_path", "")
        if c not in by_cat:
            by_cat[c] = (p, xml, stocks.get(p.get("productId"), 0))

print(f"Pronađeno {len(by_cat)} kategorija sa proizvodima koji imaju sliku i lager > 0:")
for i, (cat, (p, xml, stock)) in enumerate(list(by_cat.items())[:10], 1):
    print(f"{i}. [{xml['sku']}] {xml['title']}")
    print(f"   Kategorija: {cat} | Lager: {stock} | Cena: {p.get('vpData', {}).get('priceListValue')} RSD")
    print(f"   Slika: {xml['image']}")
