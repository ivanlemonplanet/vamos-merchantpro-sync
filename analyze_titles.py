import sys, json
from vamos_client import VamosClient

sys.stdout.reconfigure(encoding='utf-8')
vc = VamosClient()
api_prods = {p.get('productCode'): p for p in vc.get_products()}
all_xml = vc.get_xml_enrichment()

with open('current_supplier_products.json', encoding='utf-8') as f:
    mp_prods = json.load(f)

print(f"Učitano {len(mp_prods)} MerchantPro proizvoda.")

samples_to_show = ['KH25102', 'KH04107', 'KH19520', 'KH61841', 'RS20345', 'RS04499', 'PZ10028', 'BI98827', 'AS27485', 'GN04508', 'ON05013', 'B101']

for sku in samples_to_show:
    api_p = api_prods.get(sku, {})
    xml_p = all_xml.get(sku, {})
    mp_p = next((p for p in mp_prods if p.get('sku') == sku), {})
    
    print(f"\n--- SKU: {sku} ---")
    print(f"API Name: {api_p.get('productName')}")
    print(f"XML Title: {xml_p.get('title')}")
    print(f"MerchantPro Name: {mp_p.get('name')}")
