#!/usr/bin/env python3
"""Builds lineups.json: a city's cable channel numbers, as a template Veyra's Lineup starts from.

    python3 -I scripts/build-lineup.py <rows.json> --key us-spectrum-la --country US \
        --city "Los Angeles" --source "<lineup name and id>" --source-date yyyy-mm-dd

<rows.json> is a list of {"num", "call", "title"} rows: a cable lineup's channel numbers, call
signs and channel names, read from a public channel listing (facts only; no listing text or
layout is kept). names.json (this repository) supplies each channel's iptv-org id: its guide code.

Each slot holds the number, a plain name, and what finds the channel in a provider's list: iptv-org
ids, a call sign (local stations), a sub-channel number, other names, the channel's language and,
for networks with East and West feeds, which feed the city gets. Only one lineup exists for now
(Spectrum Los Angeles); running the script again with the same key replaces it.

Two fields are only for the Android TV app; the Mac app ignores them:
- "key": the slot's permanent name, which that app stores its owner's edits under. It starts as the
  key the Mac app works out by itself (`first_key`) and never changes afterwards, whatever happens to
  the slot's number, name or id. scripts/lineup-keys.json remembers every key ever given and the
  station it stands for, dropped slots included. The script stops when a slot fits two of them, two
  slots fit one, or a new station would get a key that is already another's.
- "more": the other US names names.json has for the slot's id, unless two US channels share the name.

Left out: On Demand, Music Choice, pay-per-view, the sports packages' game channels, adult,
government and community access, the cable company's own slots, the international add-on tier
(1400-1699, a paid add-on), and a channel's repeats (it keeps its lowest number).
"""
import argparse
import datetime
import json
import os
import re
import sys
import unicodedata

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")

EXCLUDE = re.compile(
    r"on ?demand|^MC - |Music Choice|^In Demand|MLB Extra Innings|NBA League Pass|NHL Center Ice|"
    r"MLS Direct Kick|Government Access|Community Channel|P\.E\.G\.|Local Programming|Penthouse|Playboy|"
    r"Hustler|ESPN College Extra|SEC Network Alternate|MLB Network Strike Zone|"
    r"Stadium College Sports|NFL RedZone", re.I)
INTERNATIONAL = range(1400, 1700)

SPANISH = re.compile(
    r"Univision|UniMás|Unimas|Galavision|Telemundo|TeleXitos|Estrella|Azteca|Canal|Español|Espanol|"
    r"Deportes|TUDN|Cinelatino|Cine Mexicano|De Pelicula|ViendoMovies|Ultra |Bandamax|Telehit|Video Rola|"
    r"Semillitas|Sorpresa|Discovery Familia|Atres|Baby TV|National Geographic Mundo|HITN|Aplauso|Enlace|"
    r"Gol TV|AYM|Mexico 22|Estudio 5|Multimedios|Teleformula|FOROtv|TV Chile|Caracol|RCN|CentroAmérica|"
    r"Tele El Salvador|Super Canal|Telemicro|Television Dominicana|Wapa|Antena 3|TVE |Telenovelas|Universo|"
    r"Tr3s|CNN Español|HBO Latino|Cinemax Spanish|Lo Mejor|Fox Deportes|beIN Sport en", re.I)
OTHER_LANG = [(re.compile(r"Armenia", re.I), "hy")]
LOCAL_LANG = {"KMEX": "es", "KVEA": "es", "KFTR": "es", "KRCA": "es", "KJLA": "es", "KWHY": "es", "KBEH": "es"}

# Feed and country tags at the end of a listing title ("Bravo USA - Pacific Feed"), as whole words.
TAGS = re.compile(r"\s*(-\s*)?\b(Pacific( Feed)?|Eastern( Feed)?|East( Feed| Coast)?|West(ern)?( Feed)?|"
                  r"Network Pacific|USA?)\s*$|\s*\(US\)\s*$", re.I)
# Names whose "West" is part of the channel, not a feed.
KEEP_TAGS = re.compile(r"^FanDuel Sports Network", re.I)

# Listing names the name list spells another way (iptv-org ids; used only when names.json has them).
ALIAS = {
    "E! Entertainment": "E.us", "FX Networks": "FX.us", "Oprah Winfrey Network": "OWN.us",
    "WE (Women's Entertainment)": "WeTV.us", "ReelzChannel": "Reelz.us",
    "Crime & Investigation Network": "CrimePlusInvestigation.us", "H&I - Heroes & Icons Network": "HeroesIcons.us",
    "HSN  - Home Shopping Network": "HSN.us", "Jewelry Television": "JewelryTV.us", "GAC Family": "GreatAmericanFamily.us",
    "ESPN News": "ESPNews.us", "beIN Sport": "beINSportsUSA.us", "FOX Soccer Plus": "FoxSoccerPlus.us",
    "BYU (Brigham Young University)": "BYUTV.us", "Impact Television Network": "ImpactNetwork.us",
    "Shop LC": "ShopLC.us", "HBO Drama (HBO 3)": "HBODrama.us",
    "HBO Latino (HBO 7)": "HBOLatino.us", "TMC": "TheMovieChannel.us", "TMC Xtra": "TheMovieChannelXtra.us",
    "SundanceTV": "SundanceTV.us", "Independent Film Channel": "IFC.us", "Turner Classic Movies": "TCM.us",
    "CNN Español": "CNNenEspanol.us", "Paramount+ with Showtime": "Showtime.us", "Willow Cricket": "Willow.us",
    "EWTN Espanol": "EWTNenEspanol.us", "Enlace": "EnlaceTBN.us", "NASA Public Educational Channel": "NASATVPublic.us",
    "Jewish Life Television": "JewishLifeTelevision.us", "Galavision": "Galavision.us",
    "MS NOW": "MSNOW.us", "MeTV": "MeTV.us", "ION": "IONTV.us", "Bounce": "Bounce.us", "TBN": "TBN.us",
    "Estrella TV": "EstrellaTV.us", "The Word Network": "TheWordNetwork.us", "NewsNation": "NewsNation.us",
    "NBC Sports Network": "NBCSN.us",
}

# A plainer shown name, by the listing's name. The Lineup's rows show the provider's own channel
# name; this one shows only where no channel does (Settings, the reorder sheet).
SHOWN = {
    "E! Entertainment": "E!", "FX Networks": "FX", "Lifetime Network": "Lifetime", "History Channel": "History",
    "WE (Women's Entertainment)": "WE tv", "ReelzChannel": "Reelz", "MTV 2": "MTV2",
    "Crime & Investigation Network": "Crime + Investigation", "NASA Public Educational Channel": "NASA TV",
    "H&I - Heroes & Icons Network": "Heroes & Icons", "The Cooking Channel": "Cooking Channel",
    "HSN  - Home Shopping Network": "HSN", "SHOPHQ": "ShopHQ", "BBC News - North America": "BBC News",
    "beIN Sport": "beIN Sports", "beIN Sport en Espanol": "beIN Sports en Español", "UP": "UP TV",
    "BYU (Brigham Young University)": "BYUtv", "Shop LC": "Shop LC",
    "HBO Drama (HBO 3)": "HBO Drama", "HBO Latino (HBO 7)": "HBO Latino",
    "Independent Film Channel": "IFC", "Turner Classic Movies": "TCM", "Antenna": "Antenna TV",
    "PBS SoCal2": "PBS SoCal 2", "Spectrum SportsNet": "Spectrum SportsNet (Lakers)",
}

# Other names providers give a channel, by the listing's name: spellings the name list lacks.
OTHER = {
    "FanDuel Sports Network West": ["FanDuel Sports West", "FDSN West", "Bally Sports West", "Fox Sports West"],
    "FanDuel Sports Network SoCal": ["FanDuel Sports SoCal", "FDSN SoCal", "Bally Sports SoCal", "Prime Ticket"],
    "Spectrum SportsNet LA": ["SportsNet LA", "SportsNet LA Dodgers", "Spectrum SportsNet LA Dodgers", "SNLA"],
    "Spectrum SportsNet": ["Spectrum SportsNet Lakers", "SportsNet LA Lakers"],
    "National Geographic Wild": ["Nat Geo Wild", "NatGeo Wild"],
    "National Geographic Mundo": ["Nat Geo Mundo", "NatGeo Mundo"],
    "SonLife Network": ["SonLife", "SBN SonLife", "SonLife Broadcasting Network"],
    "Impact Television Network": ["Impact Network"],
    "Canal Once (Mexico)": ["Canal Once", "Canal Once Internacional", "Canal Once Int"],
    "Caracol TV Internacional": ["Caracol Internacional", "Caracol International", "Caracol TV"],
    "RCN Nuestra Tele": ["RCN Internacional", "RCN Nuestra Tele Internacional"],
    "Antena 3 Internacional": ["Antena 3 Int", "Antena 3"],
    "TVE Internacional": ["TVE Int", "TVE"],
    "Telemicro - Canal 5": ["Telemicro 5", "Telemicro"],
    "De Pelicula Clasico": ["De Pelicula Classico", "De Película Clásico"],
    "Discovery en Espanol": ["Discovery en Español"],
    "Cartoon Network Espanol": ["Cartoon Network en Español"],
    "beIN Sport": ["beIN Sports", "beIN Sports USA", "beIN Sports 1"],
    "beIN Sport en Espanol": ["beIN Sports en Español", "beIN Sports Espanol", "beIN Sports Español", "beIN Español"],
    "UP": ["UP TV", "UPtv"],
    "El Rey Network": ["El Rey", "El Rey TV", "El Rey Rebel"],
    "Crime & Investigation Network": ["Crime + Investigation", "Crime & Investigation", "Crime and Investigation"],
    "Cinemax Action": ["ActionMax", "Cinemax ActionMax", "Action Max"],
    "Starz Encore Action": ["Encore Action"],
    "FLIX": ["Flix", "Showtime Flix"],
    "NASA Public Educational Channel": ["NASA TV", "NASA", "NASA TV Public"],
    "BBC News - North America": ["BBC News", "BBC World News", "BBC News America"],
    "The Word Network": ["Word Network"],
    "Starz Encore": ["Encore"],
    "Starz Encore Black": ["Encore Black"], "Starz Encore Classic": ["Encore Classic"],
    "Starz Encore Suspense": ["Encore Suspense"], "Starz Encore Westerns": ["Encore Westerns"],
    "Starz Encore Family": ["Encore Family"],
    # Names from before a rebrand, which providers still use.
    "HBO Hits": ["HBO 2"],
    "HBO Drama (HBO 3)": ["HBO Signature"],
    "HBO Movies": ["HBO Zone"],
    "Cinemax Hits": ["MoreMax"],
    "Cinemax Classics": ["5StarMax"],
    # Its West feed has an entry of its own in names.json, for the guide.
    "Univision": ["Univision West"],
    "UniMás": ["UniMás West"],
}

# "more" names that are wrong for a slot, by the slot's id: former names of another channel, or words
# that are too general.
NOT_MORE = {
    "VICETV.us": ["H2", "History International", "History Channel International"],
    "E.us": ["Entertainment", "Movietime"],
    "FanDuelSportsNetworkWest.us": ["Prime Ticket"],
}
# "more" names that names.json lacks, by the slot's id.
MORE = {
    "AmericanHeroesChannel.us": ["AHC", "American Heroes"],
    "BloombergTV.us": ["Bloomberg"],
    "CoziTV.us": ["Cozi"],
    "CSPAN.us": ["C-SPAN 1"],
    "DiscoveryChannel.us": ["Discovery"],
    "DisneyJunior.us": ["Disney Jr"],
    "GameShowNetwork.us": ["GSN"],
    "HDNetMovies.us": ["Net Movies"],  # lists that drop "HD" wherever it stands
    "InvestigationDiscovery.us": ["ID"],
    "MGMPlusDriveIn.us": ["MGM+ Drive"],
    "StarzEncoreFamily.us": ["Starz Family"],
    "StarzInBlack.us": ["Starz Black"],
    "SundanceTV.us": ["Sundance"],
    "TheCowboyChannel.us": ["Cowboy Channel"],
}

# Local stations: the shown name, and other names providers give the same station ("FOX 11 Los
# Angeles", or the national network a station carries all day, like ION on KPXN).
LOCAL = {
    "KCBS": ("CBS 2 (KCBS)", ["CBS 2 Los Angeles", "KCBS"]),
    "KLCS": ("PBS (KLCS)", ["KLCS"]),
    "KNBC": ("NBC 4 (KNBC)", ["NBC Los Angeles", "NBC 4 Los Angeles", "KNBC"]),
    "KTLA": ("KTLA 5", ["KTLA", "KTLA Los Angeles", "KTLA 5 Los Angeles"]),
    "KCET": ("KCET", ["KCET", "KCET Los Angeles"]),
    "KABC": ("ABC 7 (KABC)", ["ABC7 Los Angeles", "ABC 7 Los Angeles", "KABC"]),
    "KOCE": ("PBS SoCal (KOCE)", ["PBS SoCal", "KOCE"]),
    "KCAL": ("KCAL 9", ["KCAL", "KCAL Los Angeles", "KCAL 9 Los Angeles"]),
    "KTTV": ("FOX 11 (KTTV)", ["FOX 11 Los Angeles", "KTTV"]),
    "KMEX": ("Univision 34 (KMEX)", ["Univision Los Angeles", "Univision 34 Los Angeles", "KMEX"]),
    "KCOP": ("MyNetworkTV 13 (KCOP)", ["KCOP", "My 13 Los Angeles"]),
    "KTBN": ("TBN (KTBN)", ["TBN", "Trinity Broadcasting Network"]),
    "KSCI": ("ShopHQ (KSCI)", ["KSCI"]),
    "KXLA": ("KXLA", ["KXLA"]),
    "KVEA": ("Telemundo 52 (KVEA)", ["Telemundo Los Angeles", "Telemundo 52 Los Angeles", "KVEA"]),
    "KWHY": ("Canal 22 (KWHY)", ["KWHY", "Canal 22"]),
    "KVMD": ("KVMD", ["KVMD"]),
    "KRCA": ("Estrella TV (KRCA)", ["Estrella TV", "KRCA"]),
    "KFTR": ("UniMás 46 (KFTR)", ["UniMas Los Angeles", "KFTR"]),
    "KAZA": ("MeTV (KAZA)", ["MeTV", "KAZA"]),
    "KJLA": ("Azteca (KJLA)", ["KJLA"]),
    "KDOC": ("KDOC", ["KDOC"]),
    "KPXN": ("ION (KPXN)", ["ION", "ION Television", "KPXN"]),
    "KILM": ("Bounce (KILM)", ["Bounce", "Bounce TV", "KILM"]),
    "KBEH": ("Canal de la Fe (KBEH)", ["KBEH"]),
}
# Spectrum's own sheet names 1266 PBS SoCal Kids (KOCE's fifth sub-channel); the listing repeats KOCE.
CORRECT = {1266: {"title": "PBS SoCal Kids (KOCE-DT5)", "call": "KOCE5"}}
# Names the listing's call-sign column holds that aren't stations: networks, or an out-of-market
# station's sub-channel (Shop LC on WLWT).
NOT_STATIONS = {"WORD", "KBSW", "WLWT"}


def plain(title):
    t = re.sub(r"\s*\(\d+\)$", "", title or "").strip()
    if KEEP_TAGS.search(t):
        return t
    prev = None
    while prev != t:
        prev = t
        t = TAGS.sub("", t).strip(" -")
    return t


def feed_of(title):
    if KEEP_TAGS.search(title or ""):
        return None
    if re.search(r"Pacific|\bWest\b", title or "", re.I):
        return "west"
    if re.search(r"Eastern|\bEast\b", title or "", re.I):
        return "east"
    return None


def words(s):
    s = unicodedata.normalize("NFKD", s.lower())
    s = "".join(c for c in s if not unicodedata.combining(c)).replace("&", " and ").replace("+", " plus ")
    return re.split(r"[^\w]", s)


def fold(s):
    return "".join(w for w in words(s) if w and w not in ("hd", "tv", "the", "channel", "network", "us", "usa"))


def fold_full(s):
    """`fold` without dropping "tv", "the", "channel" and "network": "TV One" isn't "Channel One"."""
    return "".join(w for w in words(s) if w not in ("hd", "us", "usa"))


# The words the apps leave out of a name before comparing it (the Mac's EPGNameMatcher).
NOISE = {"hd", "fhd", "uhd", "sd", "hq", "lq", "4k", "8k", "hevc", "h264", "h265", "1080p", "1080i", "720p", "576i",
         "25fps", "50fps", "60fps", "raw", "vip"}


def clean(s):
    """A name as the apps compare it, for names without a provider's label ("US|") or raised letters."""
    found = [w for w in words(s) if w]
    return "".join([w for w in found if w not in NOISE] or found)


def station(row):
    """(call sign, sub-channel number or None) for a local station's row; None for others."""
    title, call = row["title"] or "", (row["call"] or "").upper()
    m = re.search(r"\((K[A-Z]{2,3}|W[A-Z]{2,3})(?:-(?:TV|DT|CD|LD))?(\d)?\)", title)
    if not m:
        m = re.fullmatch(r"(K[A-Z]{2,3}|W[A-Z]{2,3})(?:-(?:TV|DT|CD|LD|HD))?(\d)?", call)
        if not m:
            return None
    if m.group(1) in NOT_STATIONS:
        return None
    sub = m.group(2)
    if not sub:
        m2 = re.search(r"-DT(\d)\)", title)
        sub = m2.group(1) if m2 else None
    return m.group(1), (int(sub) if sub and sub != "1" else None)


def build(rows, names):
    known_ids = {c["i"] for c in names}
    by_full, by_fold = {}, {}
    for c in names:
        if c.get("c") == "US":
            for n in c["n"]:
                by_full.setdefault(fold_full(n), c["i"])
                by_fold.setdefault(fold(n), c["i"])

    def id_of(name):
        """The whole name first; only then without the words many channels share."""
        return by_full.get(fold_full(name)) or by_fold.get(fold(name))

    rows = sorted((r for r in rows if (r.get("num") or "").isdigit()), key=lambda r: int(r["num"]))
    slots, seen, left_out = [], set(), []
    for r in rows:
        r = dict(r, **CORRECT.get(int(r["num"]), {}))
        num, title = int(r["num"]), r["title"] or ""
        if num in INTERNATIONAL or EXCLUDE.search(title) or EXCLUDE.search(r.get("call") or ""):
            left_out.append(num)
            continue
        st = station(r)
        name = plain(title)
        slot = {"n": num}
        if st:
            call, sub = st
            # A listing's local row names its network first: "NBC (KNBC) Los Angeles, CA".
            name = re.sub(r"\s*\([KW][A-Z0-9-]+\).*$|\s+(Los Angeles|Huntington Beach|Ontario).*$", "", name).strip() or call
            slot["call"] = call
            if sub:
                slot["sub"] = sub
                slot["name"] = SHOWN.get(name, name)
                if slot["name"] != name:
                    slot["names"] = [name]
                iid = id_of(name)  # a sub-channel carries a national network ("Cozi TV")
            else:
                shown, other = LOCAL.get(call, (name, []))
                slot["name"] = shown
                if other:
                    slot["names"] = other
                first = other[0] if other else None
                iid = ALIAS.get(first) if ALIAS.get(first) in known_ids else None
                if not iid and first and not first.startswith(("K", "W")) and "Los Angeles" not in first:
                    iid = id_of(first)
            ident = f"{call}-{sub}" if sub else call
        else:
            # An out-of-market station's sub-channel carrying a network: "Shop LC (WLWT3) Cincinnati, OH".
            name = re.sub(r"\s*\([KW][A-Z0-9-]+\).*$", "", name).strip()
            other = OTHER.get(name, [])
            iid = ALIAS.get(name) if ALIAS.get(name) in known_ids else id_of(name)
            for extra in other:
                iid = iid or id_of(extra)
            slot["name"] = SHOWN.get(name, name)
            # The listing's own name stays an other name when a plainer one is shown.
            if slot["name"] != name and name not in other:
                other = other + [name]
            if other:
                slot["names"] = other
            ident = iid or fold(name)
        if iid:
            slot["ids"] = [iid]
        if ident in seen:
            left_out.append(num)  # the same channel again on a higher number
            continue
        seen.add(ident)
        lang = "en"
        if (st and not st[1] and LOCAL_LANG.get(st[0])) or SPANISH.search(title):
            lang = "es"
        for rx, code in OTHER_LANG:
            if rx.search(title):
                lang = code
        slot["lang"] = lang
        feed = feed_of(title)
        if feed and not st:
            slot["feed"] = feed
        slots.append(slot)
    return slots, left_out


def add_more(slots, names):
    """Each slot's "more" names, from names.json's entries for its id."""
    us = {c["i"]: c["n"] for c in names if c.get("c") == "US"}
    owners = {}
    for c in names:
        if c.get("c") == "US":
            for n in c["n"]:
                owners.setdefault(clean(n), set()).add(c["i"])
    for slot in slots:
        have = {clean(n) for n in [slot["name"]] + slot.get("names", [])}
        more = []
        for iid in slot.get("ids", []):
            left_out = {clean(n) for n in NOT_MORE.get(iid, [])}
            for n in us.get(iid, []) + MORE.get(iid, []):
                key = clean(n)
                if key and key not in have and key not in left_out and owners.get(key, {iid}) == {iid}:
                    have.add(key)
                    more.append(n)
        if more:
            slot["more"] = more


def first_key(slot):
    """The key a slot starts with: the one the Mac app works out by itself (LineupSlot.key)."""
    if "sub" in slot:
        return f"{slot['call']}-{slot['sub']}"
    if "call" in slot:
        return slot["call"]
    if slot.get("ids"):
        return slot["ids"][0].lower()
    return "name:" + clean(slot["name"])


def give_keys(slots, known):
    """Gives each slot its permanent key and adds new stations to `known` (one lineup's part of
    lineup-keys.json: key -> the station it stands for). Stops rather than guess."""
    def fits(slot, was):
        if "call" in slot or "call" in was:
            return slot.get("call") == was.get("call") and slot.get("sub") == was.get("sub")
        return bool(set(slot.get("ids", [])) & set(was.get("ids", []))) or clean(slot["name"]) in {clean(n) for n in was["names"]}

    before = {key: json.loads(json.dumps(was)) for key, was in known.items()}
    taken = {}
    for slot in slots:
        found = [key for key, was in before.items() if fits(slot, was)]
        if len(found) > 1:
            sys.exit(f"lineup-keys.json: {slot['n']} {slot['name']} fits more than one key: {', '.join(found)}")
        key = found[0] if found else first_key(slot)
        if not found and key.lower() in {k.lower() for k in before}:
            sys.exit(f"lineup-keys.json: {slot['n']} {slot['name']} is new, but {key} is another station's key")
        if key.lower() in taken:
            sys.exit(f"lineup-keys.json: {slot['n']} {slot['name']} and {taken[key.lower()]} would both be {key}")
        taken[key.lower()] = f"{slot['n']} {slot['name']}"
        slot["key"] = key
        was = known.setdefault(key, {"call": slot["call"], **({"sub": slot["sub"]} if "sub" in slot else {})} if "call" in slot else {"ids": [], "names": []})
        if "call" not in slot:
            was["ids"] += [i for i in slot.get("ids", []) if i not in was["ids"]]
            if clean(slot["name"]) not in {clean(n) for n in was["names"]}:
                was["names"].append(slot["name"])


def check(lineups):
    keys = set()
    for lineup in lineups["lineups"]:
        if lineup["key"] in keys:
            sys.exit(f"lineups.json: {lineup['key']} is listed twice")
        keys.add(lineup["key"])
        numbers, slot_keys = set(), set()
        for slot in lineup["slots"]:
            n = slot["n"]
            if not isinstance(n, int) or not 1 <= n <= 9999:
                sys.exit(f"lineups.json: {lineup['key']} has a number that isn't a whole number from 1 to 9999: {n!r}")
            if n in numbers:
                sys.exit(f"lineups.json: {lineup['key']} has {n} twice")
            numbers.add(n)
            if not slot.get("name") or not re.fullmatch(r"[a-z]{2}", slot.get("lang", "")):
                sys.exit(f"lineups.json: {lineup['key']} slot {n} needs a name and a two-letter language")
            if "sub" in slot and "call" not in slot:
                sys.exit(f"lineups.json: {lineup['key']} slot {n} has a sub-channel without a call sign")
            if not (slot.get("ids") or slot.get("call") or slot.get("names") or slot.get("name")):
                sys.exit(f"lineups.json: {lineup['key']} slot {n} has nothing to find it by")
            if not slot.get("key"):
                sys.exit(f"lineups.json: {lineup['key']} slot {n} has no key")
            # Neither the permanent key nor the one the Mac app works out may come twice.
            for kind, key in (("key", slot["key"]), ("channel", first_key(slot))):
                if (kind, key.lower()) in slot_keys:
                    sys.exit(f"lineups.json: {lineup['key']} has the {kind} {key} twice")
                slot_keys.add((kind, key.lower()))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("rows")
    parser.add_argument("--key", required=True)
    parser.add_argument("--country", required=True)
    parser.add_argument("--city", required=True)
    parser.add_argument("--source", required=True)
    parser.add_argument("--source-date", required=True)
    parser.add_argument("--version", type=int, default=int(datetime.date.today().strftime("%Y%m%d")))
    args = parser.parse_args()

    with open(os.path.join(ROOT, "names.json"), encoding="utf-8") as fh:
        names = json.load(fh)["channels"]
    with open(args.rows, encoding="utf-8") as fh:
        rows = json.load(fh)
    slots, left_out = build(rows, names)
    add_more(slots, names)
    keys_path = os.path.join(ROOT, "scripts", "lineup-keys.json")
    all_keys = {}
    if os.path.exists(keys_path):
        with open(keys_path, encoding="utf-8") as fh:
            all_keys = json.load(fh)
    known = all_keys.setdefault(args.key, {})
    had = len(known)
    give_keys(slots, known)

    path = os.path.join(ROOT, "lineups.json")
    lineups = {"version": args.version, "lineups": []}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            lineups["lineups"] = [l for l in json.load(fh)["lineups"] if l["key"] != args.key]
    lineups["lineups"].append({
        "key": args.key, "country": args.country, "city": args.city,
        "source": args.source, "sourceDate": args.source_date, "slots": slots,
    })
    lineups["lineups"].sort(key=lambda l: l["key"])
    check(lineups)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(lineups, fh, ensure_ascii=False, separators=(",", ":"))
        fh.write("\n")
    with open(keys_path, "w", encoding="utf-8") as fh:
        json.dump(all_keys, fh, ensure_ascii=False, indent=1, sort_keys=True)
        fh.write("\n")
    print(f"{len(known) - had} new keys, {len(known) - len(slots)} kept for slots no longer there")
    without = sum(1 for s in slots if "ids" not in s and "call" not in s)
    print(f"{args.key}: {len(slots)} slots, {len(left_out)} numbers left out, {without} national channels without an iptv-org id")


if __name__ == "__main__":
    main()
