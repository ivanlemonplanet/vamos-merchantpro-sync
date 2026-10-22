import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, r"c:\Users\Korisnik\Downloads\vamos-merchantpro-sync")

from vamos_client import VamosClient
from merchantpro_client import MerchantProClient
from mapping import build_merchantpro_payload

v = VamosClient()
prods = v.get_products()
stocks = v.get_stocks()
xml_cat = v.get_xml_enrichment()

sku = "RS20345"
p = next(x for x in prods if x.get("productCode") == sku)
xml = xml_cat.get(sku)
stock = stocks.get(p.get("productId"), 0)

payload = build_merchantpro_payload(p, xml, stock=stock, price_margin=1.20, supplier_id=205)

print("PAYLOAD:")
import json
print(json.dumps(payload, ensure_ascii=False, indent=2))

mp = MerchantProClient()
try:
    r = mp.create_product(payload)
    print("SUCCESS:", r)
except Exception as e:
    print("FAILED:", e)
    if hasattr(e, "response") and e.response is not None:
        print("Status:", e.response.status_code)
        print("Response body:", e.response.text)
