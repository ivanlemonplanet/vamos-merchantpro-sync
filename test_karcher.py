import sys, json, re

sys.stdout.reconfigure(encoding="utf-8")

def clean_karcher(sku, name, api_name):
    # Ukloni početni KARCHER / Kärcher
    raw = re.sub(r"^KARCHER\s*", "", name, flags=re.I).strip()
    
    # Kese za usisivače
    if "FILTER" in raw.upper() and ("KESA" in raw.upper() or "VREĆ" in raw.upper() or "BAG" in raw.upper()):
        material = "od flisa" if any(w in (raw + " " + api_name).upper() for w in ["FLIS", "FLEECE"]) else "papirne"
        qty_m = re.search(r"(\d+)\s*(?:x|kom|stk|st\.)", raw + " " + api_name, flags=re.I)
        qty = f" ({qty_m.group(1)} komada)" if qty_m else ""
        models_m = re.search(r"(?:za|NT|T\s*\d|VC)\s*([A-Za-z0-9\s\/\,\.]+)", raw, flags=re.I)
        model_part = raw.split(",")[-1].strip() if "," in raw else ""
        if not model_part:
            model_part = "usisivač"
        return f"Filter kese {material} za Kärcher {model_part}{qty}".replace("  ", " ")

    # Filteri
    if "HEPA" in raw.upper():
        clean_model = "VC 2 / VC 3" if "VC" in raw.upper() else ("DS 6" if "DS" in (raw + api_name).upper() else "")
        desc = f" za Kärcher {clean_model}".strip() if clean_model else " Kärcher"
        return f"HEPA 13 filter za usisivač{desc}".replace("  ", " ")
    if "EPA" in raw.upper():
        return "EPA filter za usisivač Kärcher"
    if "FALTASTI" in raw.upper() or "RAVAN" in raw.upper():
        return "Ravan faltasti filter za usisivač Kärcher"
    if "VODENI FILTER" in raw.upper():
        return "Vodeni filter za usisivač Kärcher"
    if "EXHAUST" in raw.upper() or "ODVOD" in (raw + api_name).upper():
        return "Izduvni filter za usisivač Kärcher AD"

    # Perači pod visokim pritiskom
    if re.search(r"\bK\s*[2-7]\b", raw, re.I) or "PERAČ" in (raw + " " + api_name).upper() or raw.startswith("HD"):
        clean_model = re.sub(r"\b(Kompresorski čistač|Perač|\*EU)\b", "", raw, flags=re.I).strip()
        clean_model = re.sub(r"\bK([2-7])\b", r"K \1", clean_model)
        return f"Perač pod visokim pritiskom Kärcher {clean_model}".replace("  ", " ")

    # Mokro-suvi usisivači (WD i NT serija)
    if raw.startswith("WD") or raw.startswith("NT"):
        clean_model = re.sub(r"\b(USISIVAČ|\(YSY\)|\*EU)\b", "", raw, flags=re.I).strip()
        return f"Mokro-suvi usisivač Kärcher {clean_model}".replace("  ", " ")

    # Kućni usisivači (VC serija)
    if raw.startswith("VC"):
        clean_model = re.sub(r"\b(USISIVAČ|PRAŠINE|\*EU)\b", "", raw, flags=re.I).strip()
        if "CORDLESS" in clean_model.upper():
            clean_model = re.sub(r"\bOF\b", "", clean_model, flags=re.I).strip()
            return f"Baterijski usisivač Kärcher {clean_model}".replace("  ", " ")
        return f"Usisivač sa posudom Kärcher {clean_model}" if "VC 3" in clean_model else f"Usisivač Kärcher {clean_model}"

    # Profesionalni usisivači (T serija: T 10/1, T 7/1)
    if re.search(r"\bT\s*\d+\/\d+\b", raw):
        m = re.search(r"\b(T\s*\d+\/\d+)\b", raw)
        return f"Usisivač Kärcher {m.group(1)}"

    # Parni čistači
    if "SC " in raw or "PARNI" in raw.upper():
        clean_model = re.sub(r"\b(PARNI ČISTAČ|\*EU)\b", "", raw, flags=re.I).strip()
        return f"Parni čistač Kärcher {clean_model}".replace("  ", " ")

    # Usisivač sa vodenim filterom DS 6
    if "DS 6" in raw:
        return "Usisivač sa vodenim filterom Kärcher DS 6"

    # Usisivač za pranje tepiha / Ekstrakcioni (SE 5.100, Puzzi)
    if "SE " in raw or "SE." in raw:
        return "Ekstrakcioni usisivač za pranje tepiha Kärcher SE 5.100"
    if "Puzzi" in raw:
        return "Uređaj za dubinsko pranje Kärcher Puzzi 8/1 C"

    # Baterijski usisivač za prozore WV
    if "WV" in raw:
        clean_model = re.sub(r"\b(USISIVAČ ZA PROZORE|USISIVAČ)\b", "", raw, flags=re.I).strip()
        return f"Baterijski usisivač za prozore Kärcher {clean_model}".replace("  ", " ")

    # Površinski čistači T-Racer
    if "T 7 PLUS" in raw.upper() or "T-RACER" in (raw + api_name).upper():
        return "Površinski čistač T-Racer Kärcher T 7 Plus"

    # Uređaj za metenje S serija
    if raw.startswith("S 6") or "METENJE" in raw.upper():
        return "Uređaj za ručno metenje Kärcher S 6 Twin"

    # Potapajuće pumpe SP
    if raw.startswith("SP") or "PUMPA" in raw.upper():
        clean_model = re.sub(r"\b(Potapajuća pumpa|Pumpa)\b", "", raw, flags=re.I).strip()
        return f"Potapajuća pumpa za otpadnu vodu Kärcher {clean_model}".replace("  ", " ")

    # Pištolji i četke
    if "GUN" in raw.upper() or "PIŠTOLJ" in raw.upper():
        clean_model = re.sub(r"\b(Full Control Gun|Trigger gun|Quick Connect)\b", "", raw, flags=re.I).strip()
        return f"Pištolj visokog pritiska Kärcher {clean_model}".replace("  ", " ")

    if "ČETKA" in raw.upper() or "BRUSH" in raw.upper():
        clean_model = re.sub(r"\b(Washing brush rigid|power brush|SZ|Car Bike)\b", "", raw, flags=re.I).strip()
        return f"Četka za pranje Kärcher {clean_model}".replace("  ", " ")

    # Sredstva za čišćenje i šamponi
    if "RM " in raw or "ŠAMPON" in raw.upper() or "SREDSTVO" in raw.upper():
        clean_model = raw.replace("RM 610 1l car shampoo 3in1", "auto šampon 3 u 1 RM 610 1L")
        clean_model = clean_model.replace("RM 503 4x20ml window cleaning agent conc", "koncentrat za pranje stakla RM 503 4x20ml")
        return f"Kärcher {clean_model}".replace("  ", " ")

    return f"Kärcher {raw}"

with open('current_supplier_products.json', encoding='utf-8') as f:
    prods = json.load(f)

kh_prods = [p for p in prods if p.get('sku', '').startswith('KH')]
for p in kh_prods:
    opt = clean_karcher(p.get('sku'), p.get('name'), '')
    print(f"{p.get('sku')} | {p.get('name')}  ===>  {opt}")
