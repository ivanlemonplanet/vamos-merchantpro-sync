"""
Klijent za komunikaciju sa Vamos / Ares REST API-jem i XML katalozima.
Dokumentacija servisa: DevelopmentStudio_api_service_Ares_v2.pdf
"""
import os
import sys
import time
import requests
import urllib3
import xml.etree.ElementTree as ET
from dotenv import load_dotenv

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

ENV_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
load_dotenv(ENV_PATH)


class VamosClient:
    def __init__(self, api_key=None, base_url=None):
        self.base_url = (base_url or os.getenv("VAMOS_API_BASE_URL", "http://sales.itstore.rs/api/")).rstrip("/") + "/"
        self.api_key = (api_key or os.getenv("VAMOS_API_KEY", "")).strip()

        if not self.api_key:
            raise ValueError("Nedostaje VAMOS_API_KEY u okruženju ili .env fajlu!")

        self.session = requests.Session()
        self.session.headers.update({
            "Api-Key": self.api_key,
            "Accept": "application/json",
            "Content-Type": "application/json",
        })

        self.toys_xml_url = os.getenv(
            "VAMOS_TOYS_XML_URL",
            "https://vamos.rs/wp-content/uploads/woo-feed/custom/xml/planetaproductsfeed.xml"
        ).strip()
        self.comfy_xml_url = os.getenv(
            "VAMOS_COMFY_XML_URL",
            "https://comfy.rs/wp-content/uploads/woo-feed/custom/xml/planetaproductsfeed.xml"
        ).strip()

    def get_products(self, page_size=1000):
        """
        Preuzima sve proizvode sa Ares REST API-ja kroz paginaciju.
        """
        endpoint = f"{self.base_url}products"
        all_products = []
        page = 1

        print(f"[VamosClient] Preuzimam proizvode sa REST API ({endpoint})...", flush=True)

        while True:
            for attempt in range(1, 4):
                try:
                    resp = self.session.get(endpoint, params={"PageSize": page_size, "PageNumber": page}, timeout=60)
                    resp.raise_for_status()
                    data = resp.json()
                    break
                except Exception as e:
                    if attempt < 3:
                        time.sleep(3 * attempt)
                    else:
                        raise RuntimeError(f"Neuspešno preuzimanje proizvoda sa strane {page}: {e}")

            if not data:
                break

            all_products.extend(data)
            print(f"[VamosClient] Stranica {page}: preuzeto {len(data)} artikala (ukupno: {len(all_products)})", flush=True)

            if len(data) < page_size:
                break
            page += 1

        print(f"[VamosClient] Ukupno preuzeto {len(all_products)} proizvoda sa REST API.", flush=True)
        return all_products

    def get_stocks(self, page_size=1000):
        """
        Preuzima stanje lagera sa Ares REST API-ja (/products/stocks).
        Vraća rečnik {productId: stock_quantity}.
        """
        endpoint = f"{self.base_url}products/stocks"
        stock_by_product_id = {}
        page = 1

        print(f"[VamosClient] Preuzimam zalihe sa REST API ({endpoint})...", flush=True)

        while True:
            for attempt in range(1, 4):
                try:
                    resp = self.session.get(endpoint, params={"PageSize": page_size, "PageNumber": page}, timeout=60)
                    resp.raise_for_status()
                    data = resp.json()
                    break
                except Exception as e:
                    if attempt < 3:
                        time.sleep(3 * attempt)
                    else:
                        raise RuntimeError(f"Neuspešno preuzimanje zaliha sa strane {page}: {e}")

            if not data:
                break

            for item in data:
                p_id = item.get("productId")
                if p_id is not None:
                    try:
                        qty = float(item.get("quantity", 0))
                    except (ValueError, TypeError):
                        qty = 0.0
                    stock_by_product_id[p_id] = int(qty)

            if len(data) < page_size:
                break
            page += 1

        print(f"[VamosClient] Preuzeto stanje za {len(stock_by_product_id)} proizvoda.", flush=True)
        return stock_by_product_id

    def get_xml_enrichment(self):
        """
        Preuzima i parsira XML feedove:
        1. Vamos igračke (vamos.rs) -> preuzimaju se sve igračke
        2. Comfy (comfy.rs) -> preuzimaju se SAMO Kärcher artikli (isključuju se bazeni i letnji program)

        Vraća rečnik {SKU: {title, description, image, category_path, brand, origin, age, gender, weight}}
        """
        enrichment_by_sku = {}

        # 1. Vamos Igračke XML
        print(f"[VamosClient] Preuzimam XML Vamos igračke sa {self.toys_xml_url}...", flush=True)
        try:
            r_toys = requests.get(self.toys_xml_url, timeout=90)
            r_toys.raise_for_status()
            root_toys = ET.fromstring(r_toys.content)

            toys_count = 0
            for p in root_toys.findall("product"):
                sku = (p.findtext("sku") or "").strip()
                if not sku:
                    continue
                
                # Ignoriši veleprodajne duplikate sa prefiksom VP-
                if sku.startswith("VP-"):
                    continue

                sku_upper = sku.upper()
                enrichment_by_sku[sku_upper] = {
                    "sku": sku,
                    "title": (p.findtext("title") or "").strip(),
                    "description": (p.findtext("description") or "").strip(),
                    "image": (p.findtext("image_link") or "").strip(),
                    "category_path": (p.findtext("category_path") or "").strip(),
                    "brand": (p.findtext("brand") or "").strip(),
                    "producer": (p.findtext("proizvodjac") or "").strip(),
                    "origin": (p.findtext("zemlja_porekla") or "").strip(),
                    "age": (p.findtext("uzrast") or "").strip(),
                    "gender": (p.findtext("pol") or "").strip(),
                    "weight": (p.findtext("weight") or "").strip(),
                    "source": "vamos_toys"
                }
                toys_count += 1
            print(f"[VamosClient] Učitano {toys_count} igračaka iz Vamos XML-a.", flush=True)
        except Exception as e:
            print(f"[VamosClient] UPOZORENJE: Greška pri preuzimanju Vamos XML-a: {e}", flush=True)

        # 2. Comfy XML (SAMO Kärcher artikli!)
        print(f"[VamosClient] Preuzimam XML Comfy (Kärcher) sa {self.comfy_xml_url}...", flush=True)
        try:
            r_comfy = requests.get(self.comfy_xml_url, timeout=90)
            r_comfy.raise_for_status()
            root_comfy = ET.fromstring(r_comfy.content)

            karcher_count = 0
            for p in root_comfy.findall("product"):
                sku = (p.findtext("sku") or "").strip()
                if not sku:
                    continue

                cat = (p.findtext("category_path") or "").strip().lower()
                title = (p.findtext("title") or "").strip()

                # ISKLJUČI sve bazene, jacuzzi i letnje rekvizite
                if any(w in cat for w in ["bazen", "jacuzzi", "đakuzi", "rekviziti za vodu", "plivanj"]):
                    continue

                # Zadrži samo Kärcher artikle
                is_karcher = ("karcher" in cat or "karcher" in title.lower() or "professional" in cat)
                if not is_karcher:
                    continue

                sku_upper = sku.upper()
                enrichment_by_sku[sku_upper] = {
                    "sku": sku,
                    "title": title,
                    "description": (p.findtext("description") or "").strip(),
                    "image": (p.findtext("image_link") or "").strip(),
                    "category_path": (p.findtext("category_path") or "").strip(),
                    "brand": "Kärcher",
                    "producer": "Alfred Kärcher SE & Co. KG",
                    "origin": "Nemačka",
                    "age": "",
                    "gender": "",
                    "weight": (p.findtext("weight") or "").strip(),
                    "source": "karcher"
                }
                karcher_count += 1
            print(f"[VamosClient] Učitano {karcher_count} Kärcher artikala iz Comfy XML-a.", flush=True)
        except Exception as e:
            print(f"[VamosClient] UPOZORENJE: Greška pri preuzimanju Comfy XML-a: {e}", flush=True)

        print(f"[VamosClient] Ukupno obogaćenih artikala iz XML-ova: {len(enrichment_by_sku)}", flush=True)
        return enrichment_by_sku
