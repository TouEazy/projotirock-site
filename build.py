#!/usr/bin/env python3
"""Génère le site Projotirock dans le dossier dist/.

Sources : le Google Sheet publié (ou data/*.csv à défaut) et le flux RSS de la chaîne.
Aucune dépendance externe : python3 build.py
"""
import csv, io, json, re, shutil, sys, time, unicodedata, urllib.request, xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from datetime import date
from html import escape as esc
from pathlib import Path

ROOT = Path(__file__).parent
DIST = ROOT / "dist"
CFG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
RAPPORT = []  # remarques affichées sur /rapport/ (page non indexée)


# ---------- Lecture des données ----------

def fetch(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": "projotirock-site-builder"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8")


# Onglets du document publié, retrouvés par leur nom (insensible aux accents et majuscules)
ONGLETS = {"google_sheet_csv_groupes": ("groupes", "groupe"), "google_sheet_csv_lieux": ("lieux", "lieu"),
           "google_sheet_csv_festivals": ("festivals", "festival"),
           "google_sheet_csv_autres": ("autres videos", "autres", "autres video"),
           "google_sheet_csv_annonces": ("annonces", "annonce", "infos", "info", "bande passante", "bandeau")}
_TABS = None


def doc_tabs():
    """{nom normalisé: (base, gid, nom)} des onglets des documents publiés (config « google_sheet_document »,
    un lien ou une liste de liens : un document par fichier Google Sheets)."""
    global _TABS
    if _TABS is None:
        _TABS = {}
        docs = CFG.get("google_sheet_document") or []
        for doc in [docs] if isinstance(docs, str) else docs:
            base = re.sub(r"/pub(html)?$", "", doc.strip().split("?")[0])
            if not base:
                continue
            try:
                page = fetch(base + "/pubhtml")
                pairs = re.findall(r'sheet-button-(\d+)"[^>]*>\s*<a[^>]*>([^<]+)<', page)
                pairs += [(g, n) for n, g in re.findall(r'name:\s*"([^"]+)"[^}]*?gid:\s*"(\d+)"', page)]
                trouves = []
                for gid, name in pairs:
                    k = norm(name.replace("\\u00e9", "é")).replace("-", " ")
                    if k not in _TABS:
                        _TABS[k] = (base, gid, name)
                        trouves.append(name)
                print(f"[document {base[-12:]}] onglets publiés : {trouves}")
                if not pairs:
                    RAPPORT.append(f"Document Google …{base[-12:]} : aucun onglet trouvé (publication arrêtée ?).")
            except Exception as e:
                RAPPORT.append(f"Document Google …{base[-12:]} illisible : {e}")
    return _TABS


def read_csv(url_key, local):
    urls = []
    tabs = doc_tabs()
    for nom in ONGLETS.get(url_key, ()):
        if nom in tabs:
            urls.append(f"{tabs[nom][0]}/pub?gid={tabs[nom][1]}&single=true&output=csv")
            break
    if CFG.get(url_key, "").strip():
        urls.append(CFG[url_key].strip())
    for url in urls:
        try:
            rows = list(csv.DictReader(io.StringIO(fetch(url))))
            print(f"[{url_key}] {len(rows)} lignes, colonnes : {list(rows[0].keys()) if rows else []}")
            # garde-fou : un lien cassé ou dépublié ne doit pas vider le site
            if not rows or not any(k in rows[0] for k in ("Groupe", "Type", "Festival", "Lieu", "Lien", "ID vidéo", "Message")):
                raise ValueError("contenu inattendu (onglet dépublié ou colonnes renommées ?)")
            return rows
        except Exception as e:  # on essaie le lien suivant, puis la copie locale
            RAPPORT.append(f"Google Sheet illisible ({url_key}) : {e}.")
    if urls:
        RAPPORT.append(f"{url_key} : copie locale utilisée.")
    return list(csv.DictReader(open(ROOT / local, encoding="utf-8")))

ANNONCES = []  # annonces ponctuelles (onglet « Annonces »), injectées dans chaque page


def date_iso(v):
    v = (v or "").strip()
    m = re.match(r"(\d{1,2})[/.-](\d{1,2})[/.-](\d{2,4})", v)
    if m:
        j, mo, a = m.groups()
        a = ("20" + a) if len(a) == 2 else a
        return f"{a}-{int(mo):02d}-{int(j):02d}"
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", v)
    if m:
        return m.group(0)
    # « 5 janvier 2027 », « lundi 5 janv. 2027 », « janvier 2027 » (= le 1er)
    mois = ["janv", "fev", "mars", "avr", "mai", "juin", "juil", "aout", "sept", "oct", "nov", "dec"]
    t = norm(v)
    m = re.search(r"(?:(\d{1,2})(?:er)?\s+)?([a-z]+)\.?\s+(\d{4})", t)
    if m:
        for i, mo in enumerate(mois):
            if m.group(2).startswith(mo[:3]) and (mo != "mars" or m.group(2).startswith("mar")) and not (mo == "mai" and m.group(2).startswith("mar")):
                return f"{m.group(3)}-{i + 1:02d}-{int(m.group(1) or 1):02d}"
    return ""


def read_annonces():
    out = []
    today = date.today().isoformat()
    lignes = list(read_csv("google_sheet_csv_annonces", "data/annonces.csv"))
    # Annonces fixes de config.json (fêtes, pauses) : toujours prises en compte, même avec l'onglet.
    lignes += [{"Début": a.get("debut", ""), "Fin": a.get("fin", ""), "Message": a.get("message", ""),
                "Lien": a.get("lien", "")} for a in CFG.get("annonces_fixes", [])]
    for r in lignes:
        r = {norm(k).strip(): (v or "").strip() for k, v in r.items() if k}
        msg = r.get("message", "")
        debut = date_iso(r.get("debut", ""))
        fin = date_iso(r.get("fin", "")) or debut
        if msg and (not debut or fin < today):
            print(f"  (ligne écartée : début={r.get('debut', '')!r}, fin={r.get('fin', '')!r}, message={msg[:50]!r})")
        if not msg or not debut:
            if msg: RAPPORT.append(f"Annonce sans date de début ignorée : {msg[:60]}")
            continue
        if fin < today:
            continue
        lien = r.get("lien", "")
        if norm(lien).strip() == "pause":
            # Ligne « pause » : coupe les annonces automatiques (vidéos, live) sur la période.
            out.append({"d": debut, "f": fin, "m": msg, "l": "", "p": 1})
            continue
        out.append({"d": debut, "f": fin, "m": msg, "l": lien if lien.startswith("http") else ""})
    print(f"Annonces actives ou à venir : {len(out)}")
    for a in out:
        print(f"  - du {a['d']} au {a['f']} : {a['m'][:70]}" + (" [pause]" if a.get("p") else "") + (" [lien]" if a["l"] else ""))
    return out



def read_rss():
    """Flux RSS de la chaîne. YouTube répond parfois 503 : on réessaie, puis on reprend la copie
    publiée lors du build précédent (assets/rss.json) pour ne pas perdre les dates."""
    cid = CFG.get("id_chaine")
    if not cid:
        return []
    ns = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}
    err = None
    for essai in range(4):
        try:
            xml = fetch(f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}")
            out = [{"id": en.findtext("yt:videoId", "", ns), "titre": en.findtext("a:title", "", ns),
                    "date": en.findtext("a:published", "", ns)[:10]}
                   for en in ET.fromstring(xml).findall("a:entry", ns)]
            if out:
                return out
            err = "flux vide"
        except Exception as e:
            err = e
        time.sleep(5 * (essai + 1))
    if base_url():
        try:
            out = json.loads(fetch(f"{base_url()}/assets/rss.json"))
            RAPPORT.append(f"Flux RSS YouTube indisponible ({err}) : copie du build précédent utilisée.")
            return out
        except Exception:
            pass
    RAPPORT.append(f"Flux RSS YouTube indisponible : {err}")
    return []


def iso_date(v):
    """Accepte 2026-12-12, 12/12/2026 ou 12/12/26 (format de Google Sheets en français)."""
    v = v.strip()
    m = re.match(r"(\d{4})-(\d{1,2})-(\d{1,2})", v)
    if m:
        return f"{m[1]}-{int(m[2]):02d}-{int(m[3]):02d}"
    m = re.match(r"(\d{1,2})/(\d{1,2})/(\d{2,4})$", v)
    if m:
        y = m[3] if len(m[3]) == 4 else "20" + m[3]
        return f"{y}-{int(m[2]):02d}-{int(m[1]):02d}"
    return ""


def col(row, *names):
    for n in names:
        if row.get(n, "").strip():
            return row[n].strip()
    return ""


def video_id(row):
    vid = col(row, "ID vidéo")
    if not vid:
        m = re.search(r"(?:v=|youtu\.be/|shorts/)([\w-]{11})", col(row, "Vidéo Projotirock"))
        vid = m.group(1) if m else ""
    return vid


# ---------- Géolocalisation (hors ligne) ----------

def norm(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\bste\b", "sainte", s)
    s = re.sub(r"\bst\b", "saint", s)
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


PRIO = {"FR": 0, "BE": 1, "CH": 2, "CA": 3, "LU": 4, "MC": 4, "RE": 4, "PF": 4, "GP": 4, "MQ": 4, "GF": 4, "NC": 4}
CITIES = {}
FR_CITIES = {}  # toutes les communes homonymes, pour départager avec le département
for r in csv.DictReader(open(ROOT / "data/villes.csv", encoding="utf-8")):
    k, p = norm(r["nom"]), PRIO.get(r["pays"], 9)
    if k not in CITIES or p < CITIES[k][0]:
        CITIES[k] = (p, float(r["lat"]), float(r["lon"]), r["pays"])
    if r["pays"] == "FR":
        FR_CITIES.setdefault(k, []).append((float(r["lat"]), float(r["lon"])))

# Noms écrits autrement dans les titres -> nom de la base, ou coordonnées directes
ALIAS = {
    "ai en provence": "aix en provence", "chaleville mezieres": "charleville mezieres", "dournenez": "douarnenez",
    "mets": "metz", "lieuron": (47.8505, -1.9586, "FR"), "saint sauveur en puisaye": (47.6203, 3.1925, "FR"),
    "lmontbelliard": "montbeliard", "nates": "nantes", "port joinville": (46.7256, -2.3478, "FR"),
    "goyave": (16.1333, -61.5667, "GP"), "tahiti": (-17.535, -149.5696, "PF"),
    "montreal": (45.5088, -73.5878, "CA"), "quebec": (46.8139, -71.2080, "CA"), "sherbrook": "sherbrooke",
    "montreuil": (48.8642, 2.4432, "FR"), "montreuil juigne": (47.5303, -0.6131, "FR"),
    "chatillon sur loire": (47.5939, 2.7539, "FR"), "sainte mere l eglise": (49.4083, -1.3167, "FR"),
    "peyrevelade": (45.7058, 2.0300, "FR"), "peyrelevade": (45.7058, 2.0300, "FR"),
    "pont du gard": (43.9475, 4.5353, "FR"), "sion": (46.2331, 7.3606, "CH"), "geneve": (46.2044, 6.1432, "CH"),
    "bruxelles": "brussels", "evian": "evian les bains", "hossegor": "soorts hossegor", "cherbourg": "cherbourg octeville",
    "charleville meziere": "charleville mezieres", "clermont": "clermont ferrand", "grand bornan": "le grand bornand",
    "varsovie": "warsaw", "anvers": "antwerpen", "ypres": "ieper", "montbelliard": "montbeliard", "le puy": "le puy en velay",
    "paris 78": "paris", "ile de la reunion": "saint denis", "la reunion": "saint denis",
}
REGIONS = {
    "ardeche": (44.75, 4.42, "FR"), "normandie": (49.12, 0.10, "FR"), "bretagne": (48.20, -2.93, "FR"),
    "occitanie": (43.89, 2.20, "FR"), "pyrenees": (42.95, 0.60, "FR"), "pays basque": (43.30, -1.30, "FR"),
    "paca": (43.93, 6.07, "FR"), "polynesie": (-17.55, -149.56, "PF"), "alpes": (45.50, 6.40, "FR"),
    "hauts de france": (50.30, 2.80, "FR"), "nord": (50.50, 3.10, "FR"), "grand est": (48.70, 6.18, "FR"),
    "franche comte": (47.10, 6.20, "FR"), "mayenne": (48.15, -0.65, "FR"), "gironde": (44.85, -0.58, "FR"),
    "oise": (49.41, 2.42, "FR"), "belgique": (50.64, 4.67, "BE"), "suisse": (46.80, 8.23, "CH"),
    "hainaut": (50.45, 3.95, "BE"), "guadeloupe": (16.25, -61.58, "GP"), "ile d yeu": (46.72, -2.35, "FR"),
    "ontario": (44.0, -79.5, "CA"),
}


def geocode(ville):
    """Renvoie (lat, lon, pays, précision) ou None."""
    if not ville or "partout" in ville.lower():
        return None
    first = re.sub(r"\(.*?\)", "", ville.split("/")[0]).strip()
    n = norm(first)
    if n in REGIONS:
        return (*REGIONS[n], "région")
    a = ALIAS.get(n, n)
    if isinstance(a, tuple):
        return (*a, "ville")
    if a in CITIES:
        _, lat, lon, cc = CITIES[a]
        return lat, lon, cc, "ville"
    return None


# ---------- Départements (pour filtrer la carte par département) ----------

BASEMAP = json.loads((ROOT / "assets/fond-carte.json").read_text(encoding="utf-8"))
DEPTS = [(f["properties"]["c"], f["properties"]["n"], f["geometry"]) for f in BASEMAP["features"] if f["properties"]["k"] == "d"]


def _in_ring(x, y, ring):
    inside = False
    for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside


REGION_DEPS = {
    "Auvergne-Rhône-Alpes": "01 03 07 15 26 38 42 43 63 69 73 74", "Bourgogne-Franche-Comté": "21 25 39 58 70 71 89 90",
    "Bretagne": "22 29 35 56", "Centre-Val de Loire": "18 28 36 37 41 45", "Corse": "2A 2B",
    "Grand Est": "08 10 51 52 54 55 57 67 68 88", "Hauts-de-France": "02 59 60 62 80", "Île-de-France": "75 77 78 91 92 93 94 95",
    "Normandie": "14 27 50 61 76", "Nouvelle-Aquitaine": "16 17 19 23 24 33 40 47 64 79 86 87",
    "Occitanie": "09 11 12 30 31 32 34 46 48 65 66 81 82", "Pays de la Loire": "44 49 53 72 85",
    "Provence-Alpes-Côte d'Azur": "04 05 06 13 83 84", "Outre-mer": "971 972 973 974 976"}
REGION_DE = {c: r for r, cs in REGION_DEPS.items() for c in cs.split()}


def departement(lat, lon):
    for code, nom, g in DEPTS:
        polys = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
        for p in polys:
            if _in_ring(lon, lat, p[0]) and not any(_in_ring(lon, lat, h) for h in p[1:]):
                return code, nom
    return None


DEP_CENTER = {}
for _c, _n, _g in DEPTS:
    _pts = [pt for poly in ([_g["coordinates"]] if _g["type"] == "Polygon" else _g["coordinates"]) for pt in poly[0]]
    DEP_CENTER[_c] = (sum(p[1] for p in _pts) / len(_pts), sum(p[0] for p in _pts) / len(_pts))


def geocode_fest(ville, dpt):
    """Commune + département -> (lat, lon, précision). Essaie aussi les débuts de nom (« Paris l'empreinte » -> Paris)."""
    dpt = dpt.strip().zfill(2) if dpt.strip().isdigit() else dpt.strip().upper()
    words = norm(ville).split()
    for i in range(len(words), 0, -1):
        k = " ".join(words[:i])
        if isinstance(ALIAS.get(k), tuple) and i == len(words):  # coordonnées données à la main
            return ALIAS[k][0], ALIAS[k][1], "ville"
        k = ALIAS.get(k, k) if isinstance(ALIAS.get(k, k), str) else k
        cands = FR_CITIES.get(k, [])
        for lat, lon in cands:
            d = departement(lat, lon)
            if not dpt or (d and d[0] == dpt):
                return lat, lon, "ville"
        if cands and not dpt:
            return (*cands[0], "ville")
    if dpt in DEP_CENTER:
        return (*DEP_CENTER[dpt], "département")
    g = geocode(ville)
    return (g[0], g[1], "ville") if g else None


# ---------- Préparation ----------

def punk_ou_hardcore(genre):
    """Sépare la scène hardcore (hardcore, punk hardcore, crossover) du punk."""
    return "Hardcore" if re.search(r"hardcore|crossover|\bhxc\b|beatdown", genre.lower()) else "Punk"


def famille(genre):
    g = genre.lower()
    # le premier style cité l'emporte (« stoner doom » → Stoner, « doom / stoner » → Doom)
    hits = [(m.start(), f) for f, rx in (("Stoner", r"stoner|desert|deser rock"), ("Doom", r"doom|sludge"), ("Grunge", r"grunge|shoegaze"))
            for m in [re.search(rx, g)] if m]
    if hits: return min(hits)[1]
    if re.search(r"metal|deathcore|metalcore|death|black|thrash|djent|indus", g): return "Metal"
    if re.search(r"punk|ska|hardcore|crossover|fritcore", g): return punk_ou_hardcore(g)
    if not g.strip(): return "Non précisé"
    return "Rock français" if re.search(r"fran[cç]ais|french", g) else "Rock"


FAMS = ["Rock", "Rock français", "Metal", "Punk", "Hardcore", "Stoner", "Doom", "Grunge"]
FAMCLS = {"Rock": "rock", "Rock français": "rockfr", "Metal": "metal", "Punk": "punk", "Hardcore": "hardcore", "Stoner": "stoner", "Doom": "doom", "Grunge": "grunge", "Non précisé": "autre"}


STYLE_SLUG = {"Rock": "rock", "Rock français": "rock-francais", "Metal": "metal", "Punk": "punk", "Hardcore": "hardcore", "Stoner": "stoner", "Doom": "doom", "Grunge": "grunge"}
STYLE_TXT = {
    "Rock": ("rock", "Du rock'n'roll au rock alternatif, du garage au rock progressif : les groupes de rock de la scène française et francophone présentés sur la chaîne Projotirock."),
    "Rock français": ("rock français", "Des textes en français et des guitares en avant : les groupes de rock chanté en français présentés sur la chaîne Projotirock."),
    "Metal": ("metal", "Heavy, thrash, death, black, metalcore, djent, metal symphonique ou progressif : les groupes de metal de la scène française et francophone présentés sur la chaîne Projotirock."),
    "Punk": ("punk", "Punk rock, punk mélodique, pop punk, ska punk, oi!, post-punk et punk'n'roll : les groupes punk de la scène française et francophone présentés sur la chaîne Projotirock."),
    "Hardcore": ("hardcore", "Hardcore, punk hardcore, hardcore mélodique et crossover : les groupes hardcore de la scène française et francophone présentés sur la chaîne Projotirock."),
    "Stoner": ("stoner", "Stoner rock, desert rock, heavy psyché et fuzz à fond : les groupes de stoner de la scène française et francophone présentés sur la chaîne Projotirock."),
    "Doom": ("doom et sludge", "Riffs lents et lourds, doom, sludge et post-doom : les groupes de doom de la scène française et francophone présentés sur la chaîne Projotirock."),
    "Grunge": ("grunge", "L'héritage des années 90, du grunge au shoegaze : les groupes grunge de la scène française et francophone présentés sur la chaîne Projotirock."),
}


# Sous-styles (Metal et Rock), déduits du genre annoncé : (nom, slug, regex, intro)
SOUS = {
    "Metal": [
        ("Black metal", "black-metal", r"black", "Ambiances glaciales, blast beats et chant écorché : le black metal sous toutes ses formes, atmosphérique, symphonique ou dépressif."),
        ("Death metal", "death-metal", r"death(?!core)|brutal", "Riffs massifs et growls : death metal old school, mélodique, technique ou brutal."),
        ("Thrash metal", "thrash-metal", r"thrash|crossover", "Riffs rapides et tranchants : le thrash metal, du heavy thrash au crossover."),
        ("Metalcore et deathcore", "metalcore", r"metalcore|deathcore|post.?hardcore|hardcore|core\b|screamo", "Breakdowns et refrains qui frappent : metalcore, deathcore, metal hardcore et post-hardcore."),
        ("Metal progressif et post-metal", "metal-progressif", r"prog|djent|post.?metal|post.?rock|avant|technique|instrumental|atmo|math", "Structures complexes et grandes envolées : metal progressif, djent, post-metal et metal avant-gardiste."),
        ("Metal symphonique, folk et gothique", "metal-symphonique", r"sympho|folk|goth|opera|epic|celt", "Orchestrations, mélodies et ambiances sombres : metal symphonique, folk metal et metal gothique."),
        ("Heavy, power et glam metal", "heavy-metal", r"heavy|power|glam|speed|hard", "Le metal classique : heavy metal, power metal, speed et glam."),
        ("Metal moderne, alternatif et neo", "metal-moderne", r"altern|neo|nu.?metal|modern|fusion|indus|electro|rap|groove|synth|horror|dark|mix", "Le metal d'aujourd'hui : metal alternatif, neo metal, groove, indus, électro et fusion."),
    ],
    "Punk": [
        ("Ska punk et punk festif", "ska-punk", r"ska|festif|musette", "Cuivres, skank et bonne humeur : ska punk et punk festif."),
        ("Punk folk et celtique", "punk-folk", r"folk|celt", "Violons, cornemuses et pogos : punk folk et punk celtique."),
        ("Oi! et street punk", "oi", r"\boi\b|street", "Le punk de la rue : Oi! et street punk."),
        ("Pop punk et punk mélodique", "pop-punk", r"pop.?punk|m[ée]lodique|skate", "Refrains accrocheurs et tempo rapide : pop punk, punk mélodique et skate punk."),
        ("Post-punk, cold et synth punk", "post-punk", r"post.?punk|cold|synth|[ée]lectro|noise", "Basses en avant et ambiances froides : post-punk, cold wave, synth punk et noise."),
        ("Punk'n'roll, garage et rockabilly", "punk-n-roll", r"n.?roll|garage|rockabilly|psychobilly", "Le punk qui swingue : punk'n'roll, garage punk et psychobilly."),
        ("Punk rock", "punk-rock", r".", "Le punk rock dans ce qu'il a de plus direct : trois accords, de l'énergie et des textes qui cognent."),
    ],
    "Rock": [
        ("Hard rock et heavy rock", "hard-rock", r"hard|heavy|sleaze|power rock|shock|glam", "Guitares saturées et refrains à reprendre en chœur : hard rock, heavy rock, hard FM et sleaze."),
        ("Blues rock et rock sudiste", "blues-rock", r"blues|sudiste|southern|soul", "Les racines du rock : blues rock, heavy blues et rock sudiste."),
        ("Rock progressif et post-rock", "rock-progressif", r"prog|post.?rock|math|instrumental", "Morceaux au long cours et constructions ambitieuses : rock progressif, post-rock et math rock."),
        ("Rock garage, psyché et rock'n'roll", "rock-garage", r"garage|psych|n.?roll|rock'?n|70|surf|occult|rock steady", "Énergie brute et son vintage : rock garage, rock psyché, rock'n'roll et rock 70's."),
        ("Folk et rock celtique", "folk-celtique", r"folk|celt|gallo", "Cornemuses, violons et guitares : folk rock et rock celtique."),
        ("Pop rock, électro et indé", "pop-rock", r"pop|electro|électro|trip|ind[iée]|brit|wool|poésie", "Mélodies accrocheuses et touches électroniques : pop rock, rock indé et électro rock."),
        ("Rock alternatif", "rock-alternatif", r"altern|fusion|dark|goth|screamo|rage", "Le rock alternatif, de la fusion au dark rock."),
    ],
}


def sous_style(fam, genre):
    g = (genre or "").lower()
    for nom, slug, rx, _ in SOUS.get(fam, []):
        if re.search(rx, g): return nom
    return None


SOUS_SLUG = {nom: slug for subs in SOUS.values() for nom, slug, _, _ in subs}
SOUS_TXT = {nom: intro for subs in SOUS.values() for nom, _, _, intro in subs}

ICONES = {
    "YouTube": '<path d="M21.6 7.2a2.5 2.5 0 0 0-1.8-1.8C18.2 5 12 5 12 5s-6.2 0-7.8.4A2.5 2.5 0 0 0 2.4 7.2 26 26 0 0 0 2 12a26 26 0 0 0 .4 4.8 2.5 2.5 0 0 0 1.8 1.8C5.8 19 12 19 12 19s6.2 0 7.8-.4a2.5 2.5 0 0 0 1.8-1.8A26 26 0 0 0 22 12a26 26 0 0 0-.4-4.8zM10 15V9l5.2 3z"/>',
    "Facebook": '<path d="M13.5 22v-8h2.7l.4-3.2h-3.1V8.8c0-.9.3-1.5 1.6-1.5h1.7V4.5c-.3 0-1.3-.1-2.4-.1-2.4 0-4 1.4-4 4.1v2.3H7.7V14h2.7v8z"/>',
    "Instagram": '<path d="M12 3c-2.4 0-2.7 0-3.7.1-1 0-1.6.2-2.2.4-.6.2-1.1.6-1.6 1.1S3.7 5.6 3.5 6.1c-.2.6-.4 1.2-.4 2.2C3 9.3 3 9.6 3 12s0 2.7.1 3.7c0 1 .2 1.6.4 2.2.2.6.6 1.1 1.1 1.6s1 .8 1.6 1.1c.6.2 1.2.4 2.2.4 1 .1 1.3.1 3.7.1s2.7 0 3.7-.1c1 0 1.6-.2 2.2-.4.6-.2 1.1-.6 1.6-1.1s.8-1 1.1-1.6c.2-.6.4-1.2.4-2.2.1-1 .1-1.3.1-3.7s0-2.7-.1-3.7c0-1-.2-1.6-.4-2.2-.2-.6-.6-1.1-1.1-1.6s-1-.8-1.6-1.1c-.6-.2-1.2-.4-2.2-.4C14.7 3 14.4 3 12 3zm0 1.6c2.4 0 2.6 0 3.6.1.9 0 1.4.2 1.7.3.4.2.7.4 1 .7.3.3.5.6.7 1 .1.3.3.8.3 1.7.1 1 .1 1.2.1 3.6s0 2.6-.1 3.6c0 .9-.2 1.4-.3 1.7-.2.4-.4.7-.7 1-.3.3-.6.5-1 .7-.3.1-.8.3-1.7.3-1 .1-1.2.1-3.6.1s-2.6 0-3.6-.1c-.9 0-1.4-.2-1.7-.3-.4-.2-.7-.4-1-.7-.3-.3-.5-.6-.7-1-.1-.3-.3-.8-.3-1.7-.1-1-.1-1.2-.1-3.6s0-2.6.1-3.6c0-.9.2-1.4.3-1.7.2-.4.4-.7.7-1 .3-.3.6-.5 1-.7.3-.1.8-.3 1.7-.3 1-.1 1.2-.1 3.6-.1zm0 2.8a4.6 4.6 0 1 0 0 9.2 4.6 4.6 0 0 0 0-9.2zM12 15a3 3 0 1 1 0-6 3 3 0 0 1 0 6zm5.9-7.8a1.1 1.1 0 1 1-2.2 0 1.1 1.1 0 0 1 2.2 0z"/>',
    "Twitch": '<path d="M4.3 2 3 5.4v13.8h4.6V22h2.6l2.8-2.8h3.7L22 14V2zm16 11.2-2.9 2.9h-4.6L10.3 18.6v-2.5H6.4V3.7h13.9zM15.7 6.9h1.7v5h-1.7zm-4.6 0h1.7v5h-1.7z"/>',
    "Bandcamp": '<path d="M0 18.75l7.437-13.5H24l-7.438 13.5H0z"/>',
}
ICONE_TW = '<svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor" aria-hidden="true">' + ICONES["Twitch"] + '</svg>'
COEUR = '<svg viewBox="0 0 24 24" width="18" height="18" fill="currentColor" aria-hidden="true"><path d="M12 21.4 10.6 20C5.4 15.4 2 12.3 2 8.5 2 5.4 4.4 3 7.5 3c1.7 0 3.4.8 4.5 2.1C13.1 3.8 14.8 3 16.5 3 19.6 3 22 5.4 22 8.5c0 3.8-3.4 6.9-8.6 11.5z"/></svg>'


def soutien_html(cls="soutien", texte="Soutenir"):
    u = CFG.get("soutien", "")
    return f'<a class="{cls}" href="{esc(u)}" target="_blank" rel="noopener" title="Soutenir Projotirock sur Tipeee">{COEUR}<span>{texte}</span></a>' if u else ""


def reseaux_html(cls):
    liens = "".join(f'<a href="{esc(u)}" target="_blank" rel="noopener" aria-label="{n}" title="{n}"><svg viewBox="0 0 24 24" width="22" height="22" fill="currentColor" aria-hidden="true">{ICONES[n]}</svg></a>'
                    for n, u in CFG.get("reseaux", {}).items() if n in ICONES)
    return f'<div class="{cls}">{liens}</div>' if liens else ""



def slugify(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-") or "groupe"


def city_label(v):
    v = re.sub(r"\s*\(\d+\)\s*", "", v).strip()
    return v[:1].upper() + v[1:]


def prepare():
    rows = read_csv("google_sheet_csv_groupes", "data/groupes.csv")
    autres = read_csv("google_sheet_csv_autres", "data/autres.csv")
    for a in autres:  # l'onglet peut donner un lien YouTube au lieu de l'ID
        if not col(a, "ID vidéo"):
            m = re.search(r"(?:v=|youtu\.be/|shorts/)([\w-]{11})", col(a, "Lien", "Vidéo Projotirock"))
            a["ID vidéo"] = m.group(1) if m else ""
    bands, missing_city, novid = {}, set(), []
    for rank, r in enumerate(rows):
        name, vid = col(r, "Groupe"), video_id(r)
        if name and name != "?" and not vid:
            novid.append(name)
        if not name or name == "?" or not vid:
            continue
        ville = city_label(col(r, "Ville"))
        genre = col(r, "Genre (tel que dans le titre)", "Genre")
        fam = col(r, "Famille")
        if fam == "Punk / Hardcore":  # ancienne famille commune, triée d'après le genre
            fam = punk_ou_hardcore(genre)
        fam = fam if fam in FAMS else famille(genre)
        if fam == "Rock" and famille(genre) == "Rock français":  # colonne Famille remplie avant la création de cette famille
            fam = "Rock français"
        key = (norm(name), norm(ville))
        b = bands.get(key)
        if not b:
            lat, lon = col(r, "Latitude"), col(r, "Longitude")
            g = (float(lat.replace(",", ".")), float(lon.replace(",", ".")), col(r, "Pays") or "FR", "ville") if lat and lon else geocode(ville)
            if ville and not g:
                missing_city.add(ville)
            b = bands[key] = {
                "nom": name, "ville": ville, "genre": genre, "famille": fam, "sous": sous_style(fam, genre), "rang": rank,
                "statut": col(r, "Statut") or "Actif", "geo": g, "videos": [],
                "liens": {k: col(r, k) for k in ["Chaîne YouTube du groupe", "Instagram", "Facebook", "Bandcamp", "Spotify / Deezer", "Site officiel"] if col(r, k)},
            }
        b["videos"].append({"id": vid, "titre": col(r, "Titre de la vidéo")})
    for b in bands.values():
        b["dep"] = None
        if b["geo"] and b["geo"][3] == "ville":
            b["dep"] = departement(b["geo"][0], b["geo"][1])
        elif b["geo"]:  # « Ardèche », « Gironde »… : la région citée est un département
            b["dep"] = next(((c, n) for c, n, _ in DEPTS if norm(n) == norm(b["ville"])), None)
    # slugs uniques
    used = set()
    for b in sorted(bands.values(), key=lambda b: b["rang"]):
        s = slugify(b["nom"])
        if s in used:
            s = f"{s}-{slugify(b['ville'])}"
        while s in used:
            s += "-2"
        used.add(s)
        b["slug"] = s
    if missing_city:
        RAPPORT.append("Villes introuvables (le groupe n'apparaît pas sur la carte ; ajoute Latitude/Longitude dans le tableur ou demande-moi un alias) : " + ", ".join(sorted(missing_city)))
    nogeo = [b["nom"] for b in bands.values() if not b["ville"]]
    if nogeo:
        RAPPORT.append(f"{len(nogeo)} groupes sans ville : " + ", ".join(sorted(nogeo)))
    if novid:
        RAPPORT.append(f"{len(novid)} lignes ignorées car sans lien vidéo (colonne « Vidéo Projotirock » ou « ID vidéo ») : " + ", ".join(novid))
    return list(bands.values()), autres


# ---------- Gabarits ----------

NAV = [("/", "Carte"), ("/groupes/", "Groupes"), ("/styles/", "Styles"), ("/villes/", "Villes"), ("/festivals/", "Festivals"), ("/lieux/", "Lieux"), ("/compilations/", "Compils"), ("/a-propos/", "À propos")]


def base_url():
    d = CFG.get("domaine", "").strip()
    return f"https://{d}" if d else ""


# Mesure d'audience GoatCounter : sans cookie, sans donnée personnelle
GOAT = '<script data-goatcounter="https://projotirock.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>'


def miniatures(ids):
    """{id vidéo: (url, largeur, hauteur)} : la miniature HD de YouTube quand elle existe, sinon la standard
    (toujours présente). Vérifié en parallèle ; si YouTube ne répond pas, on garde la standard partout."""
    from concurrent.futures import ThreadPoolExecutor
    def hd(vid):
        try:
            req = urllib.request.Request(f"https://i.ytimg.com/vi/{vid}/maxresdefault.jpg", method="HEAD",
                                         headers={"User-Agent": "projotirock-site-builder"})
            with urllib.request.urlopen(req, timeout=6) as r:
                return r.status == 200
        except Exception:
            return False
    ids = list(dict.fromkeys(ids))
    ok = set()
    if ids and hd(ids[0]) | hd(ids[-1]):  # test rapide : YouTube joignable ?
        with ThreadPoolExecutor(16) as ex:
            ok = {v for v, r in zip(ids, ex.map(hd, ids)) if r}
    print(f"Miniatures HD pour les aperçus de partage : {len(ok)}/{len(ids)}")
    return {v: (f"https://i.ytimg.com/vi/{v}/maxresdefault.jpg", 1280, 720) if v in ok
            else (f"https://i.ytimg.com/vi/{v}/hqdefault.jpg", 480, 360) for v in ids}


def page(path, title, desc, body, head="", scripts="", image=None):
    nav = "".join(f'<a href="{h}"{" aria-current=page" if (h == "/" and path == "/") or (h != "/" and path.startswith(h)) else ""}>{t}</a>' for h, t in NAV)
    canon = f'<link rel="canonical" href="{base_url()}{path}">' if base_url() else ""
    full = title if title.startswith("Projotirock") else f"{title} | Projotirock"
    return f"""<!doctype html>
<html lang="fr"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(full)}</title><meta name="description" content="{esc(desc)}">
<meta property="og:title" content="{esc(full)}"><meta property="og:description" content="{esc(desc)}"><meta property="og:type" content="website">
<meta property="og:image" content="{esc(image[0]) if image else base_url() + "/assets/og-image.jpg"}"><meta property="og:image:width" content="{image[1] if image else 1200}"><meta property="og:image:height" content="{image[2] if image else 630}"><meta property="og:image:alt" content="{esc(image[3]) if image else "Projotirock, la carte de la scène rock, metal et punk"}"><meta name="twitter:card" content="summary_large_image">
{canon}
<link rel="icon" href="/assets/favicon-48.png" type="image/png" sizes="48x48"><link rel="apple-touch-icon" href="/assets/apple-touch-icon.png">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Anton&family=Archivo:wght@400;500;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/assets/style.css">
{head}
</head><body>
<header class="top"><div class="wrap">
<a class="logo" href="/"><img src="/assets/logo-96.png" alt="" width="46" height="46"><span>PROJOTI<em>R</em>OCK</span></a>
<nav>{nav}</nav>
{reseaux_html("social top-social")}{soutien_html("soutien top-soutien")}
</div></header>
<div id="infos" class="infos" hidden></div>
<script>window.PJR={json.dumps({"annonces": ANNONCES, "chaine": CFG["url_chaine"].rstrip("/") + "/videos", "twitch": CFG.get("reseaux", {}).get("Twitch", "")}, ensure_ascii=False)};</script>
<script src="/assets/infos.js"></script>
<script src="/assets/bonus.js" defer></script>
<main>{body}</main>
<footer class="foot"><div class="wrap">
<p><b>Projotirock</b> : un coup de projo sur les groupes de rock, metal et punk de la scène française et francophone.</p>
<div class="footrow">{reseaux_html("social")}{soutien_html()}</div>
<p><a href="{esc(CFG['url_chaine'])}">La chaîne YouTube</a> · <a href="/a-propos/#proposer">Proposer un groupe</a> · <a href="/chiffres/">En chiffres</a> · <a href="/badge/">Badge pour les groupes</a> · <a href="/mentions-legales/">Mentions légales</a></p>
</div></footer>
<script src="/assets/video.js" defer></script>
{scripts}
{"" if path.startswith("/rapport") else GOAT}
</body></html>"""


def video_card(vid, titre, big=False):
    t = esc(titre)
    return (f'<div class="yt{" big" if big else ""}" data-id="{esc(vid)}" data-title="{t}">'
            f'<img src="https://i.ytimg.com/vi/{esc(vid)}/hqdefault.jpg" alt="" loading="lazy">'
            f'<button aria-label="Lire la vidéo : {t}"><svg viewBox="0 0 68 48"><path d="M66.5 7.7A8.5 8.5 0 0 0 60.5 1.7C55.2.3 34 .3 34 .3S12.8.3 7.5 1.7A8.5 8.5 0 0 0 1.5 7.7C.1 13 .1 24 .1 24s0 11 1.4 16.3a8.5 8.5 0 0 0 6 6C12.8 47.7 34 47.7 34 47.7s21.2 0 26.5-1.4a8.5 8.5 0 0 0 6-6C67.9 35 67.9 24 67.9 24s0-11-1.4-16.3z"/><path d="M45 24 27 14v20" fill="#fff"/></svg></button></div>')


def band_li(b):
    return (f'<li><a href="/groupes/{b["slug"]}/"><i class="f {FAMCLS[b["famille"]]}"></i><b>{esc(b["nom"])}</b>'
            f'<span>{esc(b["ville"] or "Ville à préciser")}{" · " + esc(b["genre"]) if b["genre"] else ""}</span></a></li>')


LINK_LABELS = {"Chaîne YouTube du groupe": "YouTube", "Instagram": "Instagram", "Facebook": "Facebook",
               "Bandcamp": "Bandcamp", "Spotify / Deezer": "Écouter", "Site officiel": "Site officiel"}


VERSION = time.strftime("%Y%m%d%H%M")


def write(path, html):
    p = DIST / path.strip("/") / "index.html" if not path.endswith(".html") else DIST / path.strip("/")
    p.parent.mkdir(parents=True, exist_ok=True)
    # Numéro de version sur les scripts et styles : les navigateurs prennent la nouvelle version à chaque build
    html = re.sub(r'(/assets/[\w./-]+\.(?:js|css))"', rf'\1?v={VERSION}"', html)
    p.write_text(html, encoding="utf-8")


# ---------- Génération ----------

def build():
    ANNONCES[:] = read_annonces()
    bands, autres = prepare()
    rss = read_rss()
    if DIST.exists():
        shutil.rmtree(DIST)
    shutil.copytree(ROOT / "assets", DIST / "assets")
    by_city = defaultdict(list)
    for b in bands:
        if b["ville"]:
            by_city[b["ville"]].append(b)
    city_slug = {c: slugify(c) for c in by_city}
    known = {v["id"] for b in bands for v in b["videos"]} | {col(a, "ID vidéo") for a in autres}
    nouveaux = [v for v in rss if v["id"] not in known and not re.search(r"festi|week.?end", v["titre"], re.I)]
    if nouveaux:
        RAPPORT.append("Vidéos récentes pas encore dans le tableur : " + " ; ".join(f'{v["titre"]} ({v["id"]})' for v in nouveaux))

    # Données de la carte
    data = [{"n": b["nom"], "s": b["slug"], "v": b["ville"], "g": b["genre"], "f": FAMCLS[b["famille"]],
             "la": round(b["geo"][0], 4), "lo": round(b["geo"][1], 4), **({"d": b["dep"][0]} if b["dep"] else {})}
            for b in sorted(bands, key=lambda b: b["rang"]) if b["geo"]]
    (DIST / "assets/groupes.json").write_text("[\n" + ",\n".join(json.dumps(d, ensure_ascii=False) for d in data) + "\n]", encoding="utf-8")

    nb_videos = sum(len(b["videos"]) for b in bands)
    recent = sorted(bands, key=lambda b: b["rang"])[:8]
    rss_titles = {v["id"]: v for v in rss}
    if rss:
        (DIST / "assets/rss.json").write_text(json.dumps(rss, ensure_ascii=False), encoding="utf-8")

    # Accueil
    chips = "".join(f'<button class="chip" data-f="{FAMCLS[f]}"><i class="f {FAMCLS[f]}"></i>{f}</button>' for f in FAMS)
    home = f"""
<section class="hero band home-hero"><div class="wrap">
<div><h1>La carte de la scène<br><span>rock, metal &amp; punk</span></h1>
<p class="lead">{len(bands)} groupes français et francophones présentés sur la chaîne Projotirock, placés sur la carte d'après leur ville d'origine.</p></div>
<div class="hero-side">
<dl class="figs"><div><dt>Groupes</dt><dd>{len(bands)}</dd></div><div><dt>Villes</dt><dd>{len(by_city)}</dd></div><div><dt>Départements</dt><dd>{len({b["dep"][0] for b in bands if b["dep"]})}</dd></div></dl>
<p class="hasard-row"><a class="hasard" href="/groupes/" data-hasard>🎲 Un groupe au hasard</a> <a class="chiffres-lien" href="/chiffres/">Projotirock en chiffres →</a></p>
<div class="follow"><span>Suivre Projotirock</span><div class="follow-row">{reseaux_html("social big")}{soutien_html("soutien big")}</div></div>
</div>
</div></section>
<section class="band mapzone"><div class="wrap mapgrid">
<div class="mapcol"><div id="map" aria-label="Carte des groupes"></div></div>
<aside class="panel">
<input id="q" type="search" placeholder="Groupe, ville ou genre…" autocomplete="off" aria-label="Rechercher">
<div class="chips" id="fams">{chips}</div>
<p class="hint">Clique sur un point pour une ville, ou sur un département pour toute sa scène. Pour zoomer : boutons + / −, ou Ctrl + molette.</p>
<div class="selhead"><h2 id="selT">Toute la scène</h2><button id="reset" hidden>Tout afficher</button></div>
<ol class="blist" id="list"><li class="muted">Chargement…</li></ol>
<button class="chip more" id="more" hidden>Afficher plus</button>
<div class="away" id="away"></div>
</aside></div></section>
<section class="band alt"><div class="wrap">
<h2 class="sec">Dernières découvertes</h2>
<div class="grid4">{''.join(f'<article class="card">{video_card(b["videos"][0]["id"], b["videos"][0]["titre"])}<a href="/groupes/{b["slug"]}/"><b>{esc(b["nom"])}</b><span>{esc(b["ville"])}{" · " + esc(rss_titles[b["videos"][0]["id"]]["date"][8:10] + "/" + rss_titles[b["videos"][0]["id"]]["date"][5:7] + "/" + rss_titles[b["videos"][0]["id"]]["date"][:4]) if b["videos"][0]["id"] in rss_titles else ""}</span></a></article>' for b in recent)}</div>
</div></section>"""
    head = ('<link rel="stylesheet" href="/assets/leaflet/leaflet.css">')
    scripts = ('<script src="/assets/leaflet/leaflet.js"></script>'
               '<script src="/assets/carte.js"></script>')
    write("/", page("/", "Projotirock · La carte de la scène rock, metal et punk française",
                    "La carte des groupes de rock, metal et punk français et francophones présentés sur la chaîne YouTube Projotirock.",
                    home, head, scripts))

    # Compilations Bandcamp (data/compilations.json) : morceaux reliés aux fiches des groupes
    compils = json.loads((ROOT / "data/compilations.json").read_text(encoding="utf-8")) if (ROOT / "data/compilations.json").exists() else []
    def cle(n):  # « Nurse's dead bodies » = « Nurses dead bodies », « Les Boulenvrac » = « Boulenvrac »
        return re.sub(r"^(les|the|la|le) ", "", norm(n)).replace(" ", "")
    par_nom = {cle(b["nom"]): b for b in bands}
    sur_compil = defaultdict(list)
    (DIST / "assets/compils").mkdir(parents=True, exist_ok=True)
    for c in compils:
        # Pochettes copiées sur le site (aucune requête vers Bandcamp avant le clic) ; sinon lien direct.
        for taille, suf in (("_16.jpg", ""), ("_7.jpg", "-160")):
            try:
                req = urllib.request.Request(c["pochette"].replace("_16.jpg", taille), headers={"User-Agent": "projotirock-site-builder"})
                with urllib.request.urlopen(req, timeout=20) as r:
                    (DIST / f'assets/compils/{c["slug"]}{suf}.jpg').write_bytes(r.read())
                c["img" + suf] = f'/assets/compils/{c["slug"]}{suf}.jpg'
            except Exception:
                c["img" + suf] = c["pochette"].replace("_16.jpg", taille)

        for m in c["morceaux"]:
            b = par_nom.get(cle(m["groupe"]))
            m["fiche"] = b["slug"] if b else ""
            if b:
                sur_compil[b["slug"]].append(c)
    print(f"Compilations : {len(compils)}, groupes reliés à une fiche : {sum(1 for c in compils for m in c['morceaux'] if m['fiche'])}/{sum(len(c['morceaux']) for c in compils)}")

    # Fiches groupes
    mini = miniatures([b["videos"][0]["id"] for b in bands if b["videos"]])
    for b in bands:
        near = [o for o in by_city.get(b["ville"], []) if o is not b][:12]
        liens = "".join(f'<a class="chip" href="{esc(u)}" rel="noopener">{LINK_LABELS[k]}</a>' for k, u in b["liens"].items() if u.startswith("http"))
        vids = "".join(video_card(v["id"], v["titre"], big=(i == 0)) + f'<p class="vt">{esc(v["titre"])}</p>' for i, v in enumerate(b["videos"]))
        statut = f'<span class="tag">{esc(b["statut"])}</span>' if b["statut"] not in ("", "Actif") else ""
        ville_html = f'<a href="/villes/{city_slug[b["ville"]]}/">{esc(b["ville"])}</a>' if b["ville"] else "Ville à préciser"
        body = f"""
<section class="band"><div class="wrap fiche">
<div class="fmain">{vids}</div>
<aside class="fside">
<p class="crumb"><a href="/groupes/">Groupes</a> / {f'<a href="/styles/{STYLE_SLUG[b["famille"]]}/">{esc(b["famille"])}</a>' if b["famille"] in STYLE_SLUG else esc(b["famille"])}{f' / <a href="/styles/{STYLE_SLUG[b["famille"]]}/{SOUS_SLUG[b["sous"]]}/">{esc(b["sous"])}</a>' if b.get("sous") else ""}</p>
<h1>{esc(b["nom"])}</h1>
<dl class="facts"><div><dt>Ville</dt><dd>{ville_html}</dd></div><div><dt>Genre</dt><dd><i class="f {FAMCLS[b["famille"]]}"></i>{esc(b["genre"] or b["famille"])}</dd></div></dl>
{statut}
{f'<div class="chips links">{liens}</div>' if liens else ''}
{"".join(f'<a class="oncompil" href="/compilations/#{c["slug"]}"><img src="{esc(c["img-160"])}" alt="" width="44" height="44" loading="lazy"><span>À écouter sur la<br><b>{esc(c["titre"])}</b></span></a>' for c in sur_compil.get(b["slug"], []))}
<details class="badge-box"><summary>Tu joues dans {esc(b["nom"])} ? Récupère ton badge</summary>
<p>Ajoute ce badge sur ton site ou ta page de liens : il renvoie vers cette fiche.</p>
<p class="badge-prev"><img src="/assets/badge-clair.svg" alt="Présenté sur Projotirock" width="220" height="64"> <img src="/assets/badge-sombre.svg" alt="Présenté sur Projotirock" width="220" height="64"></p>
<textarea readonly rows="3" aria-label="Code du badge">{esc(f'<a href="{base_url()}/groupes/{b["slug"]}/"><img src="{base_url()}/assets/badge-sombre.svg" alt="Présenté sur Projotirock" width="220" height="64"></a>')}</textarea>
<button type="button" class="chip copy">Copier le code</button> <a href="/badge/">Plus d'infos</a>
</details>
{f'<h2 class="sec small">Aussi à {esc(b["ville"])}</h2><ul class="blist">{"".join(band_li(o) for o in near)}</ul>' if near else ''}
</aside></div></section>"""
        desc = f'{b["nom"]}, groupe de {(b["genre"] or b["famille"]).lower()}{" de " + b["ville"] if b["ville"] else ""}, présenté sur Projotirock.'
        img = (*mini[b["videos"][0]["id"]], f'{b["nom"]} présenté sur la chaîne Projotirock') if b["videos"] else None
        write(f'/groupes/{b["slug"]}/', page(f'/groupes/{b["slug"]}/', f'{b["nom"]} ({b["ville"]})' if b["ville"] else b["nom"], desc, body, image=img))

    # Liste A-Z
    letters = defaultdict(list)
    for b in sorted(bands, key=lambda b: norm(b["nom"])):
        l = norm(b["nom"])[:1].upper()
        letters[l if l.isalpha() else "#"].append(b)
    order = sorted(letters, key=lambda l: (l == "#", l))
    az = "".join(f'<a href="#{l if l != "#" else "chiffres"}" data-l="{l}">{l if l != "#" else "0-9"}</a>' for l in order)
    body = f"""<section class="band"><div class="wrap">
<h1 class="ptitle">Tous les groupes <small>{len(bands)}</small></h1>
<p><a class="hasard" href="/groupes/" data-hasard>🎲 Un groupe au hasard</a></p>
<div class="azbar"><nav class="az" id="az">{az}</nav>
<input id="azq" type="search" placeholder="Chercher un groupe…" autocomplete="off" aria-label="Chercher un groupe"></div>
<p class="muted" id="azcount" aria-live="polite"></p>
{''.join(f'<section class="azsec" data-l="{l}"><h2 class="letter">{l if l != "#" else "0-9"}</h2><ul class="blist cols">{"".join(band_li(b) for b in letters[l])}</ul></section>' for l in order)}
</div></section>"""
    write("/groupes/", page("/groupes/", "Tous les groupes", "Tous les groupes de rock, metal et punk présentés sur Projotirock, de A à Z.", body,
                            scripts='<script src="/assets/groupes.js"></script>'))

    # Lieux de concert (lus avant les villes, qui les affichent)
    lieux, nogeo_l = [], []
    for r in read_csv("google_sheet_csv_lieux", "data/lieux.csv"):
        nom = col(r, "Lieu")
        if not nom:
            continue
        lat, lon, pays = col(r, "Latitude"), col(r, "Longitude"), col(r, "Pays") or "FR"
        ville, dpt = col(r, "Ville"), col(r, "Département")
        if lat and lon:
            g = (float(lat.replace(",", ".")), float(lon.replace(",", ".")))
        elif pays != "FR":
            g = geocode(ville)
        else:
            g = geocode_fest(ville, dpt) if (ville or dpt) else None
        if not g:
            nogeo_l.append(nom)
        if g and pays == "FR" and not dpt.isdigit():  # vide ou écrit en toutes lettres (« Seine Maritime »)
            d = departement(g[0], g[1])
            dpt = d[0] if d else ""
        site = col(r, "Site ou page Facebook")
        lieux.append({k: v for k, v in {
            "n": nom, "t": col(r, "Type") or "Autre", "v": ville, "d": dpt.zfill(2) if dpt.isdigit() else dpt,
            "a": col(r, "Adresse"), "z": col(r, "Taille"), "c": col(r, "Capacité"),
            "g": col(r, "Styles"), "x": col(r, "Description"), "s": col(r, "Statut") or "Actif",
            "u": site if site.startswith("http") else "",
            "la": round(g[0], 4) if g else None, "lo": round(g[1], 4) if g else None}.items() if v not in ("", None)})
    if nogeo_l:
        RAPPORT.append("Lieux impossibles à placer sur la carte (ville à préciser) : " + ", ".join(nogeo_l))
    lieux_by_city = defaultdict(list)
    for l in lieux:
        if l.get("v"):
            lieux_by_city[norm(l["v"])].append(l)

    def lieu_li(l):
        nm = f'<a href="{esc(l["u"])}" rel="noopener">{esc(l["n"])} ↗</a>' if l.get("u") else esc(l["n"])
        return f'<li class="fest"><div class="fcard"><span class="fn">{nm}</span><span class="fm">{esc(l["t"])}{" · " + esc(l["c"]) + " places" if l.get("c") else ""}{" · " + esc(l["g"]) if l.get("g") else ""}{" · " + esc(l["a"]) if l.get("a") else ""}</span>{"<span class=fx>" + esc(l["x"]) + "</span>" if l.get("x") else ""}</div></li>'

    # Villes
    cities_sorted = sorted(by_city.items(), key=lambda kv: (-len(kv[1]), norm(kv[0])))
    body = f"""<section class="band"><div class="wrap">
<h1 class="ptitle">Les villes <small>{len(by_city)}</small></h1>
<ul class="cities">{''.join(f'<li><a href="/villes/{city_slug[c]}/"><b>{esc(c)}</b><span>{len(bs)}</span></a></li>' for c, bs in cities_sorted)}</ul>
</div></section>"""
    write("/villes/", page("/villes/", "Les villes", "La scène rock, metal et punk ville par ville.", body))
    for c, bs in by_city.items():
        bs = sorted(bs, key=lambda b: b["rang"])
        body = f"""<section class="band"><div class="wrap">
<p class="crumb"><a href="/villes/">Villes</a></p>
<h1 class="ptitle">La scène de {esc(c)} <small>{len(bs)} groupe{"s" if len(bs) > 1 else ""}</small></h1>
<div class="grid4">{''.join(f'<article class="card">{video_card(b["videos"][0]["id"], b["videos"][0]["titre"])}<a href="/groupes/{b["slug"]}/"><b>{esc(b["nom"])}</b><span>{esc(b["genre"])}</span></a></article>' for b in bs)}</div>
{f'<h2 class="sec small">Où voir des concerts à {esc(c)}</h2><ul class="blist">{"".join(lieu_li(l) for l in lieux_by_city[norm(c)])}</ul>' if lieux_by_city.get(norm(c)) else ''}
</div></section>"""
        write(f"/villes/{city_slug[c]}/", page(f"/villes/{city_slug[c]}/", f"Groupes de rock, metal et punk de {c}",
                                                f"Les {len(bs)} groupes de {c} présentés sur Projotirock.", body))

    # Styles (une page par famille)
    sous_urls = []
    by_fam = defaultdict(list)
    for b in bands:
        if b["famille"] in STYLE_SLUG:
            by_fam[b["famille"]].append(b)
    def tile(url, nom, cls, n, gros=False):
        return f'<li{" class=\"main\"" if gros else ""}><a href="{url}"><b><i class="f {cls}"></i>{esc(nom)}</b><span>{n}</span></a></li>'
    GROUPES = [("Rock", "Rock", ["Rock français", "Stoner"]),
               ("Metal", "Metal", ["Doom", "Grunge"]),
               ("Punk", "Punk et hardcore", ["Hardcore"])]
    blocs = ""
    for f, titre_bloc, proches in GROUPES:
        if not by_fam.get(f): continue
        li = tile(f"/styles/{STYLE_SLUG[f]}/", f"Tout le {f.lower()}", FAMCLS[f], len(by_fam[f]), True)
        li += "".join(tile(f"/styles/{STYLE_SLUG[f]}/{sl}/", n, FAMCLS[f], sum(1 for b in by_fam[f] if b.get("sous") == n))
                      for n, sl, _, _ in SOUS.get(f, []) if any(b.get("sous") == n for b in by_fam[f]))
        li += "".join(tile(f"/styles/{STYLE_SLUG[o]}/", o, FAMCLS[o], len(by_fam[o])) for o in proches if by_fam.get(o))
        total = len(by_fam[f]) + sum(len(by_fam.get(o, [])) for o in proches)
        blocs += f'<h2 class="sec famh">{esc(titre_bloc)} <small>{total} groupes</small></h2><ul class="cities styles">{li}</ul>'
    body = f"""<section class="band"><div class="wrap">
<h1 class="ptitle">Les styles <small>{len(bands)} groupes</small></h1>
<p class="lead">Chaque groupe est rangé d'après le genre annoncé dans sa vidéo : trois grandes familles, puis les sous-styles.</p>
{blocs}
</div></section>"""
    write("/styles/", page("/styles/", "Les styles", "Les groupes de rock, rock français, metal, punk, hardcore, stoner, doom et grunge, style par style.", body))
    def sous_html(f, bs):
        if f not in SOUS: return ""
        cnt = Counter(b["sous"] for b in bs if b.get("sous"))
        reste = len(bs) - sum(cnt.values())
        li = "".join(f'<li><a href="/styles/{STYLE_SLUG[f]}/{slug}/"><b>{esc(nom)}</b><span>{cnt[nom]}</span></a></li>' for nom, slug, _, _ in SOUS[f] if cnt[nom])
        li += "".join(f'<li><a href="/styles/{STYLE_SLUG[o]}/"><b><i class="f {FAMCLS[o]}"></i>{esc(o)}</b><span>{len(by_fam[o])}</span></a></li>' for o in dict((g[0], g[2]) for g in GROUPES).get(f, []) if by_fam.get(o))
        return (f'<h2 class="sec small">Par sous-style</h2><ul class="cities styles">{li}</ul>'
                + (f'<p class="muted">{reste} groupe{"s" if reste > 1 else ""} annoncé{"s" if reste > 1 else ""} simplement « {esc(STYLE_TXT[f][0])} » ne sont rangés dans aucun sous-style.</p>' if reste else ""))

    for f, subs in SOUS.items():
        fb = sorted(by_fam.get(f, []), key=lambda b: b["rang"])
        present = [(n, sl) for n, sl, _, _ in subs if any(b.get("sous") == n for b in fb)]
        for nom, slug in present:
            bs = [b for b in fb if b.get("sous") == nom]
            url = f"/styles/{STYLE_SLUG[f]}/{slug}/"
            titre = f"{nom} : les groupes français et francophones"
            autres = " · ".join(f'<a href="/styles/{STYLE_SLUG[f]}/{sl}/">{esc(n)}</a>' for n, sl in present if n != nom)
            cs = Counter(b["ville"] for b in bs if b["ville"])
            top = "".join(f'<li><a href="/villes/{city_slug[c]}/"><b>{esc(c)}</b><span>{n}</span></a></li>' for c, n in cs.most_common(12))
            body = f"""<section class="band"><div class="wrap">
<p class="crumb"><a href="/styles/">Styles</a> / <a href="/styles/{STYLE_SLUG[f]}/">{esc(f)}</a></p>
<h1 class="ptitle">{esc(nom)} <small>{len(bs)} groupe{"s" if len(bs) > 1 else ""}</small></h1>
<p class="lead">{esc(SOUS_TXT[nom])} Les groupes de la scène française et francophone présentés sur la chaîne Projotirock.</p>
<h2 class="sec small">Les dernières découvertes</h2>
<div class="grid4">{''.join(f'<article class="card">{video_card(b["videos"][0]["id"], b["videos"][0]["titre"])}<a href="/groupes/{b["slug"]}/"><b>{esc(b["nom"])}</b><span>{esc(b["ville"])}{" · " + esc(b["genre"]) if b["genre"] else ""}</span></a></article>' for b in bs[:8])}</div>
{f'<h2 class="sec small">Les villes</h2><ul class="cities">{top}</ul>' if top else ''}
<h2 class="sec small">Tous les groupes</h2>
<ul class="blist cols">{''.join(band_li(b) for b in sorted(bs, key=lambda b: norm(b["nom"])))}</ul>
<p class="muted">Autres sous-styles du {esc(f.lower())} : {autres}</p>
</div></section>"""
            write(url, page(url, titre, f"{len(bs)} groupes ({nom.lower()}) de la scène française et francophone, avec leurs vidéos et leur ville, présentés sur Projotirock.", body))
            sous_urls.append(url)

    for f, bs in by_fam.items():
        bs = sorted(bs, key=lambda b: b["rang"])
        nom, intro = STYLE_TXT[f]
        titre = f"Groupes de {nom}" + ("" if nom.endswith("français") else " français")
        cs = Counter(b["ville"] for b in bs if b["ville"])
        top = "".join(f'<li><a href="/villes/{city_slug[c]}/"><b>{esc(c)}</b><span>{n}</span></a></li>' for c, n in cs.most_common(12))
        autres = " · ".join(f'<a href="/styles/{STYLE_SLUG[o]}/">{esc(o)}</a>' for o in FAMS if o != f and by_fam[o])
        body = f"""<section class="band"><div class="wrap">
<p class="crumb"><a href="/styles/">Styles</a></p>
<h1 class="ptitle">{esc(titre)} <small>{len(bs)} groupe{"s" if len(bs) > 1 else ""}</small></h1>
<p class="lead">{esc(intro)}</p>
<p><a class="btn" href="/?style={FAMCLS[f]}">Voir sur la carte</a></p>
{sous_html(f, bs)}
<h2 class="sec small">Les dernières découvertes</h2>
<div class="grid4">{''.join(f'<article class="card">{video_card(b["videos"][0]["id"], b["videos"][0]["titre"])}<a href="/groupes/{b["slug"]}/"><b>{esc(b["nom"])}</b><span>{esc(b["ville"])}{" · " + esc(b["genre"]) if b["genre"] else ""}</span></a></article>' for b in bs[:8])}</div>
{f'<h2 class="sec small">Les villes du {esc(nom)}</h2><ul class="cities">{top}</ul>' if top else ''}
<h2 class="sec small">Tous les groupes de {esc(nom)}</h2>
<ul class="blist cols">{''.join(band_li(b) for b in sorted(bs, key=lambda b: norm(b["nom"])))}</ul>
<p class="muted">Autres styles : {autres}</p>
</div></section>"""
        write(f"/styles/{STYLE_SLUG[f]}/", page(f"/styles/{STYLE_SLUG[f]}/", titre,
                                                 f"{len(bs)} groupes de {nom} français et francophones, avec leurs vidéos et leur ville, présentés sur Projotirock.", body))

    (DIST / "styles/punk-hardcore").mkdir(parents=True, exist_ok=True)
    (DIST / "styles/punk-hardcore/index.html").write_text('<!doctype html><meta charset="utf-8"><meta name="robots" content="noindex">'
        '<link rel="canonical" href="/styles/punk/"><meta http-equiv="refresh" content="0; url=/styles/punk/"><a href="/styles/punk/">Punk</a>', encoding="utf-8")

    # Festivals
    fests, nogeo_f = [], []
    today = date.today().isoformat()
    for r in read_csv("google_sheet_csv_festivals", "data/festivals.csv"):
        nom = col(r, "Festival")
        if not nom:
            continue
        g = geocode_fest(col(r, "Ville"), col(r, "Département"))
        if not g:
            nogeo_f.append(nom)
        prochaine = iso_date(col(r, "Prochaine édition"))
        prochaine = prochaine if prochaine >= today else ""
        site = col(r, "Site ou page Facebook")
        statut = col(r, "Statut") or "À vérifier"
        fests.append({k: v for k, v in {
            "n": nom, "v": col(r, "Ville"), "d": col(r, "Département").zfill(2) if col(r, "Département").isdigit() else col(r, "Département"),
            "m": col(r, "Mois habituel").lower(), "p": prochaine, "l": iso_date(col(r, "Dernière édition vue")), "y": col(r, "Années vues"),
            "s": statut, "st": col(r, "Styles"), "u": site if site.startswith("http") else "",
            "la": round(g[0], 4) if g else None, "lo": round(g[1], 4) if g else None}.items() if v not in ("", None)})
    if nogeo_f:
        RAPPORT.append("Festivals impossibles à placer sur la carte (ville ou département à préciser) : " + ", ".join(nogeo_f))
    (DIST / "assets/festivals.json").write_text("[\n" + ",\n".join(json.dumps(f, ensure_ascii=False) for f in fests) + "\n]", encoding="utf-8")
    actifs = sum(1 for f in fests if f["s"] == "Actif")
    months = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
    mchips = "".join(f'<button class="chip" data-m="{m}">{m.capitalize()}</button>' for m in months)
    body = f"""
<section class="hero band"><div class="wrap">
<div><h1>Les festivals<br><span>rock, metal &amp; punk</span></h1>
<p class="lead">L'annuaire des festivals repérés chaque semaine pour la chaîne, avec leur période habituelle. Clique sur un département pour voir ses festivals.</p></div>
<dl class="figs"><div><dt>Festivals actifs</dt><dd>{actifs}</dd></div><div><dt>Au total</dt><dd>{len(fests)}</dd></div></dl>
</div></section>
<section class="band mapzone"><div class="wrap mapgrid">
<div class="mapcol"><div id="map" aria-label="Carte des festivals"></div></div>
<aside class="panel">
<input id="q" type="search" placeholder="Festival, ville ou style…" autocomplete="off" aria-label="Rechercher">
<div class="chips" id="stat"><button class="chip" data-s="Actif" aria-pressed="true">Actifs</button><button class="chip" data-s="" aria-pressed="false">Tous, y compris à vérifier</button></div>
<div class="chips small" id="months">{mchips}</div>
<div class="selhead"><h2 id="selT">Tous les festivals</h2><button id="reset" hidden>Tout afficher</button></div>
<ol class="blist" id="list"><li class="muted">Chargement…</li></ol>
<button class="chip more" id="more" hidden>Afficher plus</button>
<p class="hint">« Actif » : festival vu en 2025 ou 2026. Une info manque ou a changé ? Signale-le via la page À propos.</p>
</aside></div></section>"""
    write("/festivals/", page("/festivals/", "Festivals rock, metal et punk en France",
                              f"L'annuaire de {len(fests)} festivals rock, metal et punk en France, par département et par mois.",
                              body, '<link rel="stylesheet" href="/assets/leaflet/leaflet.css">',
                              '<script src="/assets/leaflet/leaflet.js"></script><script src="/assets/basemap.js"></script><script src="/assets/festivals.js"></script>'))

    # Page Lieux
    (DIST / "assets/lieux.json").write_text("[\n" + ",\n".join(json.dumps(l, ensure_ascii=False) for l in lieux) + "\n]", encoding="utf-8")
    types = [t for t, _ in Counter(l["t"] for l in lieux).most_common()]
    tcls = lambda t: "rock" if t == "Salle de concert" else ("punk" if t == "Bar" else "metal")
    tchips = "".join(f'<button class="chip" data-t="{esc(t)}"><i class="f {tcls(t)}"></i>{esc(t)}</button>' for t in types)
    body = f"""
<section class="hero band"><div class="wrap">
<div><h1>Où voir<br><span>des concerts</span></h1>
<p class="lead">Salles, bars et associations qui accueillent la scène rock, metal et punk. Clique sur un département pour voir ses lieux.</p></div>
<dl class="figs"><div><dt>Lieux</dt><dd>{len(lieux)}</dd></div><div><dt>Départements</dt><dd>{len({l["d"] for l in lieux if l.get("d")})}</dd></div></dl>
</div></section>
<section class="band mapzone"><div class="wrap mapgrid">
<div class="mapcol"><div id="map" aria-label="Carte des lieux de concert"></div></div>
<aside class="panel">
<input id="q" type="search" placeholder="Lieu ou ville…" autocomplete="off" aria-label="Rechercher">
<div class="chips" id="types">{tchips}</div>
<div class="selhead"><h2 id="selT">Tous les lieux</h2><button id="reset" hidden>Tout afficher</button></div>
<ol class="blist" id="list"><li class="muted">Chargement…</li></ol>
<button class="chip more" id="more" hidden>Afficher plus</button>
<p class="hint">Tu connais un lieu qui programme du rock, du metal ou du punk ? Signale-le via la page À propos.</p>
</aside></div></section>"""
    write("/lieux/", page("/lieux/", "Lieux de concert rock, metal et punk", f"{len(lieux)} salles, bars et associations qui programment du rock, du metal et du punk.",
                          body, '<link rel="stylesheet" href="/assets/leaflet/leaflet.css">',
                          '<script src="/assets/leaflet/leaflet.js"></script><script src="/assets/basemap.js"></script><script src="/assets/lieux.js"></script>'))

    # Compilations
    def mmss(t):
        return f"{t // 60}:{t % 60:02d}"
    def compil_html(c):
        tot = sum(m["duree"] for m in c["morceaux"])
        a, mo, j = c["sortie"].split("-")
        def piste(m):
            return (f'https://bandcamp.com/EmbeddedPlayer/album={c["album_id"]}/size=small/bgcol=ffffff/linkcol=d42a1f/'
                    f'track={m["track_id"]}/transparent=true/')
        rows = "".join(
            f'<li><button class="tp" type="button" data-src="{esc(piste(m))}" aria-label="Écouter {esc(m["groupe"])} – {esc(m["titre"])}">▶</button>'
            f'<span class="n">{i}</span><span class="g">{esc(m["groupe"])}</span>'
            f'<span class="t">{esc(m["titre"])}</span><span class="d">{mmss(m["duree"])}</span>'
            + (f'<a class="fi" href="/groupes/{m["fiche"]}/" title="Voir la fiche et la vidéo de {esc(m["groupe"])}">fiche</a>' if m["fiche"] else '<span class="fi"></span>')
            + '</li>'
            for i, m in enumerate(c["morceaux"], 1))
        h = 120
        player = (f'https://bandcamp.com/EmbeddedPlayer/album={c["album_id"]}/size=large/bgcol=ffffff/linkcol=d42a1f/'
                  f'artwork=none/tracklist=false/transparent=true/')
        return f"""<article class="compil" id="{c["slug"]}">
<div class="cv">
<div class="cover"><img src="{esc(c["img"])}" alt="Pochette de la {esc(c["titre"])}" width="700" height="700" loading="lazy"></div>
<button class="btn bc-play" data-src="{esc(player)}" data-h="{h}">▶ Écouter toute la compil</button>
<a class="btn alt" href="{esc(c["bandcamp"])}" target="_blank" rel="noopener">Télécharger à prix libre</a>
</div>
<div class="ci">
<p class="kick"><i class="f {FAMCLS.get(c["style"], "autre")}"></i>{esc(c["style"])} · sortie le {j}/{mo}/{a}</p>
<h2>{esc(c["titre"])}</h2>
<p class="stats"><b>{len(c["morceaux"])}</b> groupes · <b>{tot // 3600 and f"{tot // 3600} h " or ""}{tot % 3600 // 60} min</b> de musique</p>
{f'<p class="muted">{esc(c["note"])}</p>' if c["note"] else ""}
<div class="bc-zone"></div>
<ol class="tracks">{rows}</ol>
</div></article>"""
    nb_g = sum(len(c["morceaux"]) for c in compils)
    body = f"""<section class="band"><div class="wrap">
<div class="compintro"><div>
<h1 class="ptitle">Les compils Projotirock <small>{len(compils)}</small></h1>
<p class="lead">{nb_g} groupes de la scène française réunis sur {len(compils)} compilations, à écouter ici ou à télécharger <b>à prix libre</b> sur Bandcamp : tu donnes ce que tu veux, même rien. Choisis une compil ci-dessous, puis lance-la en entier ou morceau par morceau avec ▶. La vidéo de chaque groupe est sur sa « fiche ».</p>
</div>
{f"""<aside class="next-compil">
<span class="tampon">En projet</span>
<p class="nc-kick">Compil n°{len(compils) + 1}</p>
<h2>C'est toi qui choisis les groupes</h2>
<p>La prochaine compil Projotirock se prépare en direct&nbsp;: <b>chaque mercredi de 18h à 19h30 sur Twitch</b>, viens écouter les candidats et vote pour les groupes que tu veux retrouver dessus.</p>
<p class="nc-next" data-twitch-next>Rendez-vous mercredi de 18h à 19h30</p>
<a class="nc-btn" href="{esc(CFG["reseaux"]["Twitch"])}" target="_blank" rel="noopener">{ICONE_TW} Rejoindre le live sur Twitch</a>
</aside>""" if CFG.get("reseaux", {}).get("Twitch") else ""}
</div>
<nav class="compnav">{"".join(f'<a href="#{c["slug"]}"><img src="{esc(c["img-160"])}" alt="" width="160" height="160" loading="lazy"><span>{esc(c["style"])}</span></a>' for c in compils)}</nav>
{"".join(compil_html(c) for c in compils)}
<aside class="compil-cta">
<h2>Soutenir la scène</h2>
<p>Ces compils sont gratuites, mais chaque euro donné sur Bandcamp ou sur Tipeee aide à en préparer de nouvelles. Le meilleur soutien reste d'aller écouter les groupes, de les suivre et d'acheter leurs disques ou leur merch en concert.</p>
<p>{soutien_html("btn soutien-btn", "Soutenir Projotirock sur Tipeee")}</p>
<p>Pour ne pas rater la prochaine compil :</p>{reseaux_html("social big")}
<p><a class="btn" href="https://projotirock.bandcamp.com/follow_me" target="_blank" rel="noopener">Suivre Projotirock sur Bandcamp</a></p>
</aside>
</div></section>"""
    if compils:
        write("/compilations/", page("/compilations/", "Les compilations Projotirock",
              f"{len(compils)} compilations rock, metal et punk de la scène française, {nb_g} groupes à écouter et télécharger à prix libre.",
              body, scripts='<script src="/assets/compils.js"></script>',
              image=(f'{base_url()}{compils[0]["img"]}' if compils[0]["img"].startswith("/") else compils[0]["img"], 700, 700, f'Pochette de la {compils[0]["titre"]}')))

    # À propos
    form = CFG.get("formulaire_proposer_groupe", "").strip()
    propose = (f'<p><a class="btn" href="{esc(form)}" rel="noopener">Proposer un groupe</a></p>' if form else
               f'<p>Écris-moi en commentaire ou en message sur <a href="{esc(CFG["url_chaine"])}">la chaîne YouTube</a>.</p>')
    body = f"""<section class="band"><div class="wrap prose">
<img class="biglogo" src="/assets/logo-320.webp" alt="Logo Projotirock : metal, rock, punk · groupes, festivals, médias" width="320" height="320">
<h1 class="ptitle">À propos</h1>
<p class="lead">Projotirock, c'est un coup de projo sur des groupes de rock français qui n'ont pas pignon sur rue.</p>
<p>Depuis des années, la chaîne présente des groupes de la scène française et francophone : rock, metal, punk, stoner, et tout ce qui fait du bruit entre les deux. Ce site rassemble toutes ces vidéos sur une carte pour découvrir la scène près de chez soi.</p>
<h2 id="suivre">Suivre Projotirock</h2>
{reseaux_html("social big")}
<h2 id="soutenir">Soutenir Projotirock</h2>
<p>La chaîne, les compils et ce site sont gratuits et sans publicité. Si tu veux donner un coup de main pour que l'aventure continue, tu peux soutenir Projotirock sur Tipeee, ponctuellement ou chaque mois, du montant que tu veux. Merci !</p>
<p>{soutien_html("btn soutien-btn", "Soutenir sur Tipeee")}</p>
<h2 id="proposer">Proposer un groupe</h2>
<p>Ton groupe, ou un groupe que tu aimes, mérite un coup de projo ?</p>
{propose}
<h2>Une erreur sur une fiche ?</h2>
<p>Ville, genre ou lien à corriger, groupe séparé : signale-le de la même façon et la fiche sera mise à jour.</p>
</div></section>"""
    write("/a-propos/", page("/a-propos/", "À propos", "Projotirock présente les groupes de la scène rock, metal et punk française et francophone.", body))

    # Mentions légales
    ed = esc(CFG.get("editeur_nom") or "à compléter dans config.json")
    ct = esc(CFG.get("editeur_contact") or "à compléter dans config.json")
    body = f"""<section class="band"><div class="wrap prose">
<h1 class="ptitle">Mentions légales</h1>
<h2>Éditeur</h2><p>{ed}<br>Contact : {ct}</p>
<h2>Hébergement</h2><p>{esc(CFG["hebergeur"])}</p>
<h2>Vidéos et cookies</h2><p>Les vidéos sont hébergées par YouTube. Elles ne sont chargées qu'au clic, en mode « confidentialité renforcée » (youtube-nocookie.com) : aucun cookie YouTube n'est déposé tant que tu ne lances pas une vidéo. De même, le lecteur Bandcamp de la page Compils ne se charge que lorsque tu cliques sur « Écouter ici ». Le site lui-même ne dépose aucun cookie.</p>
<h2>Mesure d'audience</h2><p>Le site compte ses visites avec <a href="https://www.goatcounter.com/" rel="noopener">GoatCounter</a>, un outil libre et respectueux de la vie privée : aucun cookie, aucun suivi d'une page ou d'un site à l'autre, aucune donnée personnelle conservée. Seules des statistiques anonymes sont enregistrées (pages vues, site de provenance, pays, type d'appareil). Elles servent uniquement à savoir quelles pages intéressent les visiteurs.</p>
<h2>Fond de carte</h2><p>Contours des départements : IGN / INSEE, Licence Ouverte (via france-geojson). Pays : Natural Earth, domaine public.</p>
<h2>Droits</h2><p>Les noms, visuels et musiques des groupes appartiennent à leurs auteurs. Un groupe qui souhaite modifier ou retirer sa fiche peut le demander via la page <a href="/a-propos/">À propos</a>.</p>
</div></section>"""
    write("/mentions-legales/", page("/mentions-legales/", "Mentions légales", "Mentions légales du site Projotirock.", body))

    # Rapport (non indexé)
    items = "".join(f"<li>{esc(r)}</li>" for r in RAPPORT) or "<li>Rien à signaler.</li>"
    write("/rapport/", page("/rapport/", "Rapport de mise à jour", "Rapport interne.",
                            f'<section class="band"><div class="wrap prose"><h1 class="ptitle">Rapport de mise à jour</h1><p>Généré le {date.today():%d/%m/%Y}.</p><ul>{items}</ul></div></section>',
                            '<meta name="robots" content="noindex">'))

    # Projotirock en chiffres
    def barres(rows, total=None, lien=None, label="groupes"):
        mx = max((n for _, n in rows), default=1) or 1
        out = []
        for nom, n in rows:
            pct = n / mx * 100
            pc = n / total * 100 if total else 0
            part = (f" · {round(pc)} %" if pc >= 1 else " · <1 %") if total else ""
            txt = f'<a href="{lien(nom)}">{esc(nom)}</a>' if lien and lien(nom) else esc(nom)
            out.append(f'<li title="{esc(nom)} : {n} {label}{part}"><span class="bl">{txt}</span>'
                       f'<span class="bt"><span class="bf" style="width:{pct:.1f}%"></span></span><span class="bv">{n}{part}</span></li>')
        return f'<ol class="bars">{"".join(out)}</ol>'
    fam_c = Counter(b["famille"] for b in bands if b["famille"] != "Non précisé")
    sous_c = Counter((b["famille"], b["sous"]) for b in bands if b.get("sous"))
    ville_c = Counter(b["ville"] for b in bands if b["ville"])
    dep_c = Counter(b["dep"] for b in bands if b["dep"])
    reg_c = Counter(REGION_DE.get(b["dep"][0], "Autre") for b in bands if b["dep"])
    hors = sum(1 for b in bands if b["geo"] and not b["dep"])
    if hors:
        reg_c["Hors de France"] = hors
    nb_vid = sum(len(b["videos"]) for b in bands) + len(autres)
    nb_c = sum(len(c["morceaux"]) for c in compils)
    fig = lambda n, t: f'<div><dt>{t}</dt><dd>{n}</dd></div>'
    top_reg = reg_c.most_common(1)[0] if reg_c else ("", 0)
    top_ville = ville_c.most_common(1)[0] if ville_c else ("", 0)
    body = f"""<section class="band"><div class="wrap">
<h1 class="ptitle">Projotirock en chiffres</h1>
<p class="lead">Tout ce que la chaîne a mis en lumière depuis ses débuts, calculé chaque jour à partir de la liste des groupes.</p>
<dl class="figs bigfigs">{fig(len(bands), "groupes présentés")}{fig(nb_vid, "vidéos")}{fig(len(by_city), "villes")}{fig(len(dep_c and {d[0] for d in dep_c}), "départements")}{fig(len(compils), "compils")}{fig(len(lieux), "lieux de concert")}{fig(len(fests), "festivals")}</dl>
<div class="facts-fun">
<p>🏆 La région la plus représentée : <b>{esc(top_reg[0])}</b>, avec {top_reg[1]} groupes.</p>
<p>🏙️ La ville qui a le plus de groupes sur la chaîne : <b><a href="/villes/{city_slug.get(top_ville[0], "")}/">{esc(top_ville[0])}</a></b> ({top_ville[1]} groupes).</p>
<p>🎧 {nb_c} groupes ont un morceau sur une <a href="/compilations/">compil Projotirock</a>.</p>
{f'<p>🌍 {hors} groupes viennent d’en dehors de la France.</p>' if hors else ''}
</div>
<div class="statgrid">
<section><h2 class="sec small">Par style</h2>{barres(fam_c.most_common(), len(bands), lambda n: f"/styles/{STYLE_SLUG[n]}/" if n in STYLE_SLUG else "")}</section>
<section><h2 class="sec small">Les 10 sous-styles les plus présents</h2>{barres([(n, k) for (f, n), k in sous_c.most_common(10)], None, None)}</section>
<section><h2 class="sec small">Par région</h2>{barres(reg_c.most_common(), len(bands))}</section>
<section><h2 class="sec small">Les 10 villes les plus représentées</h2>{barres(ville_c.most_common(10), None, lambda n: f"/villes/{city_slug[n]}/" if n in city_slug else "")}</section>
<section><h2 class="sec small">Les 10 départements les plus représentés</h2>{barres([(f"{n} ({c})", k) for (c, n), k in dep_c.most_common(10)])}</section>
</div>
<p class="hint">Chiffres mis à jour automatiquement chaque jour. Les styles et les villes sont ceux indiqués dans les vidéos ; un groupe compte une seule fois.</p>
<p><a class="hasard" href="/groupes/" data-hasard>🎲 Découvrir un groupe au hasard</a></p>
</div></section>"""
    write("/chiffres/", page("/chiffres/", "Projotirock en chiffres", f"{len(bands)} groupes, {len(by_city)} villes, {nb_vid} vidéos : la scène rock, metal et punk présentée sur Projotirock, en chiffres.", body))

    # Badge pour les groupes
    code = f'<a href="{base_url()}/groupes/NOM-DU-GROUPE/"><img src="{base_url()}/assets/badge-sombre.svg" alt="Présenté sur Projotirock" width="220" height="64"></a>'
    body = f"""<section class="band"><div class="wrap prose">
<h1 class="ptitle">Le badge Projotirock</h1>
<p class="lead">Ton groupe a été présenté sur la chaîne ? Affiche-le fièrement sur ton site, ton Linktree ou ta page Bandcamp.</p>
<div class="badge-prev big"><img src="/assets/badge-sombre.svg" alt="Présenté sur Projotirock (version sombre)" width="330" height="96"><img src="/assets/badge-clair.svg" alt="Présenté sur Projotirock (version claire)" width="330" height="96"></div>
<h2>Comment faire</h2>
<ol><li>Va sur la fiche de ton groupe (<a href="/groupes/">liste des groupes</a>).</li>
<li>En bas à droite, ouvre « Tu joues dans … ? Récupère ton badge » et clique sur <b>Copier le code</b>.</li>
<li>Colle ce code dans ton site, là où tu veux voir le badge. Il renvoie directement vers ta fiche.</li></ol>
<p>Le code ressemble à ceci (version sombre ; remplace <code>badge-sombre</code> par <code>badge-clair</code> pour un fond foncé) :</p>
<textarea readonly rows="3" aria-label="Exemple de code">{esc(code)}</textarea>
<p>Sur un réseau social qui n'accepte pas le code, tu peux simplement enregistrer l'image du badge et mettre le lien de ta fiche à côté.</p>
</div></section>"""
    write("/badge/", page("/badge/", "Le badge Projotirock pour les groupes", "Le badge « Présenté sur Projotirock » à mettre sur le site de ton groupe.", body))

    # 404, sitemap, robots, CNAME
    (DIST / "404.html").write_text(page("/404", "Page introuvable", "Page introuvable.",
        '<section class="band"><div class="wrap prose"><h1 class="ptitle">Larsen !</h1><p class="lead">Cette page n\'existe pas, ou plus.</p><p><a class="btn" href="/">Retour à la carte</a></p></div></section>'), encoding="utf-8")
    if base_url():
        urls = ["/", "/groupes/", "/styles/"] + [f"/styles/{v}/" for v in STYLE_SLUG.values()] + sous_urls + ["/villes/", "/festivals/", "/lieux/", "/compilations/", "/chiffres/", "/badge/", "/a-propos/"] + [f'/groupes/{b["slug"]}/' for b in bands] + [f"/villes/{s}/" for s in city_slug.values()]
        (DIST / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                          + "\n".join(f"<url><loc>{base_url()}{u}</loc></url>" for u in urls) + "\n</urlset>\n", encoding="utf-8")
        (DIST / "robots.txt").write_text(f"User-agent: *\nDisallow: /rapport/\nSitemap: {base_url()}/sitemap.xml\n", encoding="utf-8")
        (DIST / "CNAME").write_text(CFG["domaine"].strip() + "\n", encoding="utf-8")
    # Fichiers à placer tels quels à la racine du site (validation Google Search Console, etc.)
    for f in (ROOT / "racine").glob("*"):
        if f.is_file():
            shutil.copy(f, DIST / f.name)
    nl = Counter(k for b in bands for k, u in b["liens"].items() if u.startswith("http"))
    print("Liens remplis : " + (", ".join(f"{LINK_LABELS[k]} {n}" for k, n in nl.items()) or "aucun"))
    print("Groupes avec liens : " + " | ".join(f'{b["nom"]} [{", ".join(LINK_LABELS[k] for k, u in b["liens"].items() if u.startswith("http"))}]'
                                               for b in sorted(bands, key=lambda b: b["rang"]) if any(u.startswith("http") for u in b["liens"].values())))
    print(f"OK : {len(bands)} groupes, {len(by_city)} villes, {len(rss)} vidéos RSS.")
    for r in RAPPORT:
        print(" -", r[:300])


if __name__ == "__main__":
    build()
