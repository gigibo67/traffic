"""
Traffic Tool v5
App standalone offline per assegnare voli da PDF Aerodrome Traffic a Exercise.xml
con drag-and-drop, calcolo tempi, model-suggester.
"""

import tkinter as tk
from tkinter import filedialog, messagebox, ttk, simpledialog
import subprocess, shutil, os, re, json, xml.etree.ElementTree as ET
import random, copy

# ─────────────────────────────────────────
#  Costanti
# ─────────────────────────────────────────
WORKDIR       = "work"
TXT_NAME      = "input.txt"
MODELS_XML    = "Models.xml"
EXERCISES_DIR = "exercises"

FR_VAL_MAP = {
    "IG": "IF", "IN": "IF", "IS": "IF",
    "VG": "VF", "VN": "VF", "VS": "VF",
    "IX": "IF", "VX": "VF",
    "IO": "IF", "VO": "VF",
    "ZG": "IF", "YG": "IF",
    "ZN": "IF", "YN": "IF",
    "ZS": "IF", "ZO": "IF",
    "YO": "IF", "ZX": "IF", "YX": "IF",
    "IM": "IF", "VM": "VF",
}

ICAO_AIRLINE = {
    "RYR": ("ryr", "Ryanair"),
    "WZZ": ("wzz", "Wizz Air"),
    "ITY": ("aza", "ITA Airways"),
    "AZA": ("aza", "ITA/Alitalia"),
    "VOE": ("voe", "Volotea"),
    "KLM": ("klm", "KLM"),
    "DLH": ("dlh", "Lufthansa"),
    "AFR": ("afr", "Air France"),
    "BAW": ("baw", "British Airways"),
    "EZY": ("ezy", "EasyJet"),
    "THY": ("thy", "Turkish Airlines"),
    "TAP": ("tap", "TAP"),
    "DLA": ("dlh", "Lufthansa"),
    "AEZ": ("aza", "Air Dolomiti"),
    "EUL": ("",    "Generic"),
    "SIO": ("",    "Generic"),
    "NJE": ("",    "Generic"),
    "IJM": ("",    "Generic"),
    "VJT": ("",    "Generic"),
    "JDI": ("",    "Generic"),
    "WMT": ("wmt", "Generic"),
    "MCK": ("",    "Generic"),
    "AMQ": ("",    "Generic"),
    "PTN": ("",    "Generic"),
}

ICAO_TO_SIM = {
    "A21N": "A320", "A20N": "A320",
    "A319": "A319", "A320": "A320", "A321": "A321",
    "A332": "A330", "A333": "A330", "A343": "A340",
    "A388": "A380",
    "B738": "B737", "B737": "B737", "B739": "B737",
    "B734": "B737", "B736": "B737",
    "B744": "B747", "B748": "B747",
    "B763": "B767", "B764": "B767",
    "B772": "B777", "B773": "B777", "B77W": "B777",
    "B788": "B787", "B789": "B787",
    "BCS1": "E170", "BCS3": "E170",
    "AT72": "ATR72", "AT76": "ATR72", "AT43": "ATR72",
    "E170": "E170", "E190": "E170", "E195": "E170",
    "CRJ2": "CRJ2", "CRJ7": "CRJ2", "CRJ9": "CRJ9",
    "C56X": "C550", "C510": "C510", "C550": "C550",
    "CL60": "CL60", "C750": "C750",
    "GL5T": "G5",   "GLF5": "G5",  "GLEX": "G5", "GLF6": "G5",
    "C25A": "C510", "C25B": "C510",
    "E55P": "E135", "E550": "E135",
    "F2TH": "F2TH", "FA10": "FA10", "FA20": "FA20", "FA7X": "FA7X",
    "LJ60": "LJ60", "LJ35": "LJ35", "LJ31": "LJ31",
    "P180": "P180", "PC12": "PC12", "PC24": "PC12",
    "C68A": "C550", "M20T": "PA28", "C55B": "C550",
    "A169": "AW109",
}

FR_CODES = {
    "IG","IN","IS","VG","VN","VS","IX","VX",
    "IO","VO","ZG","YG","ZN","YN","ZS","ZO",
    "YO","ZX","YX","IM","VM",
}

# ─────────────────────────────────────────
#  Models.xml
# ─────────────────────────────────────────
_models_cache = None

def load_models(path=None):
    global _models_cache
    if _models_cache is not None:
        return _models_cache
    if path is None:
        path = MODELS_XML
    if not os.path.exists(path):
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), MODELS_XML)
    if not os.path.exists(path):
        _models_cache = {}
        return _models_cache
    tree = ET.parse(path)
    root = tree.getroot()
    models = {}
    for ac in root.findall("AircraftModel"):
        ac_type = ac.get("type")
        m3d = ac.find("Model3D")
        companies = []
        if m3d is not None:
            for c in m3d.findall("Company"):
                val = c.get("val"); name = c.get("name") or val
                if val:
                    companies.append({"name": name, "val": val})
        models[ac_type] = companies
    _models_cache = models
    return models

def sim_type_for_icao(icao_type: str):
    t = icao_type.upper()
    models = load_models()
    if t in models: return t
    if t in ICAO_TO_SIM and ICAO_TO_SIM[t] in models: return ICAO_TO_SIM[t]
    for key in models:
        if key.startswith(t[:3]): return key
    return None

def companies_for_type(sim_type: str):
    return load_models().get(sim_type, [])

def guess_company_val(icao_callsign: str, sim_type: str):
    if not sim_type: return None
    prefix = icao_callsign[:3].upper()
    hint_prefix, _ = ICAO_AIRLINE.get(prefix, (None, None))
    companies = companies_for_type(sim_type)
    if not companies: return None
    if hint_prefix:
        for c in companies:
            if c["val"].startswith(hint_prefix[:3]):
                return c["val"]
        for c in companies:
            if c["val"].startswith(prefix.lower()):
                return c["val"]
    # cerca Generic
    for c in companies:
        if "generic" in c["name"].lower() and "white" in c["name"].lower():
            return c["val"]
    for c in companies:
        if "generic" in c["name"].lower():
            return c["val"]
    return companies[0]["val"]

# ─────────────────────────────────────────
#  Calcolo tempi
# ─────────────────────────────────────────
def hhmm_to_min(s: str) -> int:
    """Converte stringa HHMM o HHMMSS in minuti da mezzanotte. Gestisce negativi."""
    s = s.strip()
    neg = s.startswith("-")
    if neg: s = s[1:]
    s = re.sub(r"[^0-9]", "", s)
    if len(s) >= 6:
        h, m = int(s[:2]), int(s[2:4])
    elif len(s) == 4:
        h, m = int(s[:2]), int(s[2:4])
    elif len(s) <= 2:
        h, m = 0, int(s)
    else:
        h, m = 0, int(s[:2])
    val = h * 60 + m
    return -val if neg else val

def min_to_hhmm(mins: int) -> str:
    """Converte minuti in stringa HHMM (positiva, no negativi)."""
    mins = mins % (24 * 60)
    return f"{mins // 60:02d}{mins % 60:02d}"

def min_to_signed(mins: int) -> str:
    """Converte minuti offset in ±HHMM relativo."""
    sign = "-" if mins < 0 else ""
    mins = abs(mins)
    return f"{sign}{mins // 60:02d}{mins % 60:02d}"

def calc_times_dep(eobt_hhmm: str, flight_time_min: int, entry_wptid: str, entry_eto_offset: int):
    """
    Calcola i tempi per una partenza.
    eobt_hhmm: HHMM assoluto (es "0740")
    flight_time_min: minuti di volo totali
    entry_wptid: wptid del waypoint ENTRY
    entry_eto_offset: minuti dall'inizio esercizio al passaggio ENTRY
    
    Restituisce dict con chiavi per l'XML.
    """
    # offset rispetto all'ora zero esercizio
    # In Exercise.xml i tempi partenze sono offset in HHMM relativi all'ora esercizio
    # eobt è già relativo (es 0012 = 12 min dopo inizio)
    # Per i dati reali usiamo il dato ATD/EOBT dal PDF
    # Qui l'utente inserirà il wptid e l'ETO: calcoliamo l'EOBT a ritroso
    # entry_eto_offset = minuti dopo inizio esercizio in cui il volo passa per ENTRY
    # per una partenza: ENTRY è tipicamente waypoint EXIT, eto è relativo
    eobt_min = hhmm_to_min(eobt_hhmm) if eobt_hhmm else None
    return {
        "eobt_min": eobt_min,
        "eta_min": (eobt_min + flight_time_min) if eobt_min is not None else None,
    }

def calc_times_arr(eta_hhmm: str, entry_eto_hhmm: str, use_eta: bool):
    """
    Calcola i tempi per un arrivo.
    Se use_eta=True: usiamo eta_hhmm assoluta, entry è eta - (eta - eto)
    Se use_eta=False: usiamo entry_eto assoluta
    
    Restituisce (eto_offset_min, rep1_offset_min, eta_offset_min, atd_offset_min)
    dove tutti sono in minuti relativi all'ora zero esercizio.
    """
    # Per arrivi: il sistema usa offset relativi all'ora esercizio
    # ENTRY eto = minuti dopo start in cui il volo arriva al wptid
    # REP1 eto = ENTRY eto + 3
    # ETA = ENTRY eto + 10 (circa, dipende da SIA)
    # ATD = -(flight_time) es. -0100
    # CwpETD = -0105, EOBT = -0105 (placeholder)
    if use_eta:
        # l'eto ENTRY si calcola a ritroso: eto = ETA - 10 min circa (fissato)
        eta_min = hhmm_to_min(eta_hhmm)
        entry_min = eta_min - 10  # approssimazione standard
    else:
        entry_min = hhmm_to_min(entry_eto_hhmm)
    rep1_min = entry_min + 3
    eta_min_calc = entry_min + 10
    return entry_min, rep1_min, eta_min_calc

# ─────────────────────────────────────────
#  PDF parsing
# ─────────────────────────────────────────
def prepara_workdir(pdf):
    os.makedirs(WORKDIR, exist_ok=True)
    dst = os.path.join(WORKDIR, "input.pdf")
    if os.path.realpath(pdf) != os.path.realpath(dst):
        shutil.copy2(pdf, dst)

def converti_pdf():
    pdf_path = os.path.join(WORKDIR, "input.pdf")
    txt_path = os.path.join(WORKDIR, TXT_NAME)
    subprocess.run(["pdftotext", "-layout", pdf_path, txt_path], check=True)

def carica_txt():
    path = os.path.join(WORKDIR, TXT_NAME)
    if not os.path.exists(path):
        raise Exception("Conversione PDF fallita")
    with open(path, encoding="utf-8", errors="ignore") as f:
        return f.read()

def estrai_ad(txt):
    if "Aerodrome Traffic" not in txt:
        raise Exception("Non è un Aerodrome Traffic")
    m = re.search(r"\b([A-Z]{4})\s+\d{4}-\d{2}-\d{2}", txt)
    if not m:
        raise Exception("Aeroporto non trovato")
    return m.group(1)

def parse_flights(txt, ad):
    lines = txt.splitlines()
    start_re = re.compile(r"^\s*[A-Z0-9]{3,10}\s+(FPL|CHG|CNL|DEP|ARR|DLA)\b")
    # raccoglie tutte le pagine
    all_table = []
    current_block = []
    in_table = False
    for l in lines:
        s = l.strip()
        if start_re.match(l):
            in_table = True
        if in_table:
            if s.startswith("Page") or "ENAV S.p.A." in s:
                in_table = False
                all_table.extend(current_block)
                current_block = []
                continue
            if s:
                current_block.append(s)
    if current_block:
        all_table.extend(current_block)

    flights = []
    current = None
    for l in all_table:
        if start_re.match("  " + l) or start_re.match(l):
            if current:
                try:
                    f = parse_flight_record(current, ad)
                    if f: flights.append(f)
                except Exception:
                    pass
            current = [l]
        else:
            if current:
                current.append(l)
    if current:
        try:
            f = parse_flight_record(current, ad)
            if f: flights.append(f)
        except Exception:
            pass
    return flights

def parse_flight_record(lines, ad):
    main = re.sub(r"\s+", " ", lines[0]).strip()
    extra = " ".join(lines[1:]).strip()
    tokens = main.split()
    if len(tokens) < 6:
        raise Exception(f"Riga corta: {main}")

    def clean(tok):
        return re.sub(r"[^A-Z0-9]", "", tok.upper())

    acft_id = clean(tokens[0])
    msg_type = tokens[1].upper()  # DEP, ARR, FPL, CHG, DLA, CNL

    # Solo DEP e ARR sono voli reali attivi
    if msg_type not in ("DEP", "ARR", "FPL", "DLA"):
        return None

    # tokens: ID MsgType Time Dep Arr ...
    dep = clean(tokens[3]) if len(tokens) > 3 else ""
    arr = clean(tokens[4]) if len(tokens) > 4 else ""

    # Filtriamo: deve riguardare l'AD
    if dep != ad and arr != ad:
        return None
    # VFR atterraggi locali: arr == dep == ad → circuito, skippiamo se non voliamo altrove
    # li includiamo comunque ma saranno visibili nella lista

    # time (HHMM) - colonna 3 del PDF (indice 2)
    time_str = tokens[2] if re.fullmatch(r"\d{4}", tokens[2]) else "0000"

    # cerca FR code
    fr = None; fr_idx = None
    for i in range(5, len(tokens)):
        ct = clean(tokens[i])
        if ct in FR_CODES:
            fr = ct; fr_idx = i; break
        m = re.fullmatch(r"(\d{3,4})([A-Z]{2})", ct)
        if m and m.group(2) in FR_CODES:
            fr = m.group(2); fr_idx = i; break
    if fr is None:
        raise Exception(f"FR non trovato: {main}")

    # cerca TYPE (dopo FR)
    type_ = None
    for i in range(fr_idx + 1, len(tokens)):
        ct = clean(tokens[i])
        if ct.isdigit(): continue
        if re.fullmatch(r"[A-Z0-9]{2,8}", ct):
            type_ = ct; break
    if type_ is None:
        raise Exception(f"TYPE non trovato: {main}")

    # cerca TAS (numero dopo TYPE)
    tas = None; tas_idx = None
    for i in range(fr_idx + 1, len(tokens)):
        ct = tokens[i]
        if re.fullmatch(r"\d{3,4}", ct):
            tas = int(ct); tas_idx = i; break

    # cerca PLV (ultimo numero > 50 prima della route)
    lev = None; lev_idx = None
    for i in range(len(tokens) - 1, -1, -1):
        ct = tokens[i]
        if re.fullmatch(r"\d{2,4}", ct):
            v = int(ct)
            if v >= 10:
                lev = str(v); lev_idx = i; break
    if lev is None:
        raise Exception(f"PLV non trovato: {main}")

    route_main = " ".join(tokens[lev_idx + 1:]).strip()
    route = (route_main + " " + extra).strip()
    # pulizia route da eventuale ATD/ATA in fondo (numeri 4 cifre isolati)
    route = re.sub(r"\s+\d{4}(\s+SAM|\s+SRM)?$", "", route).strip()

    # estrai ATD/ATA dal PDF (ultime colonne)
    atd_raw = None; ata_raw = None
    for tok in tokens[::-1]:
        if re.fullmatch(r"\d{4}", tok):
            if ata_raw is None: ata_raw = tok
            elif atd_raw is None: atd_raw = tok
            else: break

    # ETO dal PDF se presente (campo Time per ARR)
    eto_raw = time_str  # per ARR è EOBT di partenza (non ci serve), per DEP è EOBT

    return {
        "acft_id": acft_id,
        "msg_type": msg_type,
        "dep": dep,
        "arr": arr,
        "fr": fr,
        "type": type_,
        "lev": lev,
        "tas": tas,
        "route": route,
        "time_str": time_str,   # per ARR: scheduled; per DEP: EOBT
        "ata_raw": ata_raw,     # ATA se DEP=ARR=LIMJ (non ci interessa)
        "atd_raw": atd_raw,
    }

# ─────────────────────────────────────────
#  Exercise XML helpers
# ─────────────────────────────────────────
def list_exercises():
    os.makedirs(EXERCISES_DIR, exist_ok=True)
    return sorted(f for f in os.listdir(EXERCISES_DIR) if f.lower().endswith(".xml"))

def load_exercise(path: str):
    tree = ET.parse(path)
    return tree

def _indent_xml(elem, level=0):
    pad = "\n" + "    " * level
    if len(elem):
        if not elem.text or not elem.text.strip():
            elem.text = pad + "    "
        if not elem.tail or not elem.tail.strip():
            elem.tail = pad
        last = None
        for child in elem:
            _indent_xml(child, level + 1)
            last = child
        if last is not None and (not last.tail or not last.tail.strip()):
            last.tail = pad
    else:
        if level and (not elem.tail or not elem.tail.strip()):
            elem.tail = pad

def save_exercise(path, tree):
    _indent_xml(tree.getroot())
    tree.write(path, encoding="unicode", xml_declaration=False)

def get_exercise_flights(tree: ET.ElementTree):
    """Restituisce lista di dict con i voli presenti nell'esercizio."""
    root = tree.getroot()
    # mappa marchioReg → tipo simulatore
    mark_to_type = {}
    aircrafts_el = root.find("Aircrafts")
    if aircrafts_el is not None:
        for ac in aircrafts_el.findall("Aircraft"):
            mr = ac.get("marchioReg")
            tp = ac.get("type", "")
            if mr:
                mark_to_type[mr] = tp
    result = []
    for f in root.find("Flights").findall("Flight"):
        callsign = f.get("callsign", "")
        adep = (f.find("ADEP").get("val") if f.find("ADEP") is not None else "")
        ades = (f.find("ADES").get("val") if f.find("ADES") is not None else "")
        mark = (f.find("Aircraft").get("markId") if f.find("Aircraft") is not None else "")
        fr_el = f.find("FR")
        fr = fr_el.get("ext", "") if fr_el is not None else ""
        plv_el = f.find("PLV")
        plv = plv_el.get("val", "") if plv_el is not None else ""
        spd_el = f.find("SPEED")
        tas = spd_el.get("val", "") if spd_el is not None else ""
        route_el = f.find("ROUTE")
        route = route_el.get("val", "") if route_el is not None else ""
        sim_type = mark_to_type.get(mark, "")
        result.append({
            "callsign": callsign, "dep": adep, "arr": ades,
            "mark": mark, "fr": fr, "plv": plv,
            "tas": tas, "route": route, "sim_type": sim_type,
            "_el": f
        })
    return result

def next_marchio_reg(tree: ET.ElementTree) -> str:
    root = tree.getroot()
    used = set()
    for ac in root.iter("Aircraft"):
        mr = ac.get("marchioReg") or ac.get("markId")
        if mr: used.add(mr)
    i = 0
    while f"act{i}" in used: i += 1
    return f"act{i}"

def next_ssrc(tree: ET.ElementTree) -> str:
    root = tree.getroot()
    used = set()
    for s in root.iter("SSRC"): used.add(s.get("val", ""))
    while True:
        v = f"{random.randint(1000, 9999)}"
        if v not in used: return v

def next_pkb(tree: ET.ElementTree) -> str:
    root = tree.getroot()
    used = set()
    for p in root.iter("PKB"): used.add(p.get("val", ""))
    i = 100
    while f"P{i}" in used: i += 1
    return f"P{i}"

def apply_flight_to_exercise(tree, ex_flight_el, pdf_flight, sim_type, company_val,
                              keep_callsign, entry_wptid, entry_eto_str,
                              use_eta, ad, replace_mode=True):
    """
    Aggiorna (replace_mode=True) o aggiunge (False) un volo nell'esercizio.
    entry_eto_str: valore ETO del Report ENTRY (relativo, es "0010")
    """
    root_el = tree.getroot()
    is_arr = pdf_flight["arr"] == ad
    is_dep = pdf_flight["dep"] == ad
    fr_ext = pdf_flight["fr"].upper()
    fr_val = FR_VAL_MAP.get(fr_ext, "IF")
    is_ifr = fr_val == "IF"

    try:
        plv_int = int(pdf_flight["lev"])
    except:
        plv_int = 100
    plv_str = f"{plv_int:03d}"

    tas_val = str(pdf_flight.get("tas") or 400)

    # Calcolo tempi
    if is_arr:
        # usa entry_eto se fornito, altrimenti calcola da ATA
        if entry_eto_str:
            entry_min = hhmm_to_min(entry_eto_str)
        else:
            ata = pdf_flight.get("ata_raw") or "0000"
            entry_min = hhmm_to_min(ata) - 10
        rep1_min = entry_min + 3
        eta_min = entry_min + 10
        # atd: arbitrariamente -100 min prima (volo in rotta)
        atd_min = entry_min - 60
    else:
        # partenza: usa EOBT = time_str (dal PDF)
        eobt_str = pdf_flight.get("time_str", "0000")
        eobt_min = hhmm_to_min(eobt_str)
        eta_min = eobt_min + 90  # placeholder

    if replace_mode and ex_flight_el is not None:
        # Modifica il volo esistente — i tempi (ETO/ETA/ATD/EOBT) NON vengono toccati
        f_el = ex_flight_el
        if not keep_callsign:
            f_el.set("callsign", pdf_flight["acft_id"])
        # FR
        fr_el = f_el.find("FR")
        if fr_el is not None:
            fr_el.set("ext", fr_ext); fr_el.set("val", fr_val)
        # ADEP/ADES
        adep_el = f_el.find("ADEP")
        if adep_el is not None: adep_el.set("val", pdf_flight["dep"])
        ades_el = f_el.find("ADES")
        if ades_el is not None: ades_el.set("val", pdf_flight["arr"])
        # PLV (livello di crociera dal PDF)
        plv_el = f_el.find("PLV")
        if plv_el is not None: plv_el.set("val", plv_str)
        else: ET.SubElement(f_el, "PLV", {"val": plv_str})
        # SPEED
        spd_el = f_el.find("SPEED")
        if spd_el is not None: spd_el.set("val", tas_val)
        else: ET.SubElement(f_el, "SPEED", {"val": tas_val})
        # ROUTE: aggiorna la stringa, ma mantieni i Report già presenti nell'XML
        # (ETO/wptid già assegnati nell'esercizio non vengono alterati)
        route_el = f_el.find("ROUTE")
        if route_el is not None:
            route_el.set("val", pdf_flight["route"])
            # Se il wptid ENTRY non è ancora presente, aggiungilo
            if is_arr and is_ifr and entry_wptid:
                existing = {r.get("type") for r in route_el.findall("Report")}
                if "ENTRY" not in existing:
                    # ETO di default neutro (l'utente dovrà impostarlo nel simulatore)
                    ET.SubElement(route_el, "Report", {
                        "type": "ENTRY", "eto": "0010", "wptid": entry_wptid
                    })
                if "REP1" not in existing:
                    ET.SubElement(route_el, "Report", {
                        "type": "REP1", "eto": "0013", "wptid": "5OUT"
                    })
        else:
            route_el = ET.SubElement(f_el, "ROUTE", {"val": pdf_flight["route"]})
            if is_arr and is_ifr and entry_wptid:
                ET.SubElement(route_el, "Report", {"type": "ENTRY", "eto": "0010", "wptid": entry_wptid})
                ET.SubElement(route_el, "Report", {"type": "REP1",  "eto": "0013", "wptid": "5OUT"})
        # aircraft company
        mark_id = (f_el.find("Aircraft").get("markId") if f_el.find("Aircraft") is not None else None)
        if mark_id:
            _update_aircraft(root_el, mark_id, sim_type, company_val)
        return True, ""

    else:
        # AGGIUNTA NUOVO VOLO
        # extra è il dict restituito da AddFlightDialog
        extra = entry_eto_str or {}
        eto_entry  = extra.get("eto_entry", "0010")
        eto_rep1   = extra.get("eto_rep1",  "0013")
        time_eobt  = extra.get("eobt", "0000")
        time_eta   = extra.get("eta",  "0100")
        time_atd   = extra.get("atd",  "-0100")

        flights_el = root_el.find("Flights")
        if flights_el is None:
            return False, "<Flights> non trovato"
        marchio = next_marchio_reg(tree)
        ssrc    = next_ssrc(tree)
        pkb     = next_pkb(tree)

        attrs = {
            "type": "STANDARD", "datalink": "Y",
            "callsign": pdf_flight["acft_id"],
            "xpndr": "S", "correlated": "Y", "nfpl": "N",
        }
        if is_dep:
            attrs["readyToDeparture"] = "Y"
            attrs["engrunning"] = "Y"

        f_el = ET.SubElement(flights_el, "Flight", attrs)
        ET.SubElement(f_el, "Aircraft", {"markId": marchio})
        ET.SubElement(f_el, "SSRC",     {"val": ssrc})
        ET.SubElement(f_el, "FR",       {"ext": fr_ext, "val": fr_val})
        ET.SubElement(f_el, "ADEP",     {"val": pdf_flight["dep"]})
        ET.SubElement(f_el, "ADES",     {"val": pdf_flight["arr"]})
        ET.SubElement(f_el, "PKB",      {"val": pkb})

        if is_dep:
            ET.SubElement(f_el, "ETD",    {"val": time_eobt})
            ET.SubElement(f_el, "CwpETD", {"val": time_eobt})
            ET.SubElement(f_el, "EOBT",   {"val": time_eobt})
            ET.SubElement(f_el, "CwpETA", {"val": time_eta})
            ET.SubElement(f_el, "ALV",    {"val": "90"})
        else:
            ET.SubElement(f_el, "CwpETD", {"val": time_atd})
            ET.SubElement(f_el, "EOBT",   {"val": time_atd})
            ET.SubElement(f_el, "CwpETA", {"val": time_eta})
            ET.SubElement(f_el, "ATD",    {"val": time_atd})
            ET.SubElement(f_el, "ETA",    {"initialAlt_ft": str(plv_int * 100), "val": time_eta})
            ET.SubElement(f_el, "ALV",    {"val": "30"})

        ET.SubElement(f_el, "PLV",   {"val": plv_str})
        ET.SubElement(f_el, "SPEED", {"val": tas_val})
        route_el = ET.SubElement(f_el, "ROUTE", {"val": pdf_flight["route"]})
        if is_arr and is_ifr and entry_wptid:
            ET.SubElement(route_el, "Report", {"type": "ENTRY", "eto": eto_entry, "wptid": entry_wptid})
            ET.SubElement(route_el, "Report", {"type": "REP1",  "eto": eto_rep1,  "wptid": "5OUT"})

        # Aircraft
        aircrafts_el = root_el.find("Aircrafts")
        if aircrafts_el is None:
            aircrafts_el = ET.SubElement(root_el, "Aircrafts")
        ac_el = ET.SubElement(aircrafts_el, "Aircraft", {
            "type": sim_type, "variant": "DEFAULT",
            "marchioReg": marchio, "cmdDelay_ms": "0",
        })
        ET.SubElement(ac_el, "Company",    {"val": company_val})
        ET.SubElement(ac_el, "Attributes", {"R833": "N"})
        return True, ""

def _set_or_add(parent, tag, attribs):
    el = parent.find(tag)
    if el is not None:
        for k, v in attribs.items(): el.set(k, v)
    else:
        ET.SubElement(parent, tag, attribs)

def _update_aircraft(root_el, mark_id, sim_type, company_val):
    for ac in root_el.iter("Aircraft"):
        if ac.get("marchioReg") == mark_id:
            ac.set("type", sim_type)
            comp = ac.find("Company")
            if comp is not None: comp.set("val", company_val)
            else: ET.SubElement(ac, "Company", {"val": company_val})
            return

# ─────────────────────────────────────────
#  Dialog Model Selector
# ─────────────────────────────────────────
class ModelDialog(tk.Toplevel):
    def __init__(self, parent, flight: dict):
        super().__init__(parent)
        self.title("Modello simulatore")
        self.resizable(False, False)
        self.attributes("-topmost", True)
        self.grab_set()
        self.result = (None, None)
        self._models = load_models()
        self._flight = flight
        icao_type = flight["type"]
        self._sim_guess = sim_type_for_icao(icao_type)
        self._comp_guess = guess_company_val(flight["acft_id"], self._sim_guess) if self._sim_guess else None

        frm = ttk.Frame(self, padding=14)
        frm.pack(fill="both", expand=True)

        ttk.Label(frm, text=f"Volo: {flight['acft_id']}  Tipo ICAO: {icao_type}",
                  font=("TkDefaultFont", 10, "bold")).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 10))

        ttk.Label(frm, text="Tipo simulatore:").grid(row=1, column=0, sticky="w")
        self._sim_var = tk.StringVar(value=self._sim_guess or "")
        sim_cb = ttk.Combobox(frm, textvariable=self._sim_var,
                               values=sorted(self._models.keys()), width=22)
        sim_cb.grid(row=1, column=1, sticky="w", padx=(6,0), pady=2)
        sim_cb.bind("<<ComboboxSelected>>", lambda *_: self._refresh())
        sim_cb.bind("<KeyRelease>", lambda *_: self._refresh())

        ttk.Label(frm, text="Company (livrea):").grid(row=2, column=0, sticky="w")
        self._comp_var = tk.StringVar()
        self._comp_cb = ttk.Combobox(frm, textvariable=self._comp_var, width=44)
        self._comp_cb.grid(row=2, column=1, sticky="w", padx=(6,0), pady=2)

        self._warn_var = tk.StringVar()
        ttk.Label(frm, textvariable=self._warn_var, foreground="red",
                  wraplength=360).grid(row=3, column=0, columnspan=2, sticky="w", pady=(4,0))

        self._refresh()

        btn_bar = ttk.Frame(frm)
        btn_bar.grid(row=4, column=0, columnspan=2, sticky="e", pady=(12,0))
        ttk.Button(btn_bar, text="Annulla",  command=self._cancel).pack(side="right", padx=(6,0))
        ttk.Button(btn_bar, text="Conferma", command=self._ok).pack(side="right")
        self.wait_window()

    def _refresh(self):
        sim = self._sim_var.get().strip().upper()
        companies = self._models.get(sim, [])
        vals = [f"{c['val']}  ({c['name']})" for c in companies]
        self._comp_cb["values"] = vals
        if not companies:
            self._warn_var.set(f"! '{sim}' non trovato in Models.xml")
            self._comp_var.set("")
        else:
            self._warn_var.set("")
            guess = guess_company_val(self._flight["acft_id"], sim)
            matched = next((v for v in vals if guess and v.startswith(guess)), "")
            self._comp_var.set(matched or vals[0])

    def _ok(self):
        sim = self._sim_var.get().strip().upper()
        if not sim:
            messagebox.showwarning("Attenzione", "Specifica un tipo.", parent=self); return
        raw = self._comp_var.get().strip()
        val = raw.split()[0] if raw else ""
        if not val:
            messagebox.showwarning("Attenzione", "Specifica una livrea.", parent=self); return
        self.result = (sim, val)
        self.destroy()

    def _cancel(self):
        self.result = (None, None)
        self.destroy()

# ─────────────────────────────────────────
#  Finestra principale: assegnazione voli
# ─────────────────────────────────────────
class AssignWindow(tk.Toplevel):
    """
    Finestra a due colonne: sinistra=voli PDF, destra=voli Exercise.
    Drag & drop per assegnare.
    """
    def __init__(self, parent, pdf_flights, ad, ex_path, ex_tree, entry_wptid):
        super().__init__(parent)
        self.title(f"Assegna voli — {ad}  ←→  {os.path.basename(ex_path)}")
        self.geometry("1300x750")
        self.resizable(True, True)

        self.ad = ad
        self.ex_path = ex_path
        self.ex_tree = ex_tree
        self.entry_wptid = entry_wptid

        # stato drag
        self._drag_source = None

        # Separazione arrivi/partenze
        self.arr_flights = [f for f in pdf_flights if f["arr"] == ad]
        self.dep_flights = [f for f in pdf_flights if f["dep"] == ad and f["arr"] != ad]

        # voli exercise
        self.ex_flights = get_exercise_flights(ex_tree)
        self.ex_arr = [f for f in self.ex_flights if f["arr"] == ad]
        self.ex_dep = [f for f in self.ex_flights if f["dep"] == ad]

        # assignments: lista di (pdf_flight, ex_flight_or_None, keep_callsign)
        self.assignments = []

        self._build_ui()

    def _build_ui(self):
        # Intestazione
        top = ttk.Frame(self, padding=(10, 8))
        top.pack(fill="x")
        ttk.Label(top, text=f"Wpt ENTRY: {self.entry_wptid}  |  I tempi ETO/ETA vengono mantenuti dall'esercizio",
                  font=("TkDefaultFont", 10, "bold")).pack(side="left")
        ttk.Button(top, text="Conferma aggiornamento voli",
                   command=self._confirm).pack(side="right")

        sep = ttk.Separator(self, orient="horizontal")
        sep.pack(fill="x")

        # Due colonne
        cols = ttk.Frame(self, padding=6)
        cols.pack(fill="both", expand=True)
        cols.columnconfigure(0, weight=1)
        cols.columnconfigure(1, weight=1)

        # ── Colonna sinistra: voli PDF ──────────────────────
        lf_left = ttk.LabelFrame(cols, text="Voli da PDF  (drag → destra per assegnare)",
                                  padding=6)
        lf_left.grid(row=0, column=0, sticky="nsew", padx=(0, 4))

        self._left_canvas, self._left_inner = self._make_scroll_frame(lf_left)

        # ── Colonna destra: voli Exercise ──────────────────
        lf_right = ttk.LabelFrame(cols, text="Voli nell'Esercizio  (drop qui)",
                                   padding=6)
        lf_right.grid(row=0, column=1, sticky="nsew", padx=(4, 0))

        self._right_canvas, self._right_inner = self._make_scroll_frame(lf_right)

        self._build_left()
        self._build_right()

    def _make_scroll_frame(self, parent):
        container = ttk.Frame(parent)
        container.pack(fill="both", expand=True)
        canvas = tk.Canvas(container, highlightthickness=0, bg="#f9f9f9")
        sb = ttk.Scrollbar(container, orient="vertical", command=canvas.yview)
        inner = ttk.Frame(canvas)
        inner.bind("<Configure>",
                   lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=inner, anchor="nw")
        canvas.configure(yscrollcommand=sb.set)
        canvas.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        canvas.bind_all("<MouseWheel>",
                        lambda e: canvas.yview_scroll(int(-1*(e.delta/120)), "units"))
        return canvas, inner

    # ── costruzione righe sinistra ─────────────────────────────
    def _build_left(self):
        for w in self._left_inner.winfo_children(): w.destroy()

        ttk.Label(self._left_inner, text="ARRIVI",
                  font=("TkDefaultFont", 10, "bold"), foreground="#c0392b").pack(anchor="w", pady=(4,2))
        for f in self.arr_flights:
            self._left_row(f, "ARR")

        ttk.Separator(self._left_inner, orient="horizontal").pack(fill="x", pady=6)
        ttk.Label(self._left_inner, text="PARTENZE",
                  font=("TkDefaultFont", 10, "bold"), foreground="#27ae60").pack(anchor="w", pady=(4,2))
        for f in self.dep_flights:
            self._left_row(f, "DEP")

    def _left_row(self, f, kind):
        sim_t = sim_type_for_icao(f["type"])
        sim_label = sim_t or f"!{f['type']}"
        color = "#c0392b" if kind == "ARR" else "#27ae60"
        already = any(a[0] is f for a in self.assignments)
        bg = "#d5f5e3" if already else "#fff"
        arrow = "←" if kind == "ARR" else "→"

        row = tk.Frame(self._left_inner, bg=bg, relief="raised", bd=1, cursor="hand2")
        row.pack(fill="x", padx=4, pady=2)

        # mostra anche la rotta estratta dal PDF (prime 60 car.)
        route_preview = f["route"][:60] + ("…" if len(f["route"]) > 60 else "")
        main_text = (f"{arrow} {f['acft_id']:10} {f['dep']}→{f['arr']}  "
                     f"[{f['fr']}] {sim_label}  FL{f['lev']:>3}")

        lbl = tk.Label(row,
                       text=main_text,
                       bg=bg, fg=color, anchor="w", font=("Courier", 10))
        lbl.pack(fill="x", padx=6, pady=(3, 0))

        route_lbl = tk.Label(row,
                             text=f"   {route_preview}",
                             bg=bg, fg="#555", anchor="w", font=("Courier", 8))
        route_lbl.pack(fill="x", padx=6, pady=(0, 3))

        for widget in (row, lbl, route_lbl):
            widget.bind("<ButtonPress-1>",   lambda e, fl=f: self._start_drag(fl))

    # ── costruzione righe destra ───────────────────────────────
    def _build_right(self):
        # rimuove tutto tranne la zona aggiungi (ultima)
        children = self._right_inner.winfo_children()
        for w in children[:-1] if children else children: w.destroy()
        # Svuota e ricostruisce
        for w in self._right_inner.winfo_children(): w.destroy()

        ttk.Label(self._right_inner, text="ARRIVI",
                  font=("TkDefaultFont", 10, "bold"), foreground="#c0392b").pack(anchor="w", pady=(4,2))
        for ex in self.ex_arr:
            self._right_row(ex, "ARR")

        ttk.Separator(self._right_inner, orient="horizontal").pack(fill="x", pady=6)
        ttk.Label(self._right_inner, text="PARTENZE",
                  font=("TkDefaultFont", 10, "bold"), foreground="#27ae60").pack(anchor="w", pady=(4,2))
        for ex in self.ex_dep:
            self._right_row(ex, "DEP")

        # zona aggiungi
        add_frame = tk.Frame(self._right_inner, relief="dashed", bd=2,
                             bg="#eaf4ff", cursor="hand2")
        add_frame.pack(fill="x", padx=4, pady=8)
        add_frame._is_add_zone = True
        lbl = tk.Label(add_frame, text="⊕  Trascina qui per AGGIUNGERE un nuovo volo",
                       font=("TkDefaultFont", 10, "bold"), fg="#2a7ae2", bg="#eaf4ff",
                       anchor="center")
        lbl.pack(fill="x", pady=10)
        lbl._is_add_zone = True

    def _right_row(self, ex, kind):
        # cerca se già assegnato
        assigned_pdf = next((a[0] for a in self.assignments if a[1] is ex), None)
        color = "#c0392b" if kind == "ARR" else "#27ae60"
        bg = "#fef9e7" if assigned_pdf else "#fff"
        arrow = "←" if kind == "ARR" else "→"

        row = tk.Frame(self._right_inner, bg=bg, relief="groove", bd=1, cursor="hand2")
        row.pack(fill="x", padx=4, pady=2)
        row._flight_target = ex

        cs_text = ex["callsign"]
        if assigned_pdf:
            cs_text = f"{cs_text}  ← {assigned_pdf['acft_id']}"

        sim_label = ex.get("sim_type", "") or "?"
        fr_label  = ex.get("fr", "")
        plv_label = ex.get("plv", "---")
        main_text = (f"{arrow} {cs_text:10} {ex['dep']}→{ex['arr']}  "
                     f"[{fr_label}] {sim_label}  FL{plv_label:>3}")
        lbl = tk.Label(row, text=main_text,
                       bg=bg, fg=color, anchor="w", font=("Courier", 10))
        lbl.pack(fill="x", padx=6, pady=(3, 0))
        lbl._flight_target = ex

        route_val  = ex.get("route", "")
        route_prev = route_val[:60] + ("…" if len(route_val) > 60 else "")
        rlbl = tk.Label(row, text=f"   {route_prev}",
                        bg=bg, fg="#555", anchor="w", font=("Courier", 8))
        rlbl.pack(fill="x", padx=6, pady=(0, 3))
        rlbl._flight_target = ex

    # ── drag & drop ────────────────────────────────────────────
    # Approccio: alla pressione registriamo la sorgente; al rilascio
    # (bindato a livello di Toplevel) cerchiamo il widget sotto il cursore.

    def _start_drag(self, flight):
        self._drag_source = flight
        self.config(cursor="fleur")
        self.bind("<ButtonRelease-1>", self._on_release, add=True)

    def _on_release(self, event):
        """Fired on the Toplevel when mouse is released anywhere."""
        self.unbind("<ButtonRelease-1>")
        self.config(cursor="")
        if self._drag_source is None:
            return

        try:
            widget = self.winfo_containing(event.x_root, event.y_root)
        except Exception:
            widget = None

        target = None
        add_drop = False
        w = widget
        while w is not None:
            if getattr(w, "_flight_target", None) is not None:
                target = w._flight_target
                break
            if getattr(w, "_is_add_zone", False):
                add_drop = True
                break
            try:
                w = w.master
            except Exception:
                break

        pdf = self._drag_source
        self._drag_source = None

        if add_drop:
            self._do_drop_add(pdf)
        elif target is not None:
            self._do_drop_on(pdf, target)

    def _do_drop_on(self, pdf, ex_flight):

        # Controlla compatibilità tipo (ARR/DEP)
        pdf_is_arr = pdf["arr"] == self.ad
        ex_is_arr  = ex_flight["arr"] == self.ad
        if pdf_is_arr != ex_is_arr:
            messagebox.showwarning("Tipo diverso",
                "Non puoi assegnare un arrivo a una partenza (o viceversa).",
                parent=self)
            return

        # Chiedi se tenere callsign
        keep = messagebox.askyesno(
            "Nominativo",
            f"Tenere il nominativo originale dell'esercizio?\n"
            f"  Originale: {ex_flight['callsign']}\n"
            f"  Dal PDF:   {pdf['acft_id']}",
            parent=self
        )

        # Dialog modello
        mdlg = ModelDialog(self, pdf)
        sim_type, company_val = mdlg.result
        if sim_type is None:
            return

        # rimuovi eventuale assegnazione precedente su questo ex_flight
        self.assignments = [a for a in self.assignments if a[1] is not ex_flight]
        # rimuovi eventuale assegnazione precedente di questo pdf_flight
        self.assignments = [a for a in self.assignments if a[0] is not pdf]

        self.assignments.append((pdf, ex_flight, keep, sim_type, company_val))
        self._build_left()
        self._build_right()

    def _do_drop_add(self, pdf):
        # Dialog modello
        mdlg = ModelDialog(self, pdf)
        sim_type, company_val = mdlg.result
        if sim_type is None:
            return

        # Dialog per i campi aggiuntivi che nel PDF non ci sono
        adlg = AddFlightDialog(self, pdf, sim_type)
        if adlg.result is None:
            return
        extra = adlg.result  # dict con eto_entry, eto_rep1, eobt/eta placeholder

        # rimuovi eventuale assegnazione precedente di questo pdf_flight
        self.assignments = [a for a in self.assignments if a[0] is not pdf]

        self.assignments.append((pdf, None, False, sim_type, company_val, extra))
        self._build_left()
        self._build_right()

    # ── conferma ──────────────────────────────────────────────
    def _confirm(self):
        if not self.assignments:
            messagebox.showinfo("Info", "Nessun volo da aggiornare.", parent=self)
            return

        errors = []; added = []; modified = []

        for item in self.assignments:
            replace = item[1] is not None
            if replace:
                pdf_f, ex_f, keep_cs, sim_type, company_val = item
                extra = None
            else:
                pdf_f, ex_f, keep_cs, sim_type, company_val, extra = item

            ok, err = apply_flight_to_exercise(
                self.ex_tree, ex_f["_el"] if ex_f else None,
                pdf_f, sim_type, company_val, keep_cs,
                self.entry_wptid, extra,
                use_eta=False, ad=self.ad,
                replace_mode=replace
            )
            if ok:
                if replace:
                    modified.append(f"{pdf_f['acft_id']} → {ex_f['callsign']}")
                else:
                    added.append(pdf_f["acft_id"])
            else:
                errors.append(f"{pdf_f['acft_id']}: {err}")

        try:
            save_exercise(self.ex_path, self.ex_tree)
        except Exception as e:
            messagebox.showerror("Errore salvataggio", str(e), parent=self)
            return

        msg = ""
        if modified: msg += "Modificati:\n" + "\n".join(modified) + "\n\n"
        if added:    msg += "Aggiunti:\n"   + "\n".join(added)    + "\n\n"
        if errors:   msg += "Errori:\n"     + "\n".join(errors)

        messagebox.showinfo("Completato", msg or "Nessuna modifica.", parent=self)
        self.assignments.clear()
        # Ricarica i voli dell'esercizio
        self.ex_flights = get_exercise_flights(self.ex_tree)
        self.ex_arr = [f for f in self.ex_flights if f["arr"] == self.ad]
        self.ex_dep = [f for f in self.ex_flights if f["dep"] == self.ad]
        self._build_left()
        self._build_right()



# ─────────────────────────────────────────
#  Dialog aggiunta volo (campi mancanti dal PDF)
# ─────────────────────────────────────────
class AddFlightDialog(tk.Toplevel):
    """
    Raccoglie i campi temporali che il PDF non fornisce,
    necessari per aggiungere un volo completamente nuovo all'esercizio.
    """
    def __init__(self, parent, flight: dict, sim_type: str):
        super().__init__(parent)
        self.title(f"Aggiungi volo: {flight['acft_id']}")
        self.resizable(False, False)
        self.attributes("-topmost", True)
        self.grab_set()
        self.result = None
        is_arr = flight.get("arr") and flight["arr"] != flight.get("dep","")

        frm = ttk.Frame(self, padding=16)
        frm.pack(fill="both", expand=True)

        ttk.Label(frm, text=f"Volo:  {flight['acft_id']}   {flight['dep']}→{flight['arr']}  "
                             f"[{flight['fr']}] {sim_type}  FL{flight['lev']}",
                  font=("TkDefaultFont", 10, "bold")).grid(
                      row=0, column=0, columnspan=2, sticky="w", pady=(0,10))

        ttk.Label(frm, text="Tutti i tempi sono offset HHMM relativi all'ora zero dell'esercizio (es. 0010 = +10 min).",
                  foreground="#555", font=("TkDefaultFont", 9)).grid(
                      row=1, column=0, columnspan=2, sticky="w", pady=(0,8))


        row_idx = 2
        if is_arr:
            ttk.Label(frm, text="ETO waypoint ENTRY (es. 0010):").grid(
                row=row_idx, column=0, sticky="w", pady=3)
            self._eto_entry = tk.StringVar(value="0010")
            ttk.Entry(frm, textvariable=self._eto_entry, width=10).grid(
                row=row_idx, column=1, sticky="w", padx=6)
            row_idx += 1

            ttk.Label(frm, text="ETO waypoint REP1/5OUT (es. 0013):").grid(
                row=row_idx, column=0, sticky="w", pady=3)
            self._eto_rep1 = tk.StringVar(value="0013")
            ttk.Entry(frm, textvariable=self._eto_rep1, width=10).grid(
                row=row_idx, column=1, sticky="w", padx=6)
            row_idx += 1

            ttk.Label(frm, text="ATD (offset negativo es. -0100):").grid(
                row=row_idx, column=0, sticky="w", pady=3)
            self._atd = tk.StringVar(value="-0100")
            ttk.Entry(frm, textvariable=self._atd, width=10).grid(
                row=row_idx, column=1, sticky="w", padx=6)
            row_idx += 1

            ttk.Label(frm, text="ETA (es. 0020):").grid(
                row=row_idx, column=0, sticky="w", pady=3)
            self._eta = tk.StringVar(value="0020")
            ttk.Entry(frm, textvariable=self._eta, width=10).grid(
                row=row_idx, column=1, sticky="w", padx=6)
            row_idx += 1
        else:
            # partenza
            ttk.Label(frm, text="EOBT (es. 0010):").grid(
                row=row_idx, column=0, sticky="w", pady=3)
            self._eobt = tk.StringVar(value=flight.get("time_str", "0010"))
            ttk.Entry(frm, textvariable=self._eobt, width=10).grid(
                row=row_idx, column=1, sticky="w", padx=6)
            row_idx += 1

            ttk.Label(frm, text="ETA (es. 0100):").grid(
                row=row_idx, column=0, sticky="w", pady=3)
            self._eta = tk.StringVar(value="0100")
            ttk.Entry(frm, textvariable=self._eta, width=10).grid(
                row=row_idx, column=1, sticky="w", padx=6)
            row_idx += 1

        self._is_arr = is_arr
        btn_bar = ttk.Frame(frm)
        btn_bar.grid(row=row_idx, column=0, columnspan=2, sticky="e", pady=(14,0))
        ttk.Button(btn_bar, text="Annulla",  command=self.destroy).pack(side="right", padx=(6,0))
        ttk.Button(btn_bar, text="Aggiungi", command=self._ok).pack(side="right")
        self.wait_window()

    def _ok(self):
        if self._is_arr:
            self.result = {
                "eto_entry": self._eto_entry.get().strip(),
                "eto_rep1":  self._eto_rep1.get().strip(),
                "atd":       self._atd.get().strip(),
                "eta":       self._eta.get().strip(),
                "eobt":      self._atd.get().strip(),  # alias
            }
        else:
            self.result = {
                "eto_entry": "0010",
                "eto_rep1":  "0013",
                "eobt":      self._eobt.get().strip(),
                "eta":       self._eta.get().strip(),
                "atd":       "-0100",
            }
        self.destroy()

# ─────────────────────────────────────────
#  Dialog setup iniziale
# ─────────────────────────────────────────
class SetupDialog(tk.Toplevel):
    """Raccoglie: file PDF, file Exercise, wptid ENTRY, ETO ENTRY."""
    def __init__(self, parent):
        super().__init__(parent)
        self.title("Configurazione sessione")
        self.resizable(False, False)
        self.attributes("-topmost", True)
        self.grab_set()
        self.result = None

        frm = ttk.Frame(self, padding=18)
        frm.pack(fill="both", expand=True)

        ttk.Label(frm, text="Nuova sessione di editing",
                  font=("TkDefaultFont", 13, "bold")).grid(row=0, column=0, columnspan=3,
                                                            sticky="w", pady=(0, 14))

        # PDF
        ttk.Label(frm, text="File PDF traffico:").grid(row=1, column=0, sticky="w", pady=4)
        self._pdf_var = tk.StringVar()
        ttk.Entry(frm, textvariable=self._pdf_var, width=48).grid(row=1, column=1, padx=6)
        ttk.Button(frm, text="Sfoglia…", command=self._browse_pdf).grid(row=1, column=2)

        # Exercise
        ttk.Label(frm, text="File Exercise XML:").grid(row=2, column=0, sticky="w", pady=4)
        self._ex_var = tk.StringVar()
        ttk.Entry(frm, textvariable=self._ex_var, width=48).grid(row=2, column=1, padx=6)
        ttk.Button(frm, text="Sfoglia…", command=self._browse_ex).grid(row=2, column=2)

        # Models.xml (opzionale se già a fianco dello script)
        ttk.Label(frm, text="Models.xml (opz.):").grid(row=3, column=0, sticky="w", pady=4)
        self._mdl_var = tk.StringVar(value=MODELS_XML if os.path.exists(MODELS_XML) else "")
        ttk.Entry(frm, textvariable=self._mdl_var, width=48).grid(row=3, column=1, padx=6)
        ttk.Button(frm, text="Sfoglia…", command=self._browse_mdl).grid(row=3, column=2)

        ttk.Separator(frm, orient="horizontal").grid(row=4, column=0, columnspan=3,
                                                      sticky="ew", pady=10)

        # wptid + ETO
        ttk.Label(frm, text="Waypoint ENTRY (wptid):").grid(row=5, column=0, sticky="w", pady=4)
        self._wpt_var = tk.StringVar(value="ECLOZ")
        ttk.Entry(frm, textvariable=self._wpt_var, width=12).grid(row=5, column=1, sticky="w", padx=6)

        ttk.Label(frm, text="(L'ETO verrà inserito singolarmente per ogni volo al momento dell'assegnazione)",
                  foreground="#555", font=("TkDefaultFont", 9)).grid(
                      row=6, column=0, columnspan=3, sticky="w")

        btn_bar = ttk.Frame(frm)
        btn_bar.grid(row=7, column=0, columnspan=3, sticky="e", pady=(16, 0))
        ttk.Button(btn_bar, text="Annulla", command=self.destroy).pack(side="right", padx=(8,0))
        ttk.Button(btn_bar, text="Avvia", command=self._ok).pack(side="right")

        self.wait_window()

    def _browse_pdf(self):
        p = filedialog.askopenfilename(title="PDF Aerodrome Traffic",
                                        filetypes=[("PDF","*.pdf"),("Tutti","*.*")])
        if p: self._pdf_var.set(p)

    def _browse_ex(self):
        p = filedialog.askopenfilename(title="Exercise XML",
                                        filetypes=[("XML","*.xml"),("Tutti","*.*")])
        if p: self._ex_var.set(p)

    def _browse_mdl(self):
        p = filedialog.askopenfilename(title="Models XML",
                                        filetypes=[("XML","*.xml"),("Tutti","*.*")])
        if p: self._mdl_var.set(p)

    def _ok(self):
        pdf = self._pdf_var.get().strip()
        ex  = self._ex_var.get().strip()
        mdl = self._mdl_var.get().strip()
        wpt = self._wpt_var.get().strip().upper()

        if not pdf or not os.path.exists(pdf):
            messagebox.showwarning("Errore", "Seleziona un PDF valido.", parent=self); return
        if not ex or not os.path.exists(ex):
            messagebox.showwarning("Errore", "Seleziona un Exercise XML valido.", parent=self); return
        if not wpt:
            messagebox.showwarning("Errore", "Inserisci il wptid ENTRY.", parent=self); return

        global _models_cache
        if mdl and os.path.exists(mdl) and mdl != MODELS_XML:
            _models_cache = None
            load_models(mdl)

        self.result = (pdf, ex, wpt)
        self.destroy()


# ─────────────────────────────────────────
#  Entry point GUI
# ─────────────────────────────────────────
def avvia_sessione():
    dlg = SetupDialog(root)
    if dlg.result is None:
        return
    pdf_path, ex_path, wpt = dlg.result

    # PDF → testo
    try:
        prepara_workdir(pdf_path)
        converti_pdf()
        txt = carica_txt()
        ad  = estrai_ad(txt)
        flights = parse_flights(txt, ad)
    except Exception as e:
        messagebox.showerror("Errore lettura PDF", str(e))
        return

    if not flights:
        messagebox.showinfo("Info", f"Nessun volo trovato per {ad} nel PDF.")
        return

    # Carica Exercise
    try:
        ex_tree = load_exercise(ex_path)
    except Exception as e:
        messagebox.showerror("Errore Exercise", str(e))
        return

    AssignWindow(root, flights, ad, ex_path, ex_tree, wpt)


root = tk.Tk()
root.title("Traffic Tool v5")
root.resizable(False, False)

hdr = ttk.Frame(root, padding=(24, 18, 24, 10))
hdr.pack(fill="x")
ttk.Label(hdr, text="Traffic Tool v5",
          font=("TkDefaultFont", 17, "bold")).pack(anchor="w")
ttk.Label(hdr, text="Assegna voli PDF Aerodrome Traffic → Exercise XML",
          font=("TkDefaultFont", 10)).pack(anchor="w", pady=(2,0))

ttk.Separator(root, orient="horizontal").pack(fill="x", padx=20)

main = ttk.Frame(root, padding=(24, 16, 24, 24))
main.pack(fill="both", expand=True)

ttk.Button(main, text="Avvia nuova sessione...",
           width=34, command=avvia_sessione).pack(pady=8)

ttk.Separator(main, orient="horizontal").pack(fill="x", pady=10)

ttk.Label(main,
          text="Workflow:\n"
               "1. Seleziona il PDF con i dati di traffico\n"
               "2. Seleziona il file Exercise XML da modificare\n"
               "3. Inserisci il wptid ENTRY e il suo ETO\n"
               "4. Trascina i voli PDF sui voli esercizio (sostituisci)\n"
               "   oppure sulla zona + per aggiungere\n"
               "5. Conferma → il file XML viene salvato",
          justify="left", foreground="#444").pack(anchor="w")

ttk.Separator(main, orient="horizontal").pack(fill="x", pady=10)
ttk.Button(main, text="Esci", width=16, command=root.quit).pack(pady=(4,0))

os.makedirs(EXERCISES_DIR, exist_ok=True)
root.mainloop()
