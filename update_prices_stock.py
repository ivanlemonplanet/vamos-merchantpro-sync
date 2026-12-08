"""
Optimizovana skripta za periodično ažuriranje cena i stanja zaliha (Vamos Toys & Kärcher -> MerchantPro).

OPTIMIZACIJE:
1. Preuzima samo ažurne cene i stanje sa Ares REST API-ja.
2. Preuzima postojeće proizvode dobavljača sa sajta preko supplier_id u samo nekoliko brzih bulk poziva.
3. Izvršavanje traje svega nekoliko sekundi (štedi GitHub Actions minute).
4. Automatski postavlja stock: 0 i inventory_enabled: "on" za rasprodate artikle.
"""
import os
import sys
import time
import argparse
import urllib3
from dotenv import load_dotenv

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
load_dotenv()

from vamos_client import VamosClient
from merchantpro_client import MerchantProClient


def log(msg):
    print(f"[update_stock_vamos] {msg}", flush=True)


def main():
    parser = argparse.ArgumentParser(description="Brzi update cena i stanja za Vamos Toys & Kärcher.")
    parser.add_argument("--live", action="store_true", help="Ako je navedeno, šalju se PATCH izmene na MerchantPro sajt.")
    args = parser.parse_args()

    is_live = args.live
    start_time = time.time()

    if not is_live:
        log("POKRENUTO U DRY-RUN REŽIMU (nema izmena na sajtu). Za live pokrenite sa --live")
    else:
        log("POKRENUTO U LIVE REŽIMU - ažuriraju se cene i zalihe na sajtu!")

    margin = float(os.getenv("PRICE_MARGIN", 1.20))
    supplier_id_str = os.getenv("VAMOS_SUPPLIER_ID", "").strip()

    # 1. Preuzimanje sa Vamos API
    vamos = VamosClient()
    api_products = vamos.get_products()
    api_by_code = {str(p.get("productCode", "")).strip().upper(): p for p in api_products if p.get("productCode")}
    stocks = vamos.get_stocks()
    log(f"Preuzeto sa Vamos API: {len(api_products)} proizvoda, {len(stocks)} stanja.")

    # 2. Preuzimanje sa MerchantPro
    merchantpro = MerchantProClient()
    mp_products = []

    if supplier_id_str:
        supplier_id = int(supplier_id_str)
        log(f"Preuzimam proizvode dobavljača ID {supplier_id} sa sajta...")
        mp_products = merchantpro.get_products_by_supplier(supplier_id)
        log(f"Pronađeno {len(mp_products)} proizvoda dobavljača na sajtu.")
    else:
        log("VAMOS_SUPPLIER_ID nije definisan u .env fajlu. Za ažuriranje postojećih proizvoda potrebno je uneti ID dobavljača.")
        return

    # 3. Poređenje stanja i cena
    updated = 0
    unchanged = 0
    errors = 0

    for p in mp_products:
        p_id = p["id"]
        ext_ref = str(p.get("ext_ref", "")).strip().upper()
        current_stock = p.get("stock")
        current_price_net = p.get("price_net")
        current_inv = p.get("inventory_enabled")

        api_item = api_by_code.get(ext_ref)
        if not api_item:
            # Artikal više ne postoji u katalogu dobavljača -> postavi lager na 0
            target_stock = 0
            target_price_net = None
        else:
            item_id = api_item.get("productId")
            target_stock = int(stocks.get(item_id, 0))
            vp_price = float(api_item.get("vpData", {}).get("priceListValue", 0))
            target_price_net = round(vp_price * margin, 2) if vp_price > 0 else None
            if target_price_net is not None and (target_price_net * 1.2) < 500:
                target_price_net = round(target_price_net * 2, 2)

        stock_changed = (current_stock != target_stock)
        inv_needs_enable = (current_inv != "on")
        price_changed = False
        if target_price_net is not None and current_price_net is not None:
            price_changed = abs(float(current_price_net) - target_price_net) > 0.01

        if not (stock_changed or price_changed or inv_needs_enable):
            unchanged += 1
            continue

        patch_payload = {
            "stock": target_stock,
            "inventory_enabled": "on",
        }
        if price_changed and target_price_net is not None:
            patch_payload["price_net"] = target_price_net

        if is_live:
            try:
                merchantpro.update_product(p_id, patch_payload)
                updated += 1
                status_desc = "RASPRODATO (0)" if target_stock == 0 else f"lager={target_stock}"
                log(f"  Ažuriran ID {p_id} ({ext_ref}): {status_desc}, cena={target_price_net or current_price_net}")
                time.sleep(0.6)
            except Exception as e:
                errors += 1
                log(f"  GREŠKA pri ažuriranju ID {p_id} ({ext_ref}): {e}")
        else:
            updated += 1
            status_desc = "RASPRODATO (0)" if target_stock == 0 else f"lager={target_stock}"
            log(f"  [DRY-RUN bi ažurirao] ID {p_id} ({ext_ref}): {status_desc}, cena={target_price_net or current_price_net}")

    elapsed = time.time() - start_time
    log("--- ZAVRŠENO ---")
    log(f"Za ažuriranje: {updated} | Bez promena: {unchanged} | Greške: {errors} | Vreme: {elapsed:.1f}s")


if __name__ == "__main__":
    main()
