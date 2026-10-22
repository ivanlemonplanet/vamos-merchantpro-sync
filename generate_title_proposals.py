"""
Skripta za generisanje i proveru predloga optimizacije naziva artikala.
Pravila:
- Isključivo EEAT, prirodan ljudski govor na srpskom jeziku.
- Bez AI marketing floskula ("savršen...", "odličan izbor...").
- Bez praznih rečenica, bez em-ova / emotikona.
- Jasan format: [Tip proizvoda] [Brend] [Model / Specifikacija] [Razmera / Količina].
"""
import os
import sys
import json
import re
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment

sys.stdout.reconfigure(encoding="utf-8")

def clean_spaces(text):
    if not text:
        return ""
    # Ukloni višestruke razmake, vodeće i prateće crtice/zareze
    text = re.sub(r"\s+", " ", str(text)).strip()
    return text.strip(" -,\t\r\n")

def capitalize_serbian(text):
    if not text:
        return ""
    text = clean_spaces(text)
    return text[0].upper() + text[1:]

def fix_all_caps(text):
    words = text.split()
    if not words:
        return ""
    upper_count = sum(1 for w in words if w.isupper() and len(w) > 1)
    if upper_count >= len(words) / 2:
        acronyms = {"WD", "VC", "NT", "SC", "WV", "SP", "HD", "EU", "RC", "R/C", "BMW", "AMG", "SUV", "GTB", "GTR", "LED", "USB", "HEPA", "EPA", "RM", "WB", "AD", "3D", "2D"}
        new_words = []
        for i, w in enumerate(words):
            clean_w = w.strip(".,()/-")
            if clean_w.upper() in acronyms:
                new_words.append(w.upper())
            elif i == 0:
                new_words.append(w.capitalize())
            else:
                new_words.append(w.lower())
        return " ".join(new_words)
    return text

def optimize_karcher(sku, name, api_name):
    raw = re.sub(r"^KARCHER\s*", "", name, flags=re.I).strip()
    comb = f"{raw} {api_name}".upper()
    
    # 1. Kese za usisivače
    if "FILTER" in raw.upper() and ("KESA" in raw.upper() or "VREĆ" in raw.upper() or "BAG" in raw.upper()):
        material = "od flisa" if any(w in comb for w in ["FLIS", "FLEECE"]) else "papirne"
        qty_m = re.search(r"(\d+)\s*(?:x|kom|stk|st\.)", comb, flags=re.I)
        qty = f" ({qty_m.group(1)} komada)" if qty_m else ""
        
        if "T 7" in raw or "T 10" in raw or "T 9" in raw:
            return f"Filter kese {material} za usisivač Kärcher T 7/1, T 9/1, T 10/1{qty}"
        if "NT 22" in raw:
            return f"Filter kese {material} za usisivač Kärcher NT 22/1{qty}"
        if "NT 27" in raw:
            return f"Filter kese {material} za usisivač Kärcher NT 27/1{qty}"
        if "VC" in raw:
            return f"Filter kese {material} za usisivač Kärcher VC 2{qty}"
        return f"Filter kese {material} za usisivač Kärcher{qty}"

    # 2. Filteri
    if "HEPA" in raw.upper():
        if "VC" in comb:
            return "HEPA 13 filter za usisivač Kärcher VC 2 / VC 3"
        return "HEPA 13 filter za usisivač Kärcher"
    if "EPA" in raw.upper():
        return "EPA filter za usisivač Kärcher"
    if "FALTASTI" in raw.upper() or "RAVAN" in raw.upper():
        return "Ravan faltasti filter za usisivač Kärcher AD / WD"
    if "VODENI FILTER" in raw.upper():
        return "Vodeni filter za usisivač Kärcher DS"
    if "EXHAUST" in raw.upper() or "ODVOD" in comb:
        return "Izduvni filter za usisivač Kärcher AD"

    # 3. Perači pod visokim pritiskom (K 2 do K 7, HD)
    if re.search(r"\bK\s*[2-7]\b", raw, re.I) or "PERAČ" in comb or raw.startswith("HD"):
        clean_model = re.sub(r"\b(Kompresorski čistač|Perač|\*EU)\b", "", raw, flags=re.I).strip()
        clean_model = re.sub(r"\bK([2-7])\b", r"K \1", clean_model)
        clean_model = clean_spaces(clean_model)
        return f"Perač pod visokim pritiskom Kärcher {clean_model}".strip()

    # 4. Mokro-suvi usisivači (WD i NT serija)
    if raw.startswith("WD") or raw.startswith("NT"):
        clean_model = re.sub(r"\b(USISIVAČ|\(YSY\)|\*EU)\b", "", raw, flags=re.I).strip()
        clean_model = clean_spaces(clean_model)
        return f"Mokro-suvi usisivač Kärcher {clean_model}".strip()

    # 5. Kućni usisivači (VC serija)
    if raw.startswith("VC") or "USISIVAČ PRAŠINE VC" in raw.upper() or "VC " in raw.upper():
        if "VC 3" in raw:
            return "Usisivač sa posudom za prašinu Kärcher VC 3"
        if "VC 2" in raw:
            return "Usisivač sa kesom Kärcher VC 2"
        if "VC 6" in raw:
            clean_model = re.sub(r"\b(OF|USISIVAČ)\b", "", raw, flags=re.I).strip()
            clean_model = clean_spaces(clean_model)
            return f"Baterijski usisivač Kärcher {clean_model}".strip()
        return f"Usisivač Kärcher {raw}"

    # 6. Profesionalni usisivači (T serija: T 10/1, T 7/1)
    if re.search(r"\bT\s*\d+\/\d+\b", raw):
        m = re.search(r"\b(T\s*\d+\/\d+)\b", raw)
        return f"Usisivač Kärcher {m.group(1)}"

    # 7. Parni čistači
    if "SC " in raw or "PARNI" in raw.upper():
        clean_model = re.sub(r"\b(PARNI ČISTAČ|\*EU)\b", "", raw, flags=re.I).strip()
        return f"Parni čistač Kärcher {clean_spaces(clean_model)}".strip()

    # 8. Usisivač sa vodenim filterom DS 6
    if "DS 6" in raw:
        return "Usisivač sa vodenim filterom Kärcher DS 6"

    # 9. Usisivač za pranje tepiha / Ekstrakcioni (SE 5.100, Puzzi)
    if "SE " in raw or "SE." in raw:
        return "Ekstrakcioni usisivač za pranje tepiha Kärcher SE 5.100"
    if "Puzzi" in raw:
        return "Uređaj za dubinsko pranje Kärcher Puzzi 8/1 C"

    # 10. Baterijski usisivač za prozore WV
    if "WV" in raw:
        clean_model = re.sub(r"\b(USISIVAČ ZA PROZORE|USISIVAČ)\b", "", raw, flags=re.I).strip()
        return f"Baterijski usisivač za prozore Kärcher {clean_spaces(clean_model)}".strip()

    # 11. Površinski čistači T-Racer
    if "T 7 PLUS" in raw.upper() or "T-RACER" in comb:
        return "Površinski čistač T-Racer Kärcher T 7 Plus"

    # 12. Uređaj za metenje S serija
    if raw.startswith("S 6") or "METENJE" in raw.upper():
        return "Uređaj za ručno metenje Kärcher S 6 Twin"

    # 13. Potapajuće pumpe SP
    if raw.startswith("SP") or "PUMPA" in raw.upper():
        clean_model = re.sub(r"\b(Potapajuća pumpa|Pumpa)\b", "", raw, flags=re.I).strip()
        return f"Potapajuća pumpa za otpadnu vodu Kärcher {clean_spaces(clean_model)}".strip()

    # 14. Pištolji i pribor
    if "GUN" in raw.upper() or "PIŠTOLJ" in raw.upper():
        clean_model = re.sub(r"\b(Full Control Gun|Trigger gun|Quick Connect)\b", "", raw, flags=re.I).strip()
        return f"Pištolj visokog pritiska Kärcher {clean_spaces(clean_model)}".strip()

    if "ČETKA" in raw.upper() or "BRUSH" in raw.upper() or "WB " in raw.upper():
        if "WB 60" in raw:
            return "Meka četka za pranje Kärcher WB 60"
        if "WB 150" in raw:
            return "Snažna četka za pranje Kärcher WB 150"
        if "WB 130" in raw:
            return "Rotaciona četka za pranje Kärcher WB 130 Car & Bike" if "bike" in raw.lower() else "Rotaciona četka za pranje Kärcher WB 130"
        if "WB 120" in raw:
            return "Rotaciona četka za pranje Kärcher WB 120 Car & Bike"
        return f"Četka za pranje Kärcher {clean_spaces(raw.replace('Četka za pranje', '').replace('Washing brush rigid', 'rigid'))}"

    # 15. Sredstva za čišćenje i šamponi
    if "RM " in raw or "ŠAMPON" in raw.upper() or "SREDSTVO" in raw.upper():
        clean_model = raw.replace("RM 610 1l car shampoo 3in1", "Auto šampon 3 u 1 RM 610 1L")
        clean_model = clean_model.replace("RM 503 4x20ml window cleaning agent conc", "Koncentrat za pranje stakla RM 503 4x20ml")
        return f"Kärcher {clean_spaces(clean_model)}".strip()

    return f"Kärcher {clean_spaces(raw)}"

def optimize_title(sku, current_name, api_name, xml_info, category_name):
    sku_upper = sku.upper()
    c_name = clean_spaces(current_name)
    a_name = clean_spaces(api_name)
    xml_title = clean_spaces(xml_info.get("title", "") if xml_info else "")
    cat = clean_spaces(category_name)
    
    # 1. Kärcher program
    if sku_upper.startswith("KH") or "KARCHER" in c_name.upper():
        opt = optimize_karcher(sku, c_name, a_name)
        return clean_spaces(opt)

    # 2. Rastar automobili i vozila (RS...)
    if sku_upper.startswith("RS") or "RASTAR" in c_name.upper():
        scale_m = re.search(r"\b1[:\/](\d+)\b", c_name + " " + a_name)
        scale = f" 1:{scale_m.group(1)}" if scale_m else ""
        
        # Očisti bazu pažljivo uz granice reči (\b) da se ne ošteti Mercedes!
        base = re.sub(r"Automobil\s+Rastar[\-\s]*", "", c_name, flags=re.I)
        base = re.sub(r"\bR\/C\b|\bRC\b", "", base, flags=re.I)
        base = re.sub(r"\b1[:\/]\d+\b", "", base)
        base = re.sub(r"Metalni\s*\(DIE\s*CAST\)", "", base, flags=re.I)
        base = re.sub(r"\(DIE\s*CAST\)|DIE\s*CAST", "", base, flags=re.I)
        base = re.sub(r"\bMetalni\b", "", base, flags=re.I)
        base = re.sub(r"\bRastar\b", "", base, flags=re.I)
        base = clean_spaces(base).strip(" -")
        
        is_rc = bool(re.search(r"\b(R\/C|RC|DALJINSK)\b", (c_name + " " + a_name), flags=re.I))
        is_metal = bool(re.search(r"\b(DIE CAST|METALNI)\b", (c_name + " " + a_name), flags=re.I))
        
        if is_rc:
            if "KAMION" in c_name.upper() or "FIRE ENGINE" in c_name.upper():
                res = f"Kamion na daljinsko upravljanje Rastar {base}{scale}"
            else:
                res = f"Auto na daljinsko upravljanje Rastar {base}{scale}"
        elif is_metal:
            res = f"Metalni model automobila Rastar {base}{scale}"
        elif "KAMION" in c_name.upper() or "FIRE ENGINE" in c_name.upper():
            res = f"Igračka kamion Rastar {base}{scale}"
        else:
            res = f"Igračka automobil Rastar {base}{scale}"
        return clean_spaces(res)

    # 3. Podne pazle (PZ...)
    if sku_upper.startswith("PZ") or "PODNE PAZLE" in c_name.upper():
        clean = re.sub(r"Podne\s+pa[z|z]le\s*", "", c_name, flags=re.I).strip(" -")
        clean = capitalize_serbian(clean)
        return f"Podne puzzle {clean}".strip()

    # 4. Biggies plišane igračke na naduvavanje (BI...)
    if sku_upper.startswith("BI") or "BIGGIES" in c_name.upper():
        dim_m = re.search(r"(\d+cm)", c_name, flags=re.I)
        dim = f" {dim_m.group(1)}" if dim_m else ""
        clean = re.sub(r"Little\s+Biggies|Biggies|\d+cm|[\-]", "", c_name, flags=re.I).strip()
        clean = capitalize_serbian(clean)
        prefix = "Little Biggies" if "LITTLE" in c_name.upper() else "Biggies"
        return f"Plišana igračka na naduvavanje {prefix} {clean}{dim}".strip()

    # 5. BumBumz plišane igračke (BB...)
    if sku_upper.startswith("BB") or "BUMBUMZ" in c_name.upper():
        dim_m = re.search(r"(\d+cm)", c_name, flags=re.I)
        dim = f" {dim_m.group(1)}" if dim_m else ""
        clean = re.sub(r"BumBumz|\d+cm|[\-]", "", c_name, flags=re.I).strip()
        clean = capitalize_serbian(clean)
        return f"Plišana igračka BumBumz {clean}{dim}".strip()

    # 6. Anime i akcione figure (DB..., SP...)
    if sku_upper.startswith("DB") or "DEMON SLAYER" in c_name.upper() or "DRAGON BALL" in c_name.upper():
        dim_m = re.search(r"(\d+cm|\d+\s*cm)", c_name, flags=re.I)
        dim = f" {dim_m.group(1).replace(' ', '')}" if dim_m else ""
        clean = re.sub(r"figura|\d+cm|\d+\s*cm|[\-]", "", c_name, flags=re.I).strip()
        clean = clean_spaces(clean)
        return f"Akciona figura {clean}{dim}".strip()

    if sku_upper.startswith("SP") or "SPIN FIGHTERS" in c_name.upper():
        clean = clean_spaces(c_name.replace("SPIN FIGHTERS", "Spin Fighters").replace("-", ""))
        return f"Igračka zvrk {clean}".strip()

    # 7. Puške, pištolji i kapisle (GN...)
    if sku_upper.startswith("GN") or "KAPISLE" in c_name.upper() or "PIŠTOLJ" in c_name.upper() or "PUŠKA" in c_name.upper():
        if "KAPISLE" in c_name.upper():
            num_m = re.search(r"\b(\d+)\b", c_name)
            shots = f" ({num_m.group(1)} metaka)" if num_m else ""
            return f"Kapisle za dečiji pištolj{shots}".strip()
        
        shots_m = re.search(r"\b(8|12)(?:\s*-\s*1|\s*metaka|\s*pucanja)?\b", c_name)
        shots = f" na kapisle ({shots_m.group(1)} metaka)" if shots_m else ""
        
        clean = re.sub(r"Igracka za decu|Igračka za decu", "", c_name, flags=re.I)
        clean = re.sub(r"\b(8|12)(?:\s*-\s*1)?\b", "", clean)
        clean = clean_spaces(clean)
        return f"Dečija igračka {clean}{shots}".strip()

    # 8. Lutke (FU..., KP..., MZ..., DU...)
    if sku_upper.startswith("FU") or sku_upper.startswith("KP") or sku_upper.startswith("MZ") or sku_upper.startswith("DU") or "LUTK" in c_name.upper():
        dim_m = re.search(r"(\d+cm)", c_name, flags=re.I)
        dim = f" {dim_m.group(1)}" if dim_m else ""
        clean = re.sub(r"\d+cm|[\-]", "", c_name, flags=re.I).strip()
        clean = clean_spaces(clean)
        if "glava za friziranje" in clean.lower():
            return f"Glava za friziranje i šminkanje sa dodacima Kawaii Girls"
        if not re.search(r"\blutk", clean, re.I):
            clean = f"Lutka {clean}"
        return f"{clean}{dim}".strip()

    # 9. Kreativni setovi, crtanje, bojenje (AS...)
    if sku_upper.startswith("AS") or "SET ZA CRTANJE" in c_name.upper() or "BOJANKA" in c_name.upper() or "GIGA BLOCK" in c_name.upper():
        clean = c_name.replace("-", " ")
        clean = clean_spaces(clean)
        clean = fix_all_caps(clean)
        if "Cars" in clean and "Disney" not in clean:
            clean = re.sub(r"\bCars\b", "Disney Cars", clean)
        if "Frozen" in clean and "Disney" not in clean:
            clean = re.sub(r"\bFrozen\b", "Disney Frozen", clean)
        clean = re.sub(r"\bSpiderman\b", "Spider-Man", clean, flags=re.I)
        clean = re.sub(r"\bPepa prase\b", "Pepa Prase", clean, flags=re.I)
        clean = re.sub(r"\bPJ masks\b|\bpj masks\b", "PJ Masks", clean, flags=re.I)
        clean = re.sub(r"\bGiga block\b", "Giga blok", clean, flags=re.I)
        clean = re.sub(r"[“”\"]", "", clean)
        return capitalize_serbian(clean)

    # 10. Puzzle i slagalice
    if "PUZZLE" in c_name.upper() or "PAZLE" in c_name.upper() or "SLAGALIC" in c_name.upper():
        clean = c_name.replace(" - ", " ").replace("-", " ")
        clean = re.sub(r"\bpazle\b", "puzzle", clean, flags=re.I)
        clean = clean_spaces(clean)
        return capitalize_serbian(clean)

    # 11. Baterijski i potezni mehanizmi (B/O, F/O)
    clean = c_name.replace(" - ", " - ").strip()
    clean = re.sub(r"\bB\/O\b|\bB\s*\/\s*O\b", "na baterije", clean, flags=re.I)
    clean = re.sub(r"\bF\/O\b|\bF\s*\/\s*O\b", "na potez", clean, flags=re.I)
    clean = clean_spaces(clean)
    
    # Ukloni veleprodajne sufikse (BOX/12, DISP/30, 1/1, 1/6)
    clean = re.sub(r"\b(BOX|DISP|PAK|DISPLAY)\s*[\/\:]\s*\d+\b", "", clean, flags=re.I).strip()
    clean = re.sub(r"\b1/\d+\b", "", clean).strip()
    
    clean = fix_all_caps(clean)
    
    if sku_upper.startswith("B101") or clean.upper() == "TROTINET ZELENI":
        return "Dečiji trotinet zeleni"
    
    if clean.upper().startswith("PISTOLJ SET"):
        clean = clean.replace("PISTOLJ SET", "Dečiji policijski set").replace("dvogled, lisice", "dvogled i lisice")
    
    return capitalize_serbian(clean)

def main():
    print("Učitavam proizvode...")
    with open('current_supplier_products.json', encoding='utf-8') as f:
        prods = json.load(f)

    from vamos_client import VamosClient
    vc = VamosClient()
    xml_dict = vc.get_xml_enrichment()
    api_dict = {p.get('productCode'): p.get('productName', '') for p in vc.get_products()}

    print(f"Obrađujem {len(prods)} artikala...")
    results = []
    changed_count = 0

    for p in prods:
        sku = p.get('sku', '')
        cur_name = p.get('name', '')
        api_name = api_dict.get(sku, '')
        xml_info = xml_dict.get(sku.upper())
        cat_name = p.get('category_name', '')
        p_id = p.get('id')

        opt_name = optimize_title(sku, cur_name, api_name, xml_info, cat_name)
        is_changed = (opt_name != cur_name)
        if is_changed:
            changed_count += 1

        results.append({
            "id": p_id,
            "sku": sku,
            "category": cat_name,
            "current_name": cur_name,
            "optimized_name": opt_name,
            "changed": "DA" if is_changed else "NE"
        })

    print(f"Optimizovano: {changed_count} od {len(results)} artikala ({changed_count/len(results)*100:.1f}%)")

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Predlog Optimizacije Naziva"

    headers = ["MerchantPro ID", "SKU Šifra", "Kategorija na sajtu", "Trenutni naziv na sajtu", "Predloženi optimizovani naziv", "Izmenjen?"]
    ws.append(headers)

    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
    changed_fill = PatternFill(start_color="E2EFDA", end_color="E2EFDA", fill_type="solid")

    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    for r_idx, row in enumerate(results, 2):
        ws.append([
            row["id"],
            row["sku"],
            row["category"],
            row["current_name"],
            row["optimized_name"],
            row["changed"]
        ])
        if row["changed"] == "DA":
            ws.cell(row=r_idx, column=5).fill = changed_fill
            ws.cell(row=r_idx, column=6).fill = changed_fill

    widths = {"A": 16, "B": 14, "C": 28, "D": 45, "E": 52, "F": 12}
    for col, width in widths.items():
        ws.column_dimensions[col].width = width

    excel_path = "c:\\Users\\Korisnik\\Downloads\\vamos_predlog_optimizacije_naziva.xlsx"
    wb.save(excel_path)
    print(f"Excel fajl ažuriran na: {excel_path}")

    with open('proposed_title_updates.json', 'w', encoding='utf-8') as f:
        json.dump([r for r in results if r["changed"] == "DA"], f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()
