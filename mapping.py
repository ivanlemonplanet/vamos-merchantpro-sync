"""
Mapiranje i transformacija podataka iz Vamos / Ares API-ja i XML kataloga u MerchantPro format.
"""
import os
import json
import re

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
CATEGORY_MAP_FILE = os.path.join(CURRENT_DIR, "category_map.json")

# Učitavanje mapiranih kategorija
if os.path.exists(CATEGORY_MAP_FILE):
    with open(CATEGORY_MAP_FILE, "r", encoding="utf-8") as f:
        CATEGORY_MAP = json.load(f)
else:
    CATEGORY_MAP = {"vamos": {}, "karcher": {}}


def clean_text(text):
    if not text:
        return ""
    return str(text).strip()


def clean_product_name(name):
    """
    Čisti i optimizuje naziv proizvoda:
    1. Uklanja višestruke razmake
    2. Standardizuje razmere (npr. 1/24 -> 1:24, 1/14 -> 1:14)
    3. Uklanja interne oznake pakovanja sa kraja naziva (npr. ' 1/1', ' 1/2', ' 1/6')
    """
    if not name:
        return ""
    cleaned = re.sub(r"\s+", " ", str(name)).strip()
    cleaned = re.sub(r"\b1/(\d+)\b", r"1:\1", cleaned)
    cleaned = re.sub(r"\s+1/\d+\b", "", cleaned)
    return cleaned.strip(" -")


def parse_weight(weight_str):
    """
    Parsira string težine (npr. '0.34 kg' ili '1.2') u float.
    """
    if not weight_str:
        return None
    cleaned = re.sub(r"[^\d.,]", "", str(weight_str)).replace(",", ".")
    try:
        val = float(cleaned)
        return round(val, 3) if val > 0 else None
    except ValueError:
        return None


def should_include(api_product, xml_info):
    """
    Određuje da li proizvod treba uvesti ili ga treba preskočiti.

    Pravila:
    1. USLUGE (grupa '01') se NIKADA ne uvoze.
    2. BAZENI, ĐAKUZIJI i delovi za bazene se NE UVOZE (po nalogu direktora).
    3. Iz Comfy XML-a uvozi se SAMO Kärcher (isključuje se sav ostali letnji program).
    4. Proizvod mora imati definisanu veleprodajnu cenu (> 0).
    """
    grp_code = clean_text(api_product.get("productGroupCode")).upper()
    grp_name = clean_text(api_product.get("productGroupName")).upper()
    title = clean_text(xml_info.get("title") if xml_info else api_product.get("productName")).lower()
    cat_path = clean_text(xml_info.get("category_path") if xml_info else "").lower()

    # 1. Isključi usluge
    if grp_code == "01" or "USLUGE" in grp_name:
        return False, "Usluga dobavljača (ne uvozi se)"

    # 2. Isključi bazene i spa program
    if grp_code == "INBAZEN" or grp_code == "INĐAKUZI":
        return False, "Bazen / Đakuzi (isključeno po nalogu direktora)"

    pool_keywords = ["bazen", "jacuzzi", "đakuzi", "dakuzi", "rekviziti za vodu", "plivanj"]
    for kw in pool_keywords:
        if kw in cat_path or kw in title:
            return False, f"Pronađena ključna reč za bazene/letnji program: '{kw}'"

    # 3. Comfy feed provera: dozvoljen samo Kärcher
    if xml_info and xml_info.get("source") == "karcher":
        is_karcher = ("karcher" in cat_path or "karcher" in title or "professional" in cat_path or grp_code == "KH")
        if not is_karcher:
            return False, "Comfy artikal koji nije Kärcher"

    # Ako je grupa sa Intex prefiksom, a nije prošla kroz Kärcher ili igračke
    if grp_code.startswith("IN") and not (xml_info and xml_info.get("source") == "vamos_toys"):
        # INTEX artikli koji nisu igračke (čamci, dušeci, rezervni delovi) - preskaču se po nalogu za letnji program
        return False, f"Intex letnji/naduvanje program ({grp_name})"

    # 4. Provera cene
    vp_price = api_product.get("vpData", {}).get("priceListValue", 0)
    try:
        vp_val = float(vp_price)
        if vp_val <= 0:
            return False, f"Cena je 0 ili negativna ({vp_val})"
    except (ValueError, TypeError):
        return False, f"Neispravna cena ({vp_price})"

    return True, "OK"


def get_category_id(xml_info):
    """
    Pronalazi odgovarajući MerchantPro category_id na osnovu XML category_path.
    """
    if not xml_info:
        return 184  # Podrazumevano: IGRAČKE

    cat_path = clean_text(xml_info.get("category_path"))
    source = xml_info.get("source", "vamos_toys")

    if source == "karcher":
        # Proveri u karcher mapi
        k_map = CATEGORY_MAP.get("karcher", {})
        if cat_path in k_map:
            return k_map[cat_path]
        # Ako sadrži usisivač
        if "usisiva" in cat_path.lower():
            return 476  # Usisivači i paročistači
        if "perač" in cat_path.lower() or "kompresor" in cat_path.lower():
            return 424  # Perači pod pritiskom
        return 197  # Podrazumevano: ALATI

    # Vamos igračke
    v_map = CATEGORY_MAP.get("vamos", {})
    if cat_path in v_map:
        return v_map[cat_path]

    # Pretraga po delu naziva kategorije
    c_low = cat_path.lower()
    if "vozil" in c_low or "auto" in c_low:
        return 584  # Vozila, letelice i garaže
    if "kreativ" in c_low:
        return 1616  # Kreativni setovi
    if "društven" in c_low or "drustven" in c_low or "puzz" in c_low:
        return 227  # Društvene igre
    if "lutk" in c_low:
        return 592  # Lutke
    if "figur" in c_low:
        return 353  # Igračke figure
    if "pliš" in c_low or "plis" in c_low:
        return 239  # Plišane igračke
    if "bebe" in c_low:
        return 240  # Igračke za bebe
    if "muzič" in c_low or "muzic" in c_low:
        return 355  # Muzičke igračke
    if "oruž" in c_low or "oruz" in c_low or "pištolj" in c_low or "pušk" in c_low:
        return 585  # Oružje

    return 184  # Podrazumevano: IGRAČKE


def build_description(xml_info):
    """
    Gradi formatiran opis artikla, uključujući uzrast, pol, zemlju porekla i uvoznika ako postoje.
    """
    parts = []
    base_desc = clean_text(xml_info.get("description")) if xml_info else ""
    if base_desc:
        parts.append(base_desc)

    specs = []
    if xml_info:
        age = clean_text(xml_info.get("age"))
        gender = clean_text(xml_info.get("gender"))
        brand = clean_text(xml_info.get("brand"))
        origin = clean_text(xml_info.get("origin"))
        weight = clean_text(xml_info.get("weight"))

        if brand:
            specs.append(f"<li><strong>Brend:</strong> {brand}</li>")
        if age:
            specs.append(f"<li><strong>Uzrast:</strong> {age}</li>")
        if gender:
            specs.append(f"<li><strong>Pol:</strong> {gender}</li>")
        if origin:
            specs.append(f"<li><strong>Zemlja porekla:</strong> {origin}</li>")
        if weight:
            specs.append(f"<li><strong>Težina:</strong> {weight}</li>")

    if specs:
        specs_html = "<br><br><strong>Karakteristike:</strong><ul>" + "".join(specs) + "</ul>"
        parts.append(specs_html)

    return "".join(parts)


def build_merchantpro_payload(api_product, xml_info, stock=0, price_margin=1.20, supplier_id=None, include_images=True):
    """
    Kreira konačan JSON payload za MerchantPro POST /products ili PATCH /products/{id}.
    """
    code = clean_text(api_product.get("productCode"))
    title = clean_product_name(xml_info.get("title") if xml_info else api_product.get("productName"))
    barcode = clean_text(api_product.get("barcode") or (xml_info.get("ean") if xml_info else ""))

    # Cena: Nabavna veleprodajna cena * marža (bez PDV-a za MerchantPro price_net)
    vp_price = float(api_product.get("vpData", {}).get("priceListValue", 0))
    target_price_net = round(vp_price * price_margin, 2)

    cat_id = get_category_id(xml_info)
    desc = build_description(xml_info)
    brand = clean_text(xml_info.get("brand") if xml_info else api_product.get("mpData", {}).get("brandName"))

    payload = {
        "type": "basic",
        "name": title,
        "sku": code,
        "ext_ref": code,
        "price_net": target_price_net,
        "stock": max(0, int(stock)),
        "inventory_enabled": "on",
        "category_id": cat_id,
        "description": desc,
    }

    if barcode and barcode != "0":
        payload["ean"] = barcode

    weight_val = parse_weight(xml_info.get("weight")) if xml_info else None
    if weight_val:
        payload["weight"] = weight_val

    if supplier_id:
        payload["suppliers"] = [
            {
                "supplier_id": supplier_id,
                "part_number": code,
                "is_available": 1 if stock > 0 else 0,
            }
        ]

    # Slike
    if include_images and xml_info and xml_info.get("image"):
        img_url = clean_text(xml_info.get("image"))
        if img_url.startswith("http"):
            payload["images"] = [{"url": img_url}]

    return payload
