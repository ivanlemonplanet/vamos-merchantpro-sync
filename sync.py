"""
Glavna skripta za sinhronizaciju: Vamos Toys & Kärcher -> MerchantPro.

SIGURNOST:
Podrazumevano je uključen DRY-RUN režim (ništa se ne upisuje na sajt).
Za stvarno kreiranje/ažuriranje na sajtu, skripta se mora pokrenuti sa flagom:
    python sync.py --live
"""
import os
import sys
import time
import argparse
from dotenv import load_dotenv

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from vamos_client import VamosClient
from merchantpro_client import MerchantProClient
from mapping import should_include, build_merchantpro_payload, get_category_id

load_dotenv()


def log(msg):
    print(f"[sync_vamos] {msg}", flush=True)


def main():
    parser = argparse.ArgumentParser(description="Sinhronizacija Vamos & Kärcher kataloga sa MerchantPro.")
    parser.add_argument("--live", action="store_true", help="Ako je navedeno, vrši se stvarni upis na MerchantPro sajt.")
    parser.add_argument("--limit", type=int, default=None, help="Ograničenje na prvih N artikala (za testiranje).")
    args = parser.parse_args()

    is_live = args.live
    limit = args.limit

    print("=" * 70)
    if not is_live:
        log("POKRENUTO U DRY-RUN REŽIMU (BEZBEDAN REŽIM)!")
        log("Nijedan proizvod NEĆE biti dodat niti izmenjen na sajtu.")
        log("Za pravi uvoz, pokrenite: python sync.py --live")
    else:
        log("PAŽNJA: POKRENUTO U LIVE REŽIMU - IZMENE ĆE BITI UPISANE NA SAJT!")
    print("=" * 70)

    # 1. Preuzimanje podataka sa Vamos API
    vamos = VamosClient()
    api_products = vamos.get_products()
    stocks = vamos.get_stocks()
    xml_catalog = vamos.get_xml_enrichment()

    # 2. Filtriranje i priprema
    log("Analiziram i filtriram proizvode...")
    eligible_products = []
    excluded_counts = {}
    seen_skus = set()

    for p in api_products:
        code = str(p.get("productCode", "")).strip()
        if not code:
            continue

        xml_info = xml_catalog.get(code.upper())
        inc, reason = should_include(p, xml_info)

        if not inc:
            excluded_counts[reason] = excluded_counts.get(reason, 0) + 1
            continue

        p_id = p.get("productId")
        stock_qty = stocks.get(p_id, 0)
        if stock_qty <= 0:
            excluded_counts["Lager je 0 (isključeno po nalogu)"] = excluded_counts.get("Lager je 0 (isključeno po nalogu)", 0) + 1
            continue

        sku_upper = code.upper()
        if sku_upper in seen_skus:
            excluded_counts["Duplikat po SKU šifri"] = excluded_counts.get("Duplikat po SKU šifri", 0) + 1
            continue
        seen_skus.add(sku_upper)

        eligible_products.append((p, xml_info, stock_qty))

    log("\n--- REZULTAT FILTRIRANJA ---")
    log(f"Ukupno artikala na API-ju: {len(api_products)}")
    log(f"Kvalifikovano za uvoz (Igračke + Kärcher): {len(eligible_products)}")
    log("Isključeno po kategorijama/pravilima:")
    for reason, count in sorted(excluded_counts.items(), key=lambda x: -x[1]):
        log(f"  • {reason}: {count} artikala")

    if limit:
        eligible_products = eligible_products[:limit]
        log(f"\nTEST OGRANIČENJE: obrađujem samo prvih {limit} artikala.")

    # 3. Prikaz uzorka pripremljenih payload-a
    margin = float(os.getenv("PRICE_MARGIN", 1.20))
    supplier_id = int(os.getenv("VAMOS_SUPPLIER_ID", 205))
    log(f"\nPrimenjena marža na nabavnu cenu: {(margin - 1) * 100:.0f}% (faktor: {margin}) | Dobavljač ID: {supplier_id}")

    log("\n--- PRIMERI PRIPREMLJENIH PROIZVODA ZA UVOZ ---")
    for i, (p, xml_info, stock_qty) in enumerate(eligible_products[:5], 1):
        payload = build_merchantpro_payload(p, xml_info, stock=stock_qty, price_margin=margin, supplier_id=supplier_id)
        vp_raw = p.get("vpData", {}).get("priceListValue", 0)
        source = xml_info.get("source") if xml_info else "samo_api"
        log(f"{i}. [{payload['sku']}] {payload['name']}")
        log(f"   Izvor: {source} | Kategorija ID: {payload['category_id']} | Lager: {payload['stock']}")
        log(f"   Nabavna VP cena: {vp_raw} RSD -> Vaša prodajna cena (bez PDV): {payload['price_net']} RSD (sa PDV: {round(payload['price_net'] * 1.2, 2)} RSD)")
        if payload.get("images"):
            log(f"   Slika: {payload['images'][0]['url']}")
        log("-" * 65)

    if not is_live:
        log("\n[DRY-RUN ZAVRŠEN] Analiza uspešno izvršena. Baza na sajtu NIJE menjana.")
        return

    # 4. LIVE IZVRŠENJE (samo ako je prosleđeno --live)
    merchantpro = MerchantProClient()
    created, updated, failed = 0, 0, 0

    log("\nPreuzimam postojeće proizvode dobavljača sa sajta...")
    existing_list = merchantpro.get_products_by_supplier(supplier_id)
    existing_by_ref = {str(p.get("ext_ref", "")).strip().upper(): p for p in existing_list if p.get("ext_ref")}
    log(f"Pronađeno {len(existing_by_ref)} postojećih proizvoda dobavljača na sajtu.")

    total_count = len(eligible_products)
    log(f"\nPokrećem slanje na MerchantPro sajt (ukupno artikala: {total_count})...")
    for i, (p, xml_info, stock_qty) in enumerate(eligible_products, 1):
        sku = str(p.get("productCode", "")).strip()
        sku_upper = sku.upper()
        try:
            existing = existing_by_ref.get(sku_upper)
            has_existing_images = bool(existing and (existing.get("images") or existing.get("image_id")))

            payload = build_merchantpro_payload(
                p, xml_info, stock=stock_qty, price_margin=margin, supplier_id=supplier_id, include_images=not has_existing_images
            )

            if existing:
                merchantpro.update_product(existing["id"], payload)
                updated += 1
                log(f"  [{i}/{total_count}] Ažuriran: {sku} - {payload['name']}")
            else:
                res = merchantpro.create_product(payload)
                if res and res.get("data"):
                    existing_by_ref[sku_upper] = res["data"]
                created += 1
                log(f"  [{i}/{total_count}] Kreiran: {sku} - {payload['name']}")

        except Exception as e:
            failed += 1
            log(f"  [{i}/{total_count}] GREŠKA za SKU {sku}: {e}")

    log(f"\n--- ZAVRŠENO LIVE AŽURIRANJE ---")
    log(f"Kreirano novih: {created} | Ažurirano postojećih: {updated} | Greške: {failed}")


if __name__ == "__main__":
    main()
