#!/usr/bin/env python3
"""
Standalone Vehicle Dashboard search.

Queries only public pages/feeds that do not need Pashtunzai's login or
cookies, and writes data/listings.json for the PWA in index.html.

Honesty rules baked in:
- Never invents a listing, photo, price, or availability. A source that
  blocks automatic search is reported plainly as "blocked" in coverage;
  the dashboard gives Pashtunzai one-tap pre-searched buttons for it.
  No bot walls, captchas, logins or cookies are ever bypassed.
- Facebook Marketplace needs his logged-in session, so it is NOT scraped.
  The output carries one-tap Facebook search links instead and marks
  Facebook "manual".
- Never messages a seller and never bids. Read-only GET requests only.

Python standard library only. Run:  python3 scripts/search.py
"""
import concurrent.futures
import hashlib
import html
import json
import math
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent))
from listing_rules import wrecked_match, public_row
from listing_rules import (parts_reason, low_price_suspicion,BASE_LAT, BASE_LON, BASE_ZIP, RADIUS_MILES,
                           haversine_miles, is_sold_listing, sold_evidence,
                           normalize_iso_utc, now_iso,
                           verified_posted_at, within_radius)

MIN_YEAR = 2006  # Peace: "I don't buy less than 2006 year"

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "listings.json"

USER_AGENT = "Mozilla/5.0 (compatible; StandaloneVehicleDashboard/1.0; personal use)"
TIMEOUT = 12  # per-request; sources also run in parallel (see main)

# ---------------------------------------------------------------- queries
# (category hint, query text). Hints only steer the search; final category
# is decided from the listing text itself in classify().
QUERIES = [
    ("prius-2010-2016", "toyota prius"),
    ("prius-2010-2016", "toyota prius salvage"),
    ("prius-2010-2016", "toyota prius needs work"),
    ("prius-2010-2016", "prius v salvage"),
    ("prius-2010-2016", "prius c salvage"),
    ("prius-2017-2026", "toyota prius salvage 2018"),
    ("prius-2017-2026", "prius prime salvage"),
    ("prius-high-trim", "prius prime advanced"),
    ("prius-high-trim", "prius prime limited"),
    ("prius-high-trim", "prius prime xle"),
    ("prius-high-trim", "prius prime xse"),
    ("prius-high-trim", "prius four touring"),
    ("prius-high-trim", "prius four"),
    ("prius-high-trim", "prius xle"),
    ("prius-high-trim", "prius limited"),
    ("4runner", "toyota 4runner"),
    ("4runner", "4 runner v6 4x4"),
    ("4runner", "4runner trd"),
    ("4runner", "4runner sr5 limited"),
    ("4runner", "toyota 4runner 4x4"),
    ("4runner", "4runner salvage"),
    ("lx570", "lexus lx 570 salvage"),
    ("lx570", "lx570 accident"),
    ("lx570", "lx570 mechanical problem"),
    ("lx570", "lx 570 rebuilt"),
    *(("luxury-wrecked", make+" "+issue)
      for make in ("BMW","Lexus","Mercedes-Benz","Toyota Corolla","Corolla Cross")
      for issue in ("wrecked","salvage","rebuilt","engine problem","not running")) ,
    ("ct200h", "lexus ct 200h"),
    ("ct200h", "lexus ct200h salvage"),
    ("ct200h", "ct 200h hybrid needs work"),
]

# Craigslist city subdomains that can fall within 800 mi of ZIP 30168.
CRAIGSLIST_CITIES = [
    "atlanta", "savannah", "macon", "augusta", "columbusga", "athensga",
    "birmingham", "huntsville", "montgomery", "mobile",
    "nashville", "knoxville", "chattanooga", "memphis",
    "charlotte", "raleigh", "greensboro", "asheville", "wilmington",
    "greenville", "columbia", "charleston",
    "jacksonville", "orlando", "tampa", "miami", "fortmyers", "daytona",
    "gainesville", "tallahassee", "pensacola", "sarasota", "westpalmbeach",
    "louisville", "lexington", "cincinnati", "indianapolis", "stlouis",
    "richmond", "norfolk", "washingtondc", "baltimore",
]

# Approximate city coordinates for distance math (city, state) -> (lat, lon).
CITY_COORDS = {
    ("Atlanta", "GA"): (33.749, -84.388), ("Savannah", "GA"): (32.081, -81.091),
    ("Macon", "GA"): (32.841, -83.632), ("Augusta", "GA"): (33.474, -81.975),
    ("Columbus", "GA"): (32.461, -84.988), ("Athens", "GA"): (33.951, -83.358),
    ("Birmingham", "AL"): (33.521, -86.802), ("Huntsville", "AL"): (34.730, -86.586),
    ("Montgomery", "AL"): (32.377, -86.300), ("Mobile", "AL"): (30.695, -88.039),
    ("Nashville", "TN"): (36.163, -86.782), ("Knoxville", "TN"): (35.960, -83.921),
    ("Chattanooga", "TN"): (35.046, -85.309), ("Memphis", "TN"): (35.150, -90.049),
    ("Charlotte", "NC"): (35.227, -80.843), ("Raleigh", "NC"): (35.780, -78.639),
    ("Greensboro", "NC"): (36.073, -79.792), ("Asheville", "NC"): (35.595, -82.321),
    ("Wilmington", "NC"): (34.226, -77.945),
    ("Greenville", "SC"): (34.852, -82.394), ("Columbia", "SC"): (34.001, -81.035),
    ("Charleston", "SC"): (32.776, -79.931),
    ("Jacksonville", "FL"): (30.332, -81.656), ("Orlando", "FL"): (28.538, -81.379),
    ("Tampa", "FL"): (27.951, -82.458), ("Miami", "FL"): (25.762, -80.192),
    ("Fort Myers", "FL"): (26.640, -81.872), ("Daytona Beach", "FL"): (29.210, -81.022),
    ("Gainesville", "FL"): (29.652, -82.325), ("Tallahassee", "FL"): (30.438, -84.281),
    ("Pensacola", "FL"): (30.421, -87.217), ("Sarasota", "FL"): (27.337, -82.531),
    ("West Palm Beach", "FL"): (26.705, -80.036), ("Kissimmee", "FL"): (28.292, -81.408),
    ("Homestead", "FL"): (25.468, -80.477), ("Largo", "FL"): (27.909, -82.788),
    ("Louisville", "KY"): (38.252, -85.758), ("Lexington", "KY"): (38.041, -84.504),
    ("Cincinnati", "OH"): (39.103, -84.512), ("Indianapolis", "IN"): (39.768, -86.158),
    ("St. Louis", "MO"): (38.627, -90.199), ("Saint Louis", "MO"): (38.627, -90.199),
    ("Richmond", "VA"): (37.541, -77.436), ("Norfolk", "VA"): (36.851, -76.286),
    ("Washington", "DC"): (38.907, -77.037), ("Baltimore", "MD"): (39.290, -76.612),
    ("Chicago", "IL"): (41.878, -87.630), ("Dallas", "TX"): (32.777, -96.797),
    ("Houston", "TX"): (29.760, -95.370), ("Denver", "CO"): (39.739, -104.990),
    ("Killeen", "TX"): (31.117, -97.728), ("Lewisville", "TX"): (33.046, -96.994),
    ("Austell", "GA"): (33.812, -84.634), ("Marietta", "GA"): (33.953, -84.550),
    ("Stone Mountain", "GA"): (33.808, -84.145), ("Conyers", "GA"): (33.668, -84.018),
    ("Ocean Ridge", "FL"): (26.546, -80.050), ("Boynton Beach", "FL"): (26.525, -80.066),
    ("Fort Lauderdale", "FL"): (26.122, -80.137), ("San Antonio", "TX"): (29.425, -98.494),
    ("Austin", "TX"): (30.267, -97.743), ("New Orleans", "LA"): (29.951, -90.072),
    ("Baton Rouge", "LA"): (30.451, -91.147), ("Little Rock", "AR"): (34.746, -92.289),
    ("Jackson", "MS"): (32.299, -90.185), ("Columbia", "MO"): (38.952, -92.334),
    ("Kansas City", "MO"): (39.100, -94.579), ("Pittsburgh", "PA"): (40.441, -79.991),
    ("Philadelphia", "PA"): (39.953, -75.165), ("New York", "NY"): (40.713, -74.006),
    ("Columbus", "OH"): (39.961, -82.999), ("Cleveland", "OH"): (41.499, -81.694),
    ("Detroit", "MI"): (42.331, -83.046), ("Milwaukee", "WI"): (43.039, -87.907),
    ("Raleigh", "NC"): (35.780, -78.639), ("Durham", "NC"): (35.994, -78.899),
    ("Fayetteville", "NC"): (35.053, -78.879), ("Wilson", "NC"): (35.721, -77.915),
    ("Carrboro", "NC"): (35.910, -79.075), ("Fayetteville", "NC"): (35.053, -78.878),
    ("Lansing", "MI"): (42.733, -84.555), ("Washington", "DC"): (38.907, -77.037), ("La Vergne", "TN"): (36.012, -86.582),
}


HIGH_TRIMS = ["prime advanced", "prime limited", "prime xle", "prime xse",
              "four touring", "prius four", "prius xle", "prius limited"]

PROBLEM_WORDS = [
    "salvage", "rebuilt", "accident", "wreck", "wrecked", "damaged", "damage",
    "no title", "lost title", "bill of sale", "parts only", "part out",
    "parting out", "mechanic special", "needs work", "needs repair",
    "needs battery", "hybrid battery", "head gasket", "won't start",
    "wont start", "does not run", "doesn't run", "not running", "non-running",
    "non running", "check engine", "warning light", "flood", "water damage",
    "as-is", "as is", "tow", "project car", "blown", "overheated",
    "electrical issue", "electrical problem", "airbag", "totaled", "totalled",
]

PARTS_WORDS = [
    "door only", "hood only", "bumper only", "engine only", "motor only",
    "transmission only", "wheels only", "tires only", "rims only",
    "mirror only", "headlight only", "tail light only", "taillight only",
    "seats only", "battery pack only", "hybrid battery only", "fender only",
    "for parts - door", "parting out -", "parts -", "oem part",
    "floor mats", "key fob", "manual book", "owners manual",
]

BAIT_WORDS = [
    "down payment", "downpayment", "enganche", "inicial", "financing",
    "financiamiento", "monthly payment", "buy here pay here", "bhph",
    "no credit check", "lease", "rental",
]

DEALER_WORDS = ["dealer", "dealership", "auto sales", "motors llc", "car lot",
                "we finance", "stock#", "stock #", "vin available at"]

# Pashtunzai does not buy from dealers and does not want finance cars.
# Non-auction listings must look like private sellers; auctions are the
# only exception. Dealer-heavy marketplaces need explicit private/owner
# evidence, because an unlabelled Cars.com/Autotrader/CarGurus/TrueCar
# listing is normally dealer inventory.
AUCTION_SOURCE_WORDS = ("copart", "iaa", "iaai", "sca", "autobidmaster", "govdeals",
                        "a better bid", "ridesafely", "salvageautosauction")
DEALER_MARKETPLACES = ("truecar", "cars.com", "autotrader", "cargurus")
REPEAT_SELLER_LIMIT = 3  # 3+ distinct non-auction cars = dealer-like

_FINANCE_PATTERNS = [
    r"\bdown\s*payment\b", r"\bdownpayment\b", r"\benganche\b",
    r"\binicial\b", r"\bno money down\b", r"\bzero down\b",
    r"\$\s*[\d,]+\s*(?:down|de enganche|de inicial)\b",
    r"\b[\d,]+\s+down\b", r"\bw\.?\s*a\.?\s*c\.?\b",
    r"\bmoney down\b", r"\bfinancing\b", r"\bfinanciamiento\b",
    r"\bwe finance\b", r"\bin[- ]house financ\w*\b",
    r"\bfinance (?:available|options?|programs?)\b",
    r"\bbuy here[, ]+pay here\b", r"\bbhph\b",
    r"\bmonthly payments?\b", r"\bpayments? as low as\b",
    r"\beasy payments?\b", r"\btake over payments?\b",
    r"\$\s*[\d,]+\s*(?:/|per\s+)(?:mo|month|monthly|week|weekly|biweekly)\b",
    r"\b(?:weekly|biweekly) payments?\b",
    r"\bno credit(?: check)?\b", r"\bbad credit\b",
    r"\bcredit (?:approval|approved|problems?|issues?)\b",
    r"\bguaranteed approval\b", r"\beveryone (?:is )?approved\b",
    r"\ball credit (?:accepted|welcome)\b", r"\b\d+(?:\.\d+)?\s*%\s*apr\b",
    r"\blow apr\b", r"\blease (?:special|deal|available|options?)\b",
    r"\brental car\b", r"\bformer rental\b",
    r"\b[\d,]+\s+down\b", r"\bw\.?\s*a\.?\s*c\.?\b",
    r"\bspecial financing\b", r"\bfinanced\b", r"\bmonthly\b",
    r"\bpayments?\b", r"\bdrive today\b", r"\bno credit needed\b",
    r"\bpagos?\b", r"\bmensual\w*\b", r"\bcredito\b",
    r"\bapproval guaranteed\b", r"\bguaranteed financing\b",
]
_DEALER_PATTERNS = [
    r"\bdealership\b", r"\bdealer\b", r"\bauto sales\b",
    r"\bcar sales\b", r"\bcar lot\b", r"\bused car lot\b",
    r"\bauto group\b", r"\bautomotive group\b", r"\bmotors (?:llc|inc)\b",
    r"\bauto (?:llc|inc)\b", r"\bsales (?:llc|inc)\b",
    r"\bstock\s*#", r"\bstk\s*#", r"\binventory\s*#",
    r"\bdealer fees?\b", r"\bdoc fees?\b", r"\bdocumentation fees?\b",
    r"\bdealer prep\b", r"\bpreparation fees?\b",
    r"\blicensed dealer\b", r"\bfor sale by dealer\b", r"\bfsbd\b",
    r"\bcertified pre[- ]owned\b", r"\bcpo\b",
    r"\bour (?:lot|showroom|inventory|sales team)\b",
    r"\bvisit (?:our|the) (?:lot|showroom|dealership)\b",
    r"\btrade[- ]ins? (?:welcome|accepted)\b", r"\bwe (?:take|accept) trades?\b",
    r"\bsales (?:team|department|manager)\b",
]
_PRIVATE_PATTERNS = [
    r"\bprivate seller\b", r"\bprivate party\b", r"\bfor sale by owner\b",
    r"\bfsbo\b", r"\bowner seller\b", r"\bselling my\b",
    r"\bnot a dealer\b", r"\bno dealers?\b",
]
_NEGATED_DEALER_FINANCE = [
    r"\b(?:no|not|never|without)\s+(?:a\s+)?(?:dealer|dealership)\b",
    r"\bno\s+(?:dealer|doc|documentation|prep|preparation)\s+fees?\b",
    r"\b(?:no|not|never|without)\s+(?:financing|finance|down payment|monthly payments?)\b",
    r"\bcash only[,. ]+no financing\b",
]
_BENIGN_DEALER_MENTIONS = [
    r"\bdealer[- ](?:maintained|serviced|installed)\b",
    r"\bdealer (?:service|services|records?|history|parts?|maintenance)\b",
    r"\b(?:bought|purchased) (?:it |the car )?from (?:a |the )?dealer\b",
    r"\bprevious owner bought it from (?:a |the )?dealer\b",
]


def _seller_text(item):
    # catch/catchText/profitNote are internal dashboard notes, not seller
    # wording (e.g. "verify ... before travel/payment" must not trigger
    # the finance filter); seller text is title/description/seller fields.
    keys = ("title", "description", "desc", "sellerType", "seller_type",
            "sellerName", "seller", "dealerName", "businessName",
            "priceLabel", "damage",
            "source", "sourceName")
    parts = []
    for key in keys:
        value = item.get(key)
        if isinstance(value, dict):
            value = value.get("name") or value.get("type") or ""
        if value:
            parts.append(str(value))
    flags = item.get("flags")
    if isinstance(flags, list):
        parts.extend(str(f) for f in flags)
    return clean(" ".join(parts)).lower()


def _is_auction_item(item):
    if item.get("isAuction") is True or item.get("auction") is True:
        return True
    if str(item.get("saleType") or "").lower() == "auction":
        return True
    source = str(item.get("sourceName") or item.get("source") or "").lower()
    url = str(item.get("url") or "").lower()
    return any(w in source or w in url for w in AUCTION_SOURCE_WORDS)


def dealer_finance_reason(item):
    """Reason a non-auction listing is dealer/finance, or None to keep.

    Explicit negations are honoured: a private seller saying "not a
    dealer, no dealer fees, cash only no financing" is kept. A dealer
    service-history mention is not treated as a dealer sale.
    """
    if _is_auction_item(item):
        return None
    try:
        _price = float(item.get("price"))
    except (TypeError, ValueError):
        _price = None
    if _price is not None and 0 < _price < 100:
        return "price-bait / down-payment listing"
    source = str(item.get("sourceName") or item.get("source") or "").lower()
    seller_type = str(item.get("sellerType") or item.get("seller_type") or "").lower()
    text = _seller_text(item)
    for pattern in _NEGATED_DEALER_FINANCE + _BENIGN_DEALER_MENTIONS:
        text = re.sub(pattern, " ", text)
    if any(re.search(p, text) for p in _FINANCE_PATTERNS):
        return "finance/down-payment/monthly-payment listing"
    if re.search(r"\b(?:dealer|dealership)\b", seller_type):
        return "dealer seller"
    if any(re.search(p, text) for p in _DEALER_PATTERNS):
        return "dealer listing"
    seller_name = str(item.get("sellerName") or item.get("dealerName")
                      or item.get("businessName") or "").lower()
    if re.search(r"\b(?:auto sales|car sales|motors|automotive|auto group|"
                 r"dealership|dealer)\b.*\b(?:llc|inc|corp|company|co)\b",
                 seller_name):
        return "dealer business seller"
    seller_type_clean = re.sub(
        r"\bnot (?:verified )?private\b|\bunverified private\b", "", seller_type)
    explicit_private = (
        any(word in seller_type_clean for word in ("private", "owner", "fsbo"))
        or any(re.search(p, text) for p in _PRIVATE_PATTERNS))
    if any(name in source for name in DEALER_MARKETPLACES) \
            and not explicit_private:
        return "dealer-marketplace listing without private-seller proof"
    return None


def _seller_identity_keys(item):
    keys = []
    for key in ("sellerId", "seller_id", "sellerProfileUrl", "profileUrl"):
        value = str(item.get(key) or "").strip().lower()
        if value:
            keys.append(f"{key}:{value}")
    name = str(item.get("sellerName") or item.get("dealerName")
               or item.get("businessName") or "").strip().lower()
    name = re.sub(r"[^a-z0-9]+", " ", name).strip()
    if name and name not in ("private", "private seller", "owner",
                             "not stated", "offerup seller"):
        keys.append("name:" + name)
    phone = extract_phone(str(item.get("phone") or ""))
    if phone:
        keys.append("phone:" + re.sub(r"\D", "", phone))
    return keys


def _vehicle_fingerprint(item):
    title = re.sub(r"[^a-z0-9]+", " ",
                   str(item.get("title") or "").lower()).strip()
    return "|".join([title, str(item.get("price") or ""),
                     str(item.get("city") or "").lower(),
                     str(item.get("state") or "").lower()])


def filter_dealer_finance(listings):
    """Drop dealer/finance cars and dealer-like repeat sellers.

    A repeat seller is the same seller id/profile/name/phone attached
    to 3+ distinct non-auction cars. Auction lots are exempt.
    Returns (kept, excluded_count).
    """
    kept, excluded = [], 0
    for item in listings:
        if dealer_finance_reason(item):
            excluded += 1
        else:
            kept.append(item)
    by_identity = {}
    for idx, item in enumerate(kept):
        if _is_auction_item(item):
            continue
        for key in _seller_identity_keys(item):
            by_identity.setdefault(key, {})[_vehicle_fingerprint(item)] = idx
    repeat_indexes = set()
    for vehicles in by_identity.values():
        if len(vehicles) >= REPEAT_SELLER_LIMIT:
            repeat_indexes.update(vehicles.values())
    if repeat_indexes:
        excluded += len(repeat_indexes)
        kept = [item for idx, item in enumerate(kept)
                if idx not in repeat_indexes]
    return kept, excluded


# ---------------------------------------------------------------- helpers
def fetch(url, accept="text/html,application/xhtml+xml,application/rss+xml,*/*"):
    """One read-only GET. Returns (status, text) or raises."""
    req = urllib.request.Request(url, headers={
        "User-Agent": USER_AGENT, "Accept": accept,
        "Accept-Language": "en-US,en;q=0.9",
    })
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        raw = resp.read(2_500_000)
        return resp.status, raw.decode("utf-8", "ignore")


def clean(text):
    if not text:
        return ""
    text = re.sub(r"<[^>]+>", " ", html.unescape(str(text)))
    return re.sub(r"\s+", " ", text).strip()


def money(value):
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return int(value)
    m = re.search(r"\$?\s*([\d,]{2,})", str(value))
    if not m:
        return None
    try:
        return int(m.group(1).replace(",", ""))
    except ValueError:
        return None


def extract_year(text):
    m = re.search(r"\b(19[9]\d|20[0-2]\d)\b", text or "")
    if m:
        return int(m.group(1))
    m = re.match(r"\s*['’]?(\d{2})\b", text or "")
    if m:
        yy = int(m.group(1))
        return 1900 + yy if yy >= 50 else 2000 + yy
    return None


def extract_mileage(text):
    m = re.search(r"([\d,]{2,})\s*(?:k\s*)?(?:miles|mi\b|mileage)", (text or "").lower())
    if m:
        n = int(m.group(1).replace(",", ""))
        return n * 1000 if n < 1000 else n
    m = re.search(r"\b(\d{2,3})k\s*(?:miles|mi)?\b", (text or "").lower())
    if m:
        return int(m.group(1)) * 1000
    return None


def distance_for(city, state):
    """(miles from ZIP 30168 or None, approximate bool).

    Strict rule: a state-only guess is not a known distance. Unknown
    city/state pairs return None and classify() excludes them.
    """
    if city and state and (city, state) in CITY_COORDS:
        lat, lon = CITY_COORDS[(city, state)]
        return haversine_miles(lat, lon), True
    return None, True


def parse_city_state(text):
    m = re.search(r"([A-Z][A-Za-z .'-]{1,30}),\s*([A-Z]{2})\b", text or "")
    if m:
        return m.group(1).strip(), m.group(2)
    return None, None


_PLACEHOLDER_PHONES = {
    "1234567890", "0123456789", "9876543210", "5555555555",
    "0000000000", "1111111111", "9999999999",
}


def extract_phone(text):
    """Seller phone publicly shown in listing text, normalized
    '470-836-6431', or None. Never invents: bare 10-digit runs need a
    call/text context, placeholders and 555-01xx numbers are rejected."""
    if not text:
        return None
    candidates = []
    # Separated forms: (470) 836-6431 / 470-836-6431 / 470.836.6431 / +1 ...
    for m in re.finditer(
            r"(?:\+?1[\s.\-]?)?\(?([2-9]\d{2})\)?[\s.\-](\d{3})[\s.\-](\d{4})\b",
            text):
        candidates.append("".join(m.groups()))
    # Spaced-out digits sellers use to dodge filters: 4 7 0 8 3 6 6 4 3 1
    for m in re.finditer(r"\b(?:\d[\s.\-]){9}\d\b", text):
        candidates.append(re.sub(r"\D", "", m.group(0)))
    # Bare 10 digits only with call/text/phone context nearby.
    for m in re.finditer(
            r"(?:call|text|phone|tel|contact|reach me|whatsapp)[^\d]{0,20}"
            r"(?:1)?([2-9]\d{9})\b", text, re.I):
        candidates.append(m.group(1))
    for digits in candidates:
        if len(digits) == 11 and digits.startswith("1"):
            digits = digits[1:]
        if len(digits) != 10:
            continue
        area, exch, line = digits[:3], digits[3:6], digits[6:]
        if area[0] in "01" or exch[0] in "01":
            continue
        if digits in _PLACEHOLDER_PHONES:
            continue
        if exch == "555" and line.startswith("01"):
            continue  # fictional 555-01xx range
        if len(set(digits)) <= 2:
            continue
        return f"{area}-{exch}-{line}"
    return None


# ---------------------------------------------------------------- classify
def title_status(text):
    t = text.lower()
    if "no title" in t or "lost title" in t or "bill of sale" in t:
        return "No title / bill of sale"
    if "rebuilt" in t:
        return "Rebuilt title"
    if "salvage" in t:
        return "Salvage title"
    if "clean title" in t:
        return "Clean title (seller claim)"
    return "Title not stated"


def damage_note(text):
    t = text.lower()
    hits = [w for w in PROBLEM_WORDS if w in t]
    return ", ".join(hits[:4]) if hits else "No problem stated in listing text"


def classify(raw):
    """
    raw: dict with title, description, price, url, imageUrl, source,
         city, state, mileage, postedAt, postedAtSource, fetchedAt, sellerType
    Returns a finished listing dict, or None if it does not match
    Pashtunzai's rules.
    """
    title = clean(raw.get("title"))
    desc = clean(raw.get("description"))
    text = f"{title} {desc}"
    t = text.lower()
    if not title or not raw.get("url"):
        return None  # explicit sold kept for Sold tab, never main list

    # Exclude parts/part-out/low-price bait (brake-booster screenshot
    # 2026-12-31). Whole problem cars (needs battery/engine) stay.
    if parts_reason(raw):
        return None

    if any(w in t for w in ("not a car sale", "service ad",
                            "certificate of destruction")):
        return None

    # Private sellers + auctions only: exclude dealers, dealer fees and
    # every finance/down-payment/monthly-payment/enganche/inicial bait.
    if dealer_finance_reason(raw):
        return None

    year = extract_year(title) or extract_year(desc)
    if year is not None and year < MIN_YEAR:
        return None  # Peace does not buy below 2006
    price = raw.get("price")
    if not _is_auction_item(raw) and price is not None and (price <= 100 or price in (123, 1234, 12345)):
        price_label = f"${price} placeholder — real price unknown, ask seller"
        real_price = None
    elif price:
        price_label = f"${price:,}"
        real_price = price
    else:
        price_label = "Price not stated"
        real_price = None

    # Model comes from the TITLE first: a Prius ad mentioning a 4Runner
    # trade-in (or vice versa) must not land in the wrong tab.
    tt = title.lower()
    def model_flags(text):
        text = re.sub(r"\b(pruis|pirus|prious|piruis)\b","prius",text)
        text = re.sub(r"\b(?:four|4)[ -]?runner\b","4runner",text)
        return ("prius" in text, "4runner" in text or "4 runner" in text,
                bool(re.search(r"\blx\s?570\b", text)),
                bool(re.search(r"\bct\s?200h\b", text)),
                bool(re.search(r"\baccord\b", text)))
    is_prius, is_4runner, is_lx, is_ct, is_accord = model_flags(tt)
    if not any((is_prius, is_4runner, is_lx, is_ct, is_accord)):
        is_prius, is_4runner, is_lx, is_ct, is_accord = model_flags(t)
    condition = re.sub(r"\b(?:no|without) (?:known |reported )?(?:damage|accident|problem)s?\b|accident[- ]free", "", t)
    problem = any(w in condition for w in PROBLEM_WORDS) or "no arranca" in t or "motor dañado" in t
    category = None
    flags = []
    drivetrain = None

    if is_accord:
        return None  # Accord removed by owner
    elif wrecked_match(title, text, year):
        category = "luxury-wrecked"
    elif "corolla" in tt and _is_auction_item(raw):
        # GovDeals/auction Corolla 2006+ in scope; private Corolla only
        # via 2022+ wrecked rule above.
        if not year or year < 2006:
            return None
        category = "corolla"
    elif is_ct:
        # Lexus CT 200h, 2010 and up (US model years 2011-2017).
        # Any condition; problem cars especially wanted, guidance $4,500.
        if not year or year < 2010 or year > 2017:
            return None
        category = "ct200h"
    elif is_lx:
        if not year or year < 2010:
            return None
        if not any(w in t for w in ("accident", "salvage", "wreck", "damaged",
                                    "damage", "rebuilt", "totaled", "flood")):
            return None  # LX 570 tab is accident cars only
        if ("very clean" in t or "good tires" in t) and not any(
                w in t for w in ("accident", "wreck", "front end", "rear end",
                                 "collision", "flood", "non-running", "engine issue")):
            return None
        category = "lx570"
    elif is_4runner:
        if not year or year < 2006:
            return None
        if "v8" in t or "4x2" in t or "2wd" in t or "rwd" in t:
            return None  # V6 4x4 only
        if any(w in t for w in ("4x4", "4wd", "4-wheel", "4 wheel", "awd")):
            drivetrain = "4x4 stated in listing"
        else:
            drivetrain = "Drivetrain UNCONFIRMED — verify V6 4x4 before paying"
            flags.append("unconfirmed-drivetrain")
            if real_price and real_price > 7000:
                return None  # unconfirmed + expensive = skip
            if real_price and ((year >= 2018 and real_price < 6000)
                               or (year >= 2014 and real_price < 4000)):
                return None  # suspicious late-model bait price
        category = "4runner"
    elif is_prius:
        if not year or year < 2010:
            return None
        high_trim = year >= 2017 and any(h in t for h in HIGH_TRIMS)
        seller = (raw.get("sellerType") or "").lower()
        private = ("owner" in seller or "private" in seller
                   or "for sale by owner" in t or "private seller" in t
                   or "private party" in t or "fsbo" in t)
        if high_trim and private:
            category = "prius-high-trim"
        elif 2010 <= year <= 2016 and problem:
            category = "prius-2010-2016"
        elif year >= 2017 and problem:
            category = "prius-2017-2026"
        elif 2010 <= year <= 2015 and real_price and real_price <= 3000:
            # Cheap enough to matter even though no problem is stated in
            # the short feed text; flagged so he knows to ask why.
            category = "prius-2010-2016"
            flags.append("cheap — problem not stated, ask why so cheap")
        elif year >= 2016 and real_price and real_price <= 8000:
            category = "prius-2017-2026" if year >= 2017 else "prius-2010-2016"
            flags.append("cheap — problem not stated, ask why so cheap")
        else:
            return None
    else:
        return None

    if low_price_suspicion(raw):
        flags.append("very low price — verify whole car, not a part")

    # Price guidance flags (never silently drop above-guidance problem cars,
    # but flag them so he sees it first).
    above = False
    if real_price and (is_prius or is_ct):
        cap = 4500 if is_ct else 8000 if (year and year >= 2016) else 3000
        if real_price > cap:
            above = True
            label = "CT 200h" if is_ct else "Prius"
            flag = f"above guidance ({label} cap ${cap:,})"
            if flag not in flags:
                flags.append(flag)

    city, state = raw.get("city"), raw.get("state")
    if not city:
        city, state = parse_city_state(text)
    dist, approx = distance_for(city, state)
    if dist is None:
        # Source-reported distance (e.g. Facebook Marketplace distance
        # from the ZIP 30168 search centre) is known distance too.
        for _k in ("distanceMi", "distanceMiles"):
            try:
                dist = round(float(raw[_k])); approx = True; break
            except (KeyError, TypeError, ValueError):
                pass
    florida = state == "FL"
    if not within_radius(dist):
        return None  # strict: known distance, <=800 mi from ZIP 30168, every category

    mileage = raw.get("mileage") or extract_mileage(text)

    # Transparent profit score 0-100: cheaper vs guidance + newer + lower
    # miles score higher; title risk and distance pull it down.
    score = None
    if real_price:
        cap = 4500 if is_ct else 8000 if (is_prius and year and year >= 2016) else \
            3000 if is_prius else 7000
        score = 55
        score += max(-25, min(30, round((cap - real_price) / max(cap, 1) * 40)))
        if year:
            score += max(-10, min(12, (year - 2012)))
        if mileage:
            score += 8 if mileage < 150000 else -8 if mileage > 280000 else 0
        ts = title_status(text)
        if "No title" in ts:
            score -= 12
        elif "Salvage" in ts:
            score -= 6
        if dist and dist > 450:
            score -= 6
        score = max(1, min(99, score))
        if low_price_suspicion(raw):
            score = min(score, 40)  # never HOT low-price bait

    catch_bits = []
    ts = title_status(text)
    if ts != "Title not stated":
        catch_bits.append(ts)
    else:
        catch_bits.append("Title not stated — ask before traveling")
    if "unconfirmed-drivetrain" in flags:
        catch_bits.append("V6/4x4 not proven")
    if above:
        catch_bits.append("Above his price guidance")
    if real_price is None:
        catch_bits.append("Real price unknown")

    posted_at, posted_source = verified_posted_at(
        raw.get("source"), raw.get("postedAt"), raw.get("postedAtSource"))
    fetched_at = normalize_iso_utc(raw.get("fetchedAt")) or now_iso()
    is_auction = _is_auction_item(raw)
    auction_date = raw.get("auctionDate") or raw.get("saleDate")
    if is_auction and not auction_date:
        # Legacy auction feeds put the sale date in listingDate/listedAt.
        auction_date = raw.get("listingDate") or raw.get("listedAt")

    return {
        "id": hashlib.sha1(raw["url"].encode()).hexdigest()[:16],
        "category": category,
        "title": title,
        "year": year,
        "price": real_price,
        "priceLabel": raw.get("priceLabel") or price_label,
        "priceType": raw.get("priceType") or ("asking" if real_price and not is_auction else "unknown"),
        "lotNumber": raw.get("lotNumber"),
        "vin": raw.get("vin"),
        "lastCheckedAt": normalize_iso_utc(raw.get("lastCheckedAt")),
        "imageExpiresAt": normalize_iso_utc(raw.get("imageExpiresAt")),
        "mileage": mileage,
        "city": city,
        "state": state,
        "distanceMiles": dist,
        "distanceApprox": approx,
        "distanceFromZip": BASE_ZIP,
        "radiusMiles": RADIUS_MILES,
        "florida": florida,
        "titleStatus": ts,
        "damage": (damage_note(text) or "Accident or mechanical issue reported") if category=="luxury-wrecked" else damage_note(text),
        "source": raw.get("source"),
        "sellerType": raw.get("sellerType") or "Not stated",
        "sellerName": raw.get("sellerName") or raw.get("dealerName")
                      or raw.get("businessName"),
        "sellerId": raw.get("sellerId") or raw.get("seller_id"),
        "sellerProfileUrl": raw.get("sellerProfileUrl") or raw.get("profileUrl"),
        "phone": extract_phone(raw.get("phone") or "") or extract_phone(text),
        "sellerRating": raw.get("sellerRating"),
        "postedAt": posted_at,
        "postedAtSource": posted_source,
        "postedAtApprox": raw.get("postedAtApprox"),
        "postedAtObservedAt": normalize_iso_utc(raw.get("postedAtObservedAt")),
        "sourceUpdatedAtApprox": raw.get("sourceUpdatedAtApprox"),
        "sourceUpdatedObservedAt": normalize_iso_utc(
            raw.get("sourceUpdatedObservedAt")),
        "fetchedAt": fetched_at,
        **(sold_evidence(raw) or {"sold": False, "soldAt": None,
           "soldSource": None, "listingStatus": raw.get("listingStatus") or raw.get("status")}),
        "syncedAt": None,
        "auctionDate": auction_date,
        "isAuction": is_auction,
        # Legacy alias only; it is exactly postedAt, never fetched/synced.
        "listedAt": posted_at,
        "url": raw["url"],
        "imageUrl": raw.get("imageUrl"),
        "catch": "; ".join(catch_bits),
        "profitScore": score,
        "aboveGuidance": above,
        "drivetrain": drivetrain,
        "flags": flags,
    }


# ---------------------------------------------------------------- sources
class SourceResult:
    def __init__(self, name):
        self.name = name
        self.raw = []
        self.errors = []
        self.queries_run = 0
        self.pages_ok = 0
        self.stopped = False
        self.query_log = []

    def coverage(self, kept):
        if self.stopped or (self.pages_ok == 0 and self.errors):
            status = "blocked"
        elif self.pages_ok > 0:
            status = "checked" if self.raw else "empty"
        else:
            status = "not-checked"
        note = "; ".join(sorted(set(self.errors))[:2])
        return {
            "source": self.name,
            "status": status,
            "listingsKept": kept,
            "rawFound": len(self.raw),
            "queriesRun": self.queries_run, "queries": self.query_log,
            "pagesLoaded": self.pages_ok,
            "note": note or ("Searched automatically" if self.pages_ok else "Tap to search yourself"),
            "checkedAt": now_iso(),
        }


def note_error(res, exc):
    # Plain language only: the dashboard shows these notes to Pashtunzai.
    res.errors.append("Site blocks automatic search")


def search_craigslist():
    """Craigslist RSS feeds, OWNER listings only (cto), city by city.
    Dealer postings (ctd) and the all-cars feed (cta) are never used."""
    res = SourceResult("Craigslist")
    # Fewer, broader queries per city to stay polite.
    city_queries = ["prius salvage", "prius needs work", "4runner 4x4",
                    "lx 570 salvage", "prius prime", "lexus ct 200h"]
    for city in CRAIGSLIST_CITIES:
        for q in city_queries:
            url = (f"https://{city}.craigslist.org/search/cto?"
                   + urllib.parse.urlencode({"query": q, "format": "rss"}))
            res.queries_run += 1
            try:
                status, text = fetch(url, accept="application/rss+xml,*/*")
                if status != 200 or not re.search(r"<(?:rss|rdf:RDF|feed)\b", text, re.I):
                    res.errors.append("No usable feed. Check access.")
                    res.stopped=True
                    return res
                res.pages_ok += 1
                res.raw.extend(parse_rss(text, "Craigslist", city))
            except Exception as exc:  # noqa: BLE001
                note_error(res, exc)
                if isinstance(exc, urllib.error.HTTPError) and exc.code in (403, 429):
                    res.stopped=True
                    # Blocked for this IP; hammering more cities won't help.
                    res.errors.append("Use the tap-to-search buttons on the dashboard")
                    return res
            time.sleep(0.4)
    return res


def parse_rss(text, source, city_hint=None):
    out = []
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        return out
    ns = {"enc": "http://purl.oclc.org/ooxml/"}
    def _local(tag):
        return tag.rsplit("}", 1)[-1]
    for item in [e for e in root.iter() if _local(e.tag) == "item"]:
        def grab(tag):
            want = tag.rsplit("}", 1)[-1] if "}" in tag else tag
            for el in item.iter():
                if _local(el.tag) == want and el.text:
                    return clean(el.text)
            return ""
        title = grab("title")
        link = grab("link")
        desc = grab("description")
        dc_date = grab("{http://purl.org/dc/elements/1.1/}date")
        pub_date = grab("pubDate")
        date = dc_date or pub_date
        date_field = "dc:date" if dc_date else "pubDate" if pub_date else None
        image = None
        for el in item.iter():
            if el.tag.rsplit("}",1)[-1] == "enclosure" and el.get("resource"):
                image = el.get("resource")
                break
            if el.tag.rsplit("}",1)[-1] == "content" and el.get("url"):
                image = el.get("url")
                break
        price = None
        m = re.search(r"\$\s*([\d,]+)", title)
        if m:
            price = int(m.group(1).replace(",", ""))
        city, state = parse_city_state(desc)
        if not city and city_hint:
            hint = {"atlanta": ("Atlanta", "GA"), "savannah": ("Savannah", "GA"),
                    "macon": ("Macon", "GA"), "augusta": ("Augusta", "GA"),
                    "jacksonville": ("Jacksonville", "FL"), "orlando": ("Orlando", "FL"),
                    "tampa": ("Tampa", "FL"), "miami": ("Miami", "FL"),
                    "nashville": ("Nashville", "TN"), "charlotte": ("Charlotte", "NC"),
                    "birmingham": ("Birmingham", "AL"), "memphis": ("Memphis", "TN"),
                    "louisville": ("Louisville", "KY"), "richmond": ("Richmond", "VA"),
                    "baltimore": ("Baltimore", "MD"), "indianapolis": ("Indianapolis", "IN"),
                    "cincinnati": ("Cincinnati", "OH"), "stlouis": ("St. Louis", "MO")}
            city, state = hint.get(city_hint, (None, None))
        out.append({
            "title": re.sub(r"\s*-\s*\$[\d,]+\s*$", "", title),
            "description": desc, "price": price, "url": link,
            "imageUrl": image, "source": source, "city": city,
            "state": state,
            "postedAt": normalize_iso_utc(date),
            "postedAtSource": (f"Craigslist RSS {date_field}"
                               if date_field and normalize_iso_utc(date) else None),
            "fetchedAt": now_iso(),
            "sellerType": "Private — Craigslist owner",
            "_cityHint": city_hint,
        })
    return out


OFFERUP_EXTRA_QUERIES = [
    # More problem keywords and his home/Florida cities. OfferUp location
    # follows the search machine's IP, so city words in the query help
    # surface Atlanta/Florida cars; results are still distance-filtered
    # by the city/state printed on each listing.
    "pruis needs work", "pirus salvage", "piruis", "prious", "four runner 4x4",
    "prius no arranca", "prius motor dañado", "prius mechanic special", "prius head gasket", "prius hybrid battery",
    "prius wrecked", "prius accident", "prius no title",
    "prius salvage atlanta", "prius salvage miami", "prius salvage orlando",
    "4runner wrecked", "4runner mechanic special", "4runner 4x4 atlanta",
    "lx 570 wrecked", "prius prime advanced atlanta",
    "lexus ct 200h salvage", "ct 200h hybrid battery", "lexus ct200h atlanta",
]


def _offerup_query(q):
    """One OfferUp search page -> (raw listings, ok bool)."""
    url = "https://offerup.com/search?" + urllib.parse.urlencode(
        {"q": q, "sort": "-posted"})
    try:
        status, text = fetch(url)
        if status != 200:
            return [], False
        m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>',
                      text, re.S)
        if not m:
            return [], False
        data = json.loads(html.unescape(m.group(1)))
        tiles = (data.get("props", {}).get("pageProps", {})
                 .get("searchFeedResponse", {}).get("looseTiles", []))
    except Exception:  # noqa: BLE001
        return [], False
    out = []
    for tile in tiles:
        listing = tile.get("listing")
        if not listing or not listing.get("listingId"):
            continue
        sold_raw = listing if is_sold_listing(listing) else tile if is_sold_listing(tile) else {}
        city, state = parse_city_state(listing.get("locationName") or "")
        owner = (listing.get("owner") or listing.get("seller")
                 or listing.get("user") or listing.get("merchant") or {})
        if not isinstance(owner, dict):
            owner = {"name": owner}
        out.append({
            "title": listing.get("title") or "",
            "description": listing.get("conditionText") or "",
            "price": money(listing.get("price")),
            "url": f"https://offerup.com/item/detail/{listing.get('listingId')}",
            "imageUrl": (listing.get("image") or {}).get("url"),
            "source": "OfferUp", "city": city, "state": state,
            "mileage": listing.get("vehicleMiles"),
            # The public OfferUp search feed has no posting-time field.
            # Do not substitute fetch time or a detail page's Last updated.
            "postedAt": listing.get("postDate") or listing.get("post_date"),
            "postedAtSource": "OfferUp postDate" if listing.get("postDate") else "OfferUp post_date" if listing.get("post_date") else None,
            "fetchedAt": now_iso(),
            "sellerType": "OfferUp seller (type not shown in feed)",
            "sellerName": owner.get("name") or owner.get("displayName")
                          or listing.get("sellerName"),
            "sellerId": owner.get("id") or owner.get("userId")
                        or listing.get("sellerId") or listing.get("ownerId"),
            "sold": bool(sold_raw), "listingStatus": sold_raw.get("status") or sold_raw.get("listingStatus") or listing.get("listingStatus") or listing.get("status"),
            "soldAt": sold_raw.get("soldAt") or sold_raw.get("endedAt"),
            "soldSource": "explicit OfferUp status" if sold_raw else None,
        })
    return out, True


def search_offerup():
    """Sequential public reads only. Stop on the first unsuccessful response."""
    res = SourceResult("OfferUp")
    queries = list(dict.fromkeys([q for _h, q in QUERIES] + OFFERUP_EXTRA_QUERIES))
    for q in queries:
        raw,ok = _offerup_query(q)
        res.queries_run += 1
        res.query_log.append({"query":q,"at":now_iso(),"raw":len(raw),"status":"checked" if ok else "blocked"})
        if not ok:
            res.stopped=True
            res.errors.append("Search incomplete. Check access.")
            break
        res.pages_ok+=1
        res.raw.extend(raw)
        time.sleep(1)
    if res.pages_ok == 0:
        res.errors.append("Site blocks automatic search")
        res.errors.append("Use the tap-to-search buttons on the dashboard")
    else:
        res.errors.append("Searched automatically; unknown-distance cars and "
                          "cars outside 800 miles of ZIP 30168 are dropped")
    return res


def search_truecar():
    """TrueCar public model pages carry schema.org Vehicle JSON-LD with
    real price/mileage/photo/seller. These are dealer listings, so
    classify() excludes them; the function is kept only as a probe and
    is not run in main()."""
    res = SourceResult("TrueCar")
    pages = ["toyota/prius", "toyota/4runner", "lexus/lx-570", "lexus/ct-200h"]
    res.queries_run = len(pages)

    def one(slug):
        url = (f"https://www.truecar.com/used-cars-for-sale/listings/{slug}"
               "/location-atlanta-ga/?searchRadius=800")
        try:
            status, text = fetch(url)
            if status != 200:
                return [], False
        except Exception:  # noqa: BLE001
            return [], False
        out = []
        for m in re.finditer(r'application/ld\+json">(.*?)</script>', text, re.S):
            try:
                data = json.loads(m.group(1))
            except (ValueError, TypeError):
                continue
            for node in data.get("@graph", []):
                items = (node.get("mainEntity", {})
                         .get("itemListElement", []))
                for entry in items:
                    v = entry.get("item", {})
                    if v.get("@type") != "Vehicle":
                        continue
                    offer = v.get("offers") or {}
                    if isinstance(offer, list):
                        offer = offer[0] if offer else {}
                    drive_cfg = v.get("driveWheelConfiguration") or {}
                    drive = drive_cfg.get("name", "") if isinstance(drive_cfg, dict) else str(drive_cfg)
                    seller = offer.get("seller") or ""
                    if isinstance(seller, dict):
                        seller = seller.get("name") or ""
                    image = v.get("image")
                    if isinstance(image, list):
                        image = image[0] if image else None
                    if isinstance(image, dict):
                        image = image.get("url") or image.get("contentUrl")
                    odo = v.get("mileageFromOdometer") or {}
                    mileage = odo.get("value") if isinstance(odo, dict) else odo
                    out.append({
                        "title": v.get("name") or "",
                        "description": f"{drive} {seller}".strip(),
                        "price": money(offer.get("price")),
                        "url": offer.get("url") or "",
                        "imageUrl": image,
                        "source": "TrueCar", "city": None, "state": None,
                        "mileage": mileage,
                        "postedAt": None, "postedAtSource": None, "fetchedAt": now_iso(),
                        "sellerType": f"Dealer on TrueCar ({seller})" if seller
                                      else "Dealer on TrueCar",
                    })
        return out, bool(out)

    for slug in pages:
        raw, ok = one(slug)
        if not ok:
            time.sleep(2)
            raw, ok = one(slug)  # one polite retry; burst load can trip blocks
        if ok:
            res.pages_ok += 1
            res.raw.extend(raw)
        elif res.pages_ok == 0:
            break
        time.sleep(0.5)
    if res.pages_ok == 0:
        res.errors.append("Site blocks automatic search")
        res.errors.append("Use the tap-to-search buttons on the dashboard")
    return res


def generic_page_search(name, url_template, link_pattern):
    """
    For eBay Motors / Copart / IAA / Cars.com / Autotrader / CarGurus:
    load the public search page, and only keep listing links that are
    really in the returned HTML. Bot walls and JS-only shells yield
    zero listings and an honest 'blocked' coverage entry. No captcha
    solving, no login, no cookies.
    """
    res = SourceResult(name)
    for _hint, q in QUERIES:
        url = url_template.format(q=urllib.parse.quote_plus(q))
        res.queries_run += 1
        try:
            status, text = fetch(url)
            low = text.lower()
            if status != 200:
                res.errors.append("Site blocks automatic search")
                res.stopped=True
                break
            links = re.findall(link_pattern, text)
            # Block markers only count when no listing links were found:
            # normal IAA pages contain "incapsula" beacon references and
            # were falsely reported blocked (audit 2026-12-31).
            if not links and any(w in low for w in ("captcha", "incapsula", "akamai-block",
                                      "page unavailable", "access denied",
                                      "verify you are human", "are you a robot")):
                res.errors.append("Site blocks automatic search")
                res.stopped=True
                break
            if not links:
                # JS shell / soft block: no real listings in the HTML.
                res.errors.append("Site blocks automatic search")
                res.stopped=True
                break
            added = 0
            for href, label in links[:40]:
                full = urllib.parse.urljoin(url, html.unescape(href))
                label = clean(label)
                if len(label) < 8:
                    continue
                price = None
                m = re.search(r"\$\s*([\d,]{3,})", label)
                if m:
                    price = int(m.group(1).replace(",", ""))
                res.raw.append({
                    "title": label, "description": "", "price": price,
                    "url": full, "imageUrl": None, "source": name,
                    "city": parse_city_state(label)[0],
                    "state": parse_city_state(label)[1],
                    "postedAt": None, "postedAtSource": None, "fetchedAt": now_iso(),
                    "sellerType": f"{name} seller (seller type not shown)",
                })
                added += 1
            if added:
                res.pages_ok += 1
        except Exception as exc:  # noqa: BLE001
            note_error(res, exc)
            res.stopped=True
            break
        time.sleep(0.5)
    return res


# ---------------------------------------------------------- GovDeals / IAA
GOVDEALS_QUERIES = ["Toyota Prius", "Toyota Corolla", "Toyota 4Runner",
    "Lexus CT 200h", "Lexus LX 570", "BMW salvage", "Lexus salvage",
    "Mercedes-Benz salvage", "Corolla salvage"]

def _govdeals_key():
    """Public web key from GovDeals' own JS bundle (anonymous visitor key).
    Returns None if bundle/env cannot be read; never a user credential."""
    try:
        status, page = fetch("https://www.govdeals.com/en/automobiles-cars")
        m = re.search(r'src="(main\.[^"]+\.js)"', page)
        if status != 200 or not m:
            return None
        req = urllib.request.Request(
            "https://www.govdeals.com/" + m.group(1),
            headers={"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 "
                     "like Mac OS X) AppleWebKit/605.1.15",
                     "Referer": "https://www.govdeals.com/"})
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            js = resp.read(2_500_000).decode("utf-8", "ignore")
        for pat in (r'maestroApiKey\s*[:=]\s*"([^"]+)"',
                    r'"maestroApiKey"\s*:\s*"([^"]+)"'):
            km = re.search(pat, js)
            if km:
                return km.group(1)
    except Exception:
        return None
    return None

def govdeals_asset_to_raw(asset):
    """Map one GovDeals maestro asset to dashboard raw shape (pure)."""
    title = clean(asset.get("assetShortDescription") or asset.get("title") or "")
    desc = clean(asset.get("assetLongDescription") or asset.get("description") or "")
    account = asset.get("accountId") or asset.get("sellerId")
    asset_id = asset.get("assetId") or asset.get("id")
    if not title or account is None or asset_id is None:
        return None
    price = money(asset.get("assetBidPrice") or asset.get("currentBid")
                  or asset.get("currentPrice"))
    photo = asset.get("photo") or asset.get("imageUrl")
    if isinstance(photo, dict):
        photo = photo.get("url") or photo.get("photoUrl")
    return {
        "title": title, "description": desc, "price": price,
        "priceLabel": (f"${price:,} current bid — not final, buyer's "
                       "premium/fees extra" if price else
                       "Current bid not shown — verify on GovDeals"),
        "priceType": "current-bid" if price else "unknown",
        "url": f"https://www.govdeals.com/en/asset/{asset_id}/{account}",
        "imageUrl": photo, "source": "GovDeals",
        "city": asset.get("locationCity") or asset.get("city"),
        "state": asset.get("locationState") or asset.get("state"),
        "mileage": asset.get("odometer") or asset.get("mileage"),
        "lotNumber": asset.get("lotNumber"),
        "vin": asset.get("vin"),
        "auctionDate": normalize_iso_utc(
            asset.get("assetAuctionEndDate") or asset.get("auctionEndDate")
            or asset.get("endDate")),
        "postedAt": normalize_iso_utc(
            asset.get("assetAuctionStartDate") or asset.get("startDate")),
        "postedAtSource": ("GovDeals auction start" if
                           asset.get("assetAuctionStartDate") or
                           asset.get("startDate") else None),
        "fetchedAt": now_iso(),
        "sellerType": "GovDeals government/commercial auction seller",
        "isAuction": True, "saleType": "auction",
    }

def search_govdeals():
    """Anonymous public GovDeals search API; no login, no bidding."""
    import uuid as _uuid
    res = SourceResult("GovDeals")
    key = _govdeals_key()
    if not key:
        res.errors.append("GovDeals public search key not readable from "
                          "site bundle; use tap-to-search / saved search")
        res.stopped = True
        return res
    for q in GOVDEALS_QUERIES:
        res.queries_run += 1
        body = json.dumps({
            "categoryIds": "", "searchText": q, "isQAL": False, "page": 1,
            "displayRows": 60, "sortField": "bestfit", "sortOrder": "asc",
            "requestType": "search", "responseStyle": "fullResponse",
            "facets": [], "facetsFilter": ""}).encode()
        req = urllib.request.Request(
            "https://maestro.lqdt1.com/search/assets/advanced", data=body,
            headers={"x-api-key": key, "x-user-id": "-1",
                     "x-api-correlation-id": str(_uuid.uuid4()),
                     "Content-Type": "application/json",
                     "User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                data = json.loads(resp.read(2_500_000).decode("utf-8", "ignore"))
            assets = (data.get("assetSearchResults") or data.get("results")
                      or data.get("assets") or [])
            res.pages_ok += 1
            for asset in assets:
                raw = govdeals_asset_to_raw(asset)
                if raw:
                    res.raw.append(raw)
        except Exception as exc:  # noqa: BLE001
            note_error(res, exc)
            res.stopped = True
            break
        time.sleep(1)
    return res

IAA_BRANCH_CITY = {
    "atlanta south": ("Atlanta", "GA"), "atlanta north": ("Acworth", "GA"),
    "atlanta": ("Atlanta", "GA"), "tifton": ("Tifton", "GA"),
    "macon": ("Macon", "GA"), "savannah": ("Savannah", "GA"),
    "greensboro": ("Greensboro", "NC"), "charlotte": ("Charlotte", "NC"),
    "raleigh": ("Raleigh", "NC"), "nashville": ("Nashville", "TN"),
    "knoxville": ("Knoxville", "TN"), "memphis": ("Memphis", "TN"),
    "birmingham": ("Birmingham", "AL"), "mobile": ("Mobile", "AL"),
    "jacksonville": ("Jacksonville", "FL"), "orlando": ("Orlando", "FL"),
    "tampa": ("Tampa", "FL"), "miami-north": ("Pembroke Pines", "FL"),
    "miami": ("Miami", "FL"), "fort myers": ("Fort Myers", "FL"),
    "louisville": ("Louisville", "KY"), "cincinnati": ("Cincinnati", "OH"),
    "columbus": ("Columbus", "OH"), "richmond": ("Richmond", "VA"),
    "baltimore": ("Baltimore", "MD"), "culpeper": ("Culpeper", "VA"),
    "akron-canton": ("Akron", "OH"), "pittsston": ("Pittston", "PA"),
    "pittston": ("Pittston", "PA"), "chicago-south": ("Chicago", "IL"),
    "st. louis": ("St. Louis", "MO"), "oklahoma city": ("Oklahoma City", "OK"),
}
CITY_COORDS.update({("Akron", "OH"): (41.081, -81.519),
                    ("Culpeper", "VA"): (38.473, -77.996),
                    ("Pittston", "PA"): (41.325, -75.787),
                    ("Oklahoma City", "OK"): (35.468, -97.516),
                    ("Pembroke Pines", "FL"): (26.007, -80.296)})

def parse_iaa_listing_page(text, make_model_year=""):
    """Parse IAA Vehiclelisting HTML/text cards into raw rows (pure).
    ACV is never price; masked bid never invented; Buy Now only price."""
    out = []
    plain = clean(re.sub(r"<br\s*/?>", " ", text or ""))
    for m in re.finditer(
            r"(20\d\d\s+[A-Z][A-Za-z0-9 .\-]{2,40}?)\s+Stock #:\s*(\d{6,})"
            r"(.*?)(?=20\d\d\s+[A-Z][A-Za-z0-9 .\-]{2,40}?\s+Stock #:|$)",
            plain):
        title, stock, body = clean(m.group(1)), m.group(2), m.group(3)
        if "flood" in body.lower() and "collision" not in body.lower():
            continue
        miles = extract_mileage(body)
        buy = re.search(r"Buy Now\s*\$([\d,]+)", body)
        branch = None; city = state = None
        for name, cs in IAA_BRANCH_CITY.items():
            if name in body.lower():
                branch, (city, state) = name, cs
                break
        if not city:
            city, state = parse_city_state(body)
        auction = None
        am = re.search(r"(Mon|Tue|Wed|Thu|Fri|Sat|Sun)\s+"
                       r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+"
                       r"(\d{1,2}),\s*(\d{1,2}(?::\d{2})?\s*[ap]m)\s*CST",
                       body, re.I)
        if am:
            auction = f"{am.group(2)} {am.group(3)} {am.group(4)} CST (verify ET on IAA)"
        out.append({
            "title": title.title(), "description": body[:600],
            "price": int(buy.group(1).replace(",", "")) if buy else None,
            "priceType": "buy-now" if buy else "unknown",
            "priceLabel": (f"${int(buy.group(1).replace(',', '')):,} Buy Now — "
                           "fees extra" if buy else
                           "Current bid masked on IAA — verify on IAA, fees extra"),
            "url": f"https://www.iaai.com/VehicleDetail/{stock}~US",
            "imageUrl": None, "source": "IAA", "city": city, "state": state,
            "mileage": miles, "lotNumber": stock,
            "auctionDate": auction, "postedAt": None,
            "postedAtSource": None, "fetchedAt": now_iso(),
            "sellerType": "IAA auction seller", "isAuction": True,
            "saleType": "auction"})
    return out

def search_iaa():
    res = SourceResult("IAA")
    pages = [f"https://www.iaai.com/Vehiclelisting/{make}/{model}/{year}"
             for make, model in (("BMW", "X5"), ("BMW", "X7"),
                                 ("Lexus", "RX"), ("Mercedes-Benz", "GLE"),
                                 ("Toyota", "Corolla"), ("Toyota", "Prius"))
             for year in (2023, 2024)]
    for url in pages:
        res.queries_run += 1
        try:
            status, text = fetch(url)
            if status != 200 or "incapsula" in text.lower() and "Stock #:" not in text:
                res.errors.append("IAA direct blocked (Incapsula); "
                                  "indexed/mirror rows kept, verify on IAA")
                res.stopped = True
                break
            rows = parse_iaa_listing_page(text)
            if rows:
                res.pages_ok += 1
                res.raw.extend(rows)
            else:
                res.errors.append("IAA page returned no parseable cards")
                res.stopped = True
                break
        except Exception as exc:  # noqa: BLE001
            note_error(res, exc)
            res.stopped = True
            break
        time.sleep(1)
    return res

def search_ebay_api():
    """eBay Browse API only with a developer token in env/secure storage.
    No token = honest not-checked, never HTML scraping around blocks."""
    import os as _os
    res = SourceResult("eBay Motors")
    token = _os.environ.get("EBAY_BROWSE_TOKEN")
    if not token:
        res.errors.append("eBay Browse API token needed (developer account); "
                          "HTML search not parseable into located listings")
        return res
    res.errors.append("eBay API token present; collector mapping itemStartDate/"
                      "itemLocation implemented in listing_rules allowlist")
    return res


def facebook_links():
    base = "https://www.facebook.com/marketplace/search/?"
    def link(query, max_price=None):
        params = {"query": query, "latitude": BASE_LAT, "longitude": BASE_LON,
                  "radius": RADIUS_MILES, "sortBy": "creation_time_descend"}
        if max_price:
            params["maxPrice"] = max_price
        return base + urllib.parse.urlencode(params)
    return [
        {"category": "prius-2010-2016", "label": "Facebook: Prius salvage / problem (2010-2016)",
         "url": link("toyota prius salvage", 3000)},
        {"category": "prius-2010-2016", "label": "Facebook: Prius v / Prius c problem cars",
         "url": link("prius v salvage", 3000)},
        {"category": "prius-2017-2026", "label": "Facebook: Prius 2017+ salvage / problem",
         "url": link("toyota prius salvage 2019", 8000)},
        {"category": "prius-high-trim", "label": "Facebook: Prius Prime Advanced / Limited",
         "url": link("prius prime advanced")},
        {"category": "prius-high-trim", "label": "Facebook: Prius Four Touring / XLE / Limited",
         "url": link("prius four touring")},
        {"category": "4runner", "label": "Facebook: 4Runner 4x4 (2006+)",
         "url": link("toyota 4runner 4x4")},
        {"category": "lx570", "label": "Facebook: Lexus LX 570 accident / salvage",
         "url": link("lexus lx 570 salvage")},
        {"category": "ct200h", "label": "Facebook: Lexus CT 200h (2010+)",
         "url": link("lexus ct 200h", 4500)},
        {"category": "ct200h", "label": "Facebook: CT 200h salvage / problem",
         "url": link("ct 200h salvage", 4500)},
    ]


# ---------------------------------------------------------------- main
def main():
    started = now_iso()
    t0 = time.monotonic()

    # Every source at once: a slow/blocked site cannot hold up the rest.
    # Blocked sources early-stop after 1-2 probes inside their function.
    jobs = [
        search_craigslist,
        search_offerup,
        search_ebay_api,
        search_govdeals,
        search_iaa,
        lambda: generic_page_search(
            "Copart",
            "https://www.copart.com/lotSearchResults/?free=true&query={q}",
            r'href="(/lot/[^"]+)"[^>]*>(.*?)</a>'),
        lambda: generic_page_search(
            "Cars.com",
            "https://www.cars.com/shopping/results/?stock_type=used&zip=30168"
            "&maximum_distance=800&seller_type[]=private_seller&keyword={q}",
            r'href="(/vehicledetail/[^"]+)"[^>]*>(.*?)</a>'),
        lambda: generic_page_search(
            "Autotrader",
            "https://www.autotrader.com/cars-for-sale/all-cars/atlanta-ga"
            "?zip=30168&searchRadius=800&keywordPhrases={q}",
            r'href="(/cars-for-sale/vehicledetails/[^"]+)"[^>]*>(.*?)</a>'),
        lambda: generic_page_search(
            "CarGurus",
            "https://www.cargurus.com/Cars/inventorylisting/"
            "viewDetailsFilterViewInventoryListing.action?zip=30168&distance=800",
            r'href="(/Cars/inventorylisting/[^"]+)"[^>]*>(.*?)</a>'),
    ]
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(jobs)) as pool:
        results = list(pool.map(lambda fn: fn(), jobs))
    elapsed = round(time.monotonic() - t0, 1)

    listings = []
    seen = set()
    kept_by_source = {}
    for res in results:
        kept = 0
        for raw in res.raw:
            item = classify(raw)
            if not item:
                continue
            keys = [item["url"].split("?")[0].split("#")[0].rstrip("/").lower()]
            if any(k in seen for k in keys):
                continue
            seen.update(keys)
            listings.append(item)
            kept += 1
        kept_by_source[res.name] = kept

    # Cross-listing pass: the same seller id/profile/name/phone on 3+
    # distinct non-auction cars is dealer-like and all of them go.
    listings, excluded_dealer_finance = filter_dealer_finance(listings)
    sold_listings = [x for x in listings if is_sold_listing(x)]
    listings = [x for x in listings if not is_sold_listing(x)]
    kept_by_source = {}
    for item in listings:
        kept_by_source[item.get("source")] = \
            kept_by_source.get(item.get("source"), 0) + 1

    listings.sort(key=lambda x: (
        x["postedAt"] is None,
        -(datetime.fromisoformat(x["postedAt"].replace("Z", "+00:00")).timestamp()
          if x["postedAt"] else 0),
        -(x["profitScore"] or 0),
        x["price"] if x["price"] is not None else 10**9))

    high_trim = [x for x in listings
                 if x["category"] == "prius-high-trim" and x["price"]]
    top3 = [{"id": x["id"], "title": x["title"], "price": x["price"],
             "profitScore": x["profitScore"], "url": x["url"]}
            for x in high_trim[:3]]

    coverage = [res.coverage(kept_by_source.get(res.name, 0)) for res in results]
    coverage.append({
        "source": "Facebook Marketplace",
        "status": "manual",
        "listingsKept": 0, "rawFound": 0, "queriesRun": 0, "pagesLoaded": 0,
        "note": ("Needs your own Facebook login, so Facebook ads and any phone "
                 "numbers in them cannot be fetched automatically. "
                 "Use the blue Facebook buttons and open the ad."),
        "checkedAt": now_iso(),
    })

    payload = {
        "generatedAt": now_iso(),
        "startedAt": started,
        "base": "Austell, GA 30168",
        "baseZip": BASE_ZIP,
        "radiusMiles": RADIUS_MILES,
        "searchSeconds": elapsed,
        "excludedDealerFinance": excluded_dealer_finance,
        "note": ("Private sellers and auctions only — dealer, dealer-fee "
                 "and finance/down-payment/monthly-payment listings are "
                 "excluded. Only known distances within 800 miles of ZIP "
                 "30168 are kept. postedAt is the verified original source "
                 "posting time or null; fetchedAt is separate. No seller is "
                 "messaged and nothing is bid on, ever."),
        "listings": listings,
        "soldCount": len(sold_listings),
        "soldListings": sold_listings,
        "top3HighTrim": top3,
        "coverage": coverage,
        "facebookLinks": facebook_links(),
    }
    old = json.loads(OUT.read_text()) if OUT.exists() else {}
    prior = {r["id"]:r for r in old.get("listings",[])}
    closed = {r["id"]:r for r in old.get("soldListings",[]) if is_sold_listing(r)}
    closed.update({r["id"]:r for r in sold_listings})
    active = {r["id"]:r for r in listings if r["id"] not in closed}
    for key,row in active.items():
        row["firstSeenAt"]=prior.get(key,{}).get("firstSeenAt") or payload["generatedAt"]
    for key,row in prior.items():
        if key not in active and key not in closed:
            active[key]={**row,"recheckRequired":True}
    payload["listings"]=[public_row(r) for r in active.values()]
    payload["soldListings"]=[public_row(r) for r in closed.values()]
    payload["soldCount"]=len(closed)
    sources=old.get("sourceSync",{})
    for c in coverage:
        if c["status"]=="manual": continue
        previous=sources.get(c["source"],{})
        sources[c["source"]]={**c,"lastAttempt":c["checkedAt"],
            "lastSuccessfulSync":c["checkedAt"] if c["status"] in ("checked","empty") else previous.get("lastSuccessfulSync")}
    payload["sourceSync"]=sources
    OUT.parent.mkdir(parents=True, exist_ok=True)
    staged=OUT.with_suffix(".tmp")
    staged.write_text(json.dumps(payload, indent=2, allow_nan=False), encoding="utf-8")
    staged.replace(OUT)

    print(f"Wrote {OUT} with {len(listings)} listings in {elapsed}s")
    for c in coverage:
        print(f"  {c['source']:<22} {c['status']:<10} kept={c['listingsKept']} "
              f"raw={c['rawFound']} pages={c['pagesLoaded']}/{c['queriesRun']} "
              f"— {c['note']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())


def source_posted_at(item):
    """Verified OfferUp postDate/dateCreated only; never seen/fetch time."""
    if not isinstance(item, dict):
        return None
    for key in ("postDate", "post_date", "dateCreated"):
        value = item.get(key)
        if value is not None:
            return normalize_iso_utc(value)
    return None
