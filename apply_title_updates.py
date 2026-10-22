"""
Skripta za primenu optimizovanih naziva na MerchantPro.
Podrazumevano pokreće DRY-RUN.
Za stvarno ažuriranje na sajtu:
    python apply_title_updates.py --live
"""
import sys
import os
import json
import argparse
from dotenv import load_dotenv

sys.stdout.reconfigure(encoding="utf-8")
load_dotenv()

from merchantpro_client import MerchantProClient

def log(msg):
    print(f"[optimize_titles] {msg}", flush=True)

def main():
    parser = argparse.ArgumentParser(description="Primena optimizovanih naziva na MerchantPro.")
    parser.add_argument("--live", action="store_true", help="Stvarno ažuriranje naziva na sajtu.")
    parser.add_argument("--limit", type=int, default=None, help="Ograničenje broja artikala za test.")
    args = parser.parse_args()

    json_path = os.path.join(os.path.dirname(__file__), "proposed_title_updates.json")
    if not os.path.exists(json_path):
        log("Greška: nije pronađen proposed_title_updates.json! Prvo pokrenite generate_title_proposals.py.")
        return

    with open(json_path, encoding="utf-8") as f:
        updates = json.load(f)

    if args.limit:
        updates = updates[:args.limit]

    total = len(updates)
    log(f"Učitano {total} predloga za promenu naziva.")

    if not args.live:
        log("POKRENUTO U DRY-RUN REŽIMU (nema izmena na sajtu).")
        log("Prikaz prvih 10 uzoraka koji bi bili izmenjeni:")
        for i, u in enumerate(updates[:10], 1):
            log(f"{i}. [{u['sku']}] (ID: {u['id']})")
            log(f"   Pre:   {u['current_name']}")
            log(f"   Posle: {u['optimized_name']}")
            log("-" * 60)
        log("Za primenu na sajtu pokrenite: python apply_title_updates.py --live")
        return

    log("POKRETANJE LIVE AŽURIRANJA NA SAJTU...")
    mp = MerchantProClient()
    success, failed = 0, 0

    for i, u in enumerate(updates, 1):
        p_id = u["id"]
        new_name = u["optimized_name"]
        try:
            mp.update_product(p_id, {"name": new_name})
            success += 1
            log(f"[{i}/{total}] Ažuriran ID {p_id} ({u['sku']}): {new_name}")
        except Exception as e:
            failed += 1
            log(f"[{i}/{total}] GREŠKA za ID {p_id} ({u['sku']}): {e}")

    log(f"\n--- ZAVRŠENO AŽURIRANJE NAZIVA ---")
    log(f"Uspešno ažurirano: {success} | Greške: {failed}")

if __name__ == "__main__":
    main()
