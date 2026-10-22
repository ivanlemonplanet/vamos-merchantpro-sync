"""
Test skripta za probni uvoz 5 reprezentativnih artikala na MerchantPro.
Artikli pokrivaju 5 različitih kategorija:
1. RS20345 - Automobil Rastar-BMW i4 1:14 (Vozila, letelice i garaže)
2. PZ10028 - Podne pazle alfabet 32x31x1cm (Slagalice)
3. AQ10420 - AQUA SAND 1/1 (Kreativni setovi)
4. BI98827 - Biggies 45cm - Jednorog (Plišane igračke)
5. KH25102 - KARCHER USISIVAČ T 10/1 *EU (Usisivači i paročistači)
"""
import os
import sys
import json
import time

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from vamos_client import VamosClient
from merchantpro_client import MerchantProClient
from mapping import build_merchantpro_payload, should_include

TARGET_SKUS = ["RS20345", "PZ10028", "AQ10420", "BI98827", "KH25102"]

def main():
    print("=" * 70)
    print("POKREĆEM PROBNI UVOZ 5 ARTIKALA NA MERCHANTPRO")
    print(f"Izabrani SKU-ovi: {TARGET_SKUS}")
    print("=" * 70)

    vamos = VamosClient()
    prods = vamos.get_products()
    stocks = vamos.get_stocks()
    xml_catalog = vamos.get_xml_enrichment()

    prods_by_code = {str(p.get("productCode", "")).strip().upper(): p for p in prods if p.get("productCode")}
    merchantpro = MerchantProClient()

    margin = float(os.getenv("PRICE_MARGIN", 1.20))
    supplier_id = int(os.getenv("VAMOS_SUPPLIER_ID", 205))

    success = 0
    errors = 0

    for sku in TARGET_SKUS:
        api_p = prods_by_code.get(sku)
        if not api_p:
            print(f"[GREŠKA] Artikal {sku} nije pronađen na Ares REST API!")
            errors += 1
            continue

        xml_info = xml_catalog.get(sku)
        p_id = api_p.get("productId")
        stock_qty = stocks.get(p_id, 0)

        existing = merchantpro.find_product_by_ext_ref(sku)
        has_existing_images = bool(existing and (existing.get("images") or existing.get("image_id")))

        payload = build_merchantpro_payload(
            api_p,
            xml_info,
            stock=stock_qty,
            price_margin=margin,
            supplier_id=supplier_id,
            include_images=not has_existing_images
        )

        print(f"\n--- Šaljem na sajt: [{sku}] {payload['name']} ---")
        print(f"Kategorija ID: {payload['category_id']}")
        print(f"Lager: {payload['stock']} | Dobavljač ID: {supplier_id}")
        print(f"Nabavna cena: {api_p.get('vpData', {}).get('priceListValue')} RSD -> Prodajna NETO: {payload['price_net']} RSD (sa PDV: {round(payload['price_net']*1.2, 2)} RSD)")
        if payload.get("images"):
            print(f"Slika: {payload['images'][0]['url']}")

        try:
            if existing:
                res = merchantpro.update_product(existing["id"], payload)
                mp_id = existing["id"]
                print(f"  -> Uspešno AŽURIRAN na MerchantPro (ID: {mp_id})")
            else:
                res = merchantpro.create_product(payload)
                mp_id = res.get("data", {}).get("id") or res.get("id")
                print(f"  -> Uspešno KREIRAN na MerchantPro (Dodeljen ID: {mp_id})")
            success += 1
            time.sleep(0.5)
        except Exception as e:
            print(f"  -> GREŠKA pri slanju na MerchantPro: {e}")
            errors += 1

    print("\n" + "=" * 70)
    print(f"ZAVRŠEN PROBNI UVOZ: Uspešno {success}/5 | Greške: {errors}")
    print("=" * 70)

if __name__ == "__main__":
    main()
