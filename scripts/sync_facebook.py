#!/usr/bin/env python3
"""Convert Muse Vehicle Dashboard listlistings output into data/facebook.json.

Usage:
  python3 scripts/sync_facebook.py <listlistings-output.json> [data/facebook.json]
  cat output.json | python3 scripts/sync_facebook.py - [data/facebook.json]

The input may be the full artifact tool result ({"data": {"listings": [...]}}),
the data object itself, or a bare list of listings. Cars from ALL Muse
dashboard sources are kept (Facebook, Copart, IAA, Craigslist, OfferUp,
eBay Motors, Cars.com, Autotrader, CarGurus, etc.). No credentials are
read or stored; seller phone numbers are copied only when the Muse
dashboard already captured one from the ad. Never messages sellers,
never bids.
"""
import hashlib
import json
import re
import sys
from datetime import datetime, timezone, date
from pathlib import Path

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent))
from listing_rules import (BASE_ZIP, RADIUS_MILES, haversine_miles, parts_reason, low_price_suspicion,
                           is_part_out_vehicle, PART_OUT_LABEL,
                           is_sold_listing, normalize_iso_utc, now_iso, sold_evidence,
                           verified_posted_at, within_radius)
from search import CITY_COORDS
from listing_rules import stable_keys, public_row, wrecked_match
import tempfile

MIN_YEAR = 2006  # Peace: "I don't buy less than 2006 year"

CATEGORY_MAP = {
    "prius_early": "prius-2010-2016",
    "prius_late": "prius-2017-2026",
    "prius_high_trim": "prius-high-trim",
    "runner4": "4runner",
    "lx570": "lx570",
    "ct200h": "ct200h",
    "ct_200h": "ct200h",
    "lexus_ct200h": "ct200h",
    "lexus_ct_200h": "ct200h",
}


def category_for(item):
    """CT 200h (2010+) always lands in its own category, whatever the
    Muse dashboard called it; other categories map as before."""
    title = str(item.get("title") or "").lower()
    raw = str(item.get("category") or "")
    if re.search(r"\baccord\b", title) or "accord" in raw:
        return "accord-removed"
    if raw == "luxury-wrecked" or wrecked_match(title, " ".join(str(item.get(k) or "") for k in ("title","description","damage","problem","titleStatus")), year_of(item)):
        # 2022-2027 BMW/Lexus/Mercedes/Corolla wrecked/engine-problem
        # tab; never refiled into CT 200h or another model category.
        return "luxury-wrecked"
    if re.search(r"\bct\s?200h\b", title) or "ct200h" in raw.replace("_", "").replace("-", ""):
        try:
            year = int(item.get("year"))
        except (TypeError, ValueError):
            year = None
        if year is None or year >= 2010:
            return "ct200h"
    return CATEGORY_MAP.get(raw, item.get("category"))


def year_of(item):
    """Verified model year from year field/title; leading 2-digit shorthand
    (e.g. "01 4Runner" = 2001) counts, truly unknown returns None."""
    try:
        y = int(item.get("year"))
        if 1900 <= y <= 2100:
            return y
    except (TypeError, ValueError):
        pass
    title = str(item.get("title") or "")
    m = re.search(r"\b(19\d\d|20\d\d)\b", title)
    if m:
        return int(m.group(1))
    m = re.match(r"\s*['’]?(\d{2})\b", title)
    if m:
        yy = int(m.group(1))
        return 1900 + yy if yy >= 50 else 2000 + yy
    return None


def valid_phone(raw):
    if not raw:
        return None
    digits = re.sub(r"\D", "", str(raw))
    if len(digits) == 11 and digits.startswith("1"):
        digits = digits[1:]
    if len(digits) != 10:
        return None
    area, exch, rest = digits[:3], digits[3:6], digits[6:]
    if area[0] in "01" or exch[0] in "01":
        return None
    if exch == "555" and rest.startswith("01"):  # fictional 555-01xx
        return None
    if len(set(digits)) == 1:
        return None
    return f"{area}-{exch}-{rest}"


def dollars(cents):
    try:
        return None if cents is None else round(float(cents) / 100)
    except (TypeError, ValueError):
        return None


def public_image(item):
    """First public http(s) photo URL; Muse-internal ./blobs paths dropped."""
    candidates = [item.get("photoUrl"), item.get("imageUrl"), item.get("photo"),
                  item.get("image"), item.get("thumbnailUrl"), item.get("thumbnail")]
    for key in ("photos", "images"):
        value = item.get(key)
        if isinstance(value, list):
            candidates.extend(
                v.get("url") or v.get("photoUrl") if isinstance(v, dict) else v
                for v in value)
    for candidate in candidates:
        if candidate and str(candidate).startswith(("http://", "https://")):
            return str(candidate)
    return None


AUCTION_SOURCES = ("Copart", "IAA", "SCA", "AutoBidMaster", "A Better Bid", "RideSafely", "GovDeals")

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
    return re.sub(r"\s+", " ", " ".join(parts)).strip().lower()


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
    phone = valid_phone(item.get("phone"))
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


def source_name(item):
    raw = str(item.get("sourceName") or item.get("source") or "Muse dashboard").strip()
    return re.sub(r"\s*\(synced from Muse\)\s*$", "", raw).strip()


def lot_number(item, url):
    for key in ("lotNumber", "lot", "lotId", "stockNumber"):
        if item.get(key):
            return str(item[key])
    m = (re.search(r"/marketplace/item/(\d+)", url)
         or re.search(r"/lot/(?:iaai-|copart-)?(\d+)", url)
         or re.search(r"/cars-for-sale/(\d+)-", url)
         or re.search(r"[?&](?:lot|lotNumber)=(\d+)", url))
    return m.group(1) if m else None


def official_auction_url(src, lot, url):
    """Actual bidding-site lot page for Copart/IAA when the lot/stock
    number is known. Copart: copart.com/lot/<lot>. IAA (verified
    format): iaai.com/VehicleDetail/<stock>~US. Mirror pages
    (salvageautosauction, autobidmaster, usaauto.lt, ...) are kept
    only as a secondary link, never the primary."""
    if not lot or not str(lot).isdigit():
        return None
    s = str(src or "").lower()
    u = str(url or "").lower()
    if s.startswith("copart") or "copart-" in u or "copart.com" in u:
        return f"https://www.copart.com/lot/{lot}"
    if s.startswith("iaa") or "iaai-" in u or "iaai.com" in u:
        return f"https://www.iaai.com/VehicleDetail/{lot}~US"
    return None



def _distance_miles(item):
    """Known distance from ZIP 30168, or None.

    Prefer coordinates/city recomputation. A stored distance is trusted
    only when the Muse export explicitly says it was measured from ZIP
    30168; legacy South Fulton distances are not reused.
    """
    for lat_key, lon_key in (("latitude", "longitude"), ("lat", "lon"),
                             ("locationLat", "locationLon")):
        dist = haversine_miles(item.get(lat_key), item.get(lon_key))
        if dist is not None:
            return dist
    city, state = item.get("city"), item.get("state")
    if city and state and (city, state) in CITY_COORDS:
        lat, lon = CITY_COORDS[(city, state)]
        return haversine_miles(lat, lon)
    for key in ("distanceMi",):
        try:
            return float(item[key])
        except (KeyError, TypeError, ValueError):
            pass
    basis = str(item.get("distanceFromZip") or item.get("distanceBasisZip")
                or item.get("distanceZip") or "")
    if basis == BASE_ZIP:
        for key in ("distanceMiles", "distanceMi", "distance"):
            try:
                return float(str(item[key]).split()[0].replace(",", ""))
            except (KeyError, TypeError, ValueError, IndexError):
                pass
    return None


def _posted_fields(item, src, is_auction):
    """Verified original posting time; never fetch/sync/seen/sale time."""
    posted, provenance = verified_posted_at(
        src, item.get("postedAt"), item.get("postedAtSource"))
    if posted:
        return posted, provenance
    # Legacy Muse rows: Facebook listingDate was verified against
    # Marketplace listing_created_at.utc/creation_date. Other legacy
    # listingDate values have no provenance (OfferUp date-only values and
    # auction sale dates especially) and must remain null.
    if src.lower().startswith("facebook") and not is_auction:
        for key, prov in (("listing_created_at_utc", "Facebook Marketplace listing_created_at.utc"),
                          ("creation_date", "Facebook Marketplace creation_date"),
                          ("created_time", "Facebook Marketplace created_time"),
                          ("listingDate", "Facebook Marketplace listing_created_at.utc")):
            posted = normalize_iso_utc(item.get(key))
            if posted:
                return posted, prov
    if src.lower().startswith("offerup") and not is_auction:
        for key in ("postDate", "post_date", "dateCreated"):
            posted = normalize_iso_utc(item.get(key))
            if posted:
                return posted, f"OfferUp {key}"
    return None, None


def _eligibility_reason(item, row):
    text = " ".join(str(v or "") for v in (
        item.get("title"), item.get("damage"), item.get("catchText"),
        item.get("profitNote"), item.get("titleStatus"), row.get("catch"),
        row.get("damage"), row.get("titleStatus"), row.get("priceLabel"))).lower()
    if re.search(r"not a car sale|service ad|official copart lot returned 404|"
                 r"lot reported gone/404|ended/removed", text):
        return "dead/service listing"
    if "certificate of destruction" in text:
        return "certificate of destruction"
    if row.get("category") == "accord-removed":
        return "Accord removed by owner"
    _y = year_of(row)
    if _y is not None and _y < MIN_YEAR:
        return f"model year {_y} before {MIN_YEAR} minimum"
    if row.get("category") == "lx570" and not row.get("isAuction") \
            and re.search(r"very clean|good tires", text) \
            and not re.search(r"accident|wreck|front end|rear end|collision|flood|"
                              r"non[- ]running|engine issue", text):
        return "LX 570 without accident evidence"
    try:
        year = int(row.get("year"))
    except (TypeError, ValueError):
        year = None
    if row.get("category") == "4runner" and year and row.get("price") \
            and "unconfirmed" in str(row.get("drivetrain") or "").lower() \
            and ((year >= 2018 and row["price"] < 6000)
                 or (year >= 2014 and row["price"] < 4000)):
        return "suspicious late-model 4Runner bait price"
    if row.get("isAuction"):
        timed = re.search(r"(20\d\d-\d\d-\d\d)\s+(\d{1,2}):(\d\d)\s*"
                          r"(EST|EDT|CST|CDT|MST|MDT|PST|PDT)", text, re.I)
        if timed:
            offsets = {"EST":"-05:00","EDT":"-04:00","CST":"-06:00","CDT":"-05:00",
                       "MST":"-07:00","MDT":"-06:00","PST":"-08:00","PDT":"-07:00"}
            moment = datetime.fromisoformat(
                f"{timed.group(1)}T{int(timed.group(2)):02d}:{timed.group(3)}:00"
                f"{offsets[timed.group(4).upper()]}")
            if moment < datetime.now(timezone.utc):
                return "past auction"
    if row.get("isAuction") and row.get("auctionDate"):
        raw = str(row["auctionDate"])
        try:
            if "T" in raw:
                moment = datetime.fromisoformat(raw.replace("Z", "+00:00"))
                if moment.tzinfo is None:
                    moment = moment.replace(tzinfo=timezone.utc)
                if moment < datetime.now(timezone.utc):
                    return "past auction"
            elif date.fromisoformat(raw[:10]) < datetime.now().date():
                return "past auction"
        except ValueError:
            pass
    return None


def _clean_catch(row):
    catch = str(row.get("catch") or "")
    if row.get("phone"):
        catch = re.sub(r"[^.;]*\bno phone\b[^.;]*(?:[.;]\s*)?", "", catch, flags=re.I)
    if row.get("imageUrl"):
        catch = re.sub(r"[^.;]*\bphoto not captured\b[^.;]*(?:[.;]\s*)?", "", catch, flags=re.I)
    catch = re.sub(r"[^.;]*(?:beyond ~?600 mi|~?\d{3,4} mi from (?:you|South Fulton))[^.;]*(?:[.;]\s*)?", "", catch, flags=re.I)
    return re.sub(r"\s{2,}", " ", catch).strip()


def convert(item, synced_at=None):
    url = item.get("url") or ""
    src = source_name(item)
    slug = re.sub(r"[^a-z0-9]+", "-", src.lower()).strip("-") or "muse"
    lot = lot_number(item, url)
    official = official_auction_url(src, lot, url)
    mirror = url if official and url and url != official else None
    lid = f"{slug}-" + (lot if lot else hashlib.sha1(url.encode()).hexdigest()[:16])
    # Preserve a stable existing id (e.g. OfferUp rows whose URL gained a
    # trailing slash) so HOT-deal/alert references do not drift.
    if str(item.get("id") or "").startswith(slug + "-"):
        lid = str(item["id"])
    is_auction = src.lower().startswith(tuple(a.lower() for a in AUCTION_SOURCES)) or bool(item.get("isAuction"))
    image = public_image(item)  # photoUrl first; internal blob paths dropped
    price = dollars(item.get("priceCents"))
    if price is None and item.get("price") is not None:
        try:
            price = round(float(str(item["price"]).replace("$", "").replace(",", "").split()[0]))
        except (TypeError, ValueError, IndexError):
            price = None
    if price is not None and price <= 0:
        price = None
    label = str(item.get("priceLabel") or "").strip()
    if label.lower() in ("asking price", "asking"):
        label = ""
    if price and "$" not in label:
        label = f"${price:,}" + (f" · {label}" if label else "")
    synced_at = normalize_iso_utc(synced_at) or now_iso()
    distance = _distance_miles(item)
    if not within_radius(distance):
        return None
    posted_at, posted_source = _posted_fields(item, src, is_auction)
    if posted_at and posted_at > now_iso():
        posted_at, posted_source = None, None
    fetched_at = (normalize_iso_utc(item.get("fetchedAt"))
                  or normalize_iso_utc(item.get("lastSeenAt"))
                  or normalize_iso_utc(item.get("firstSeenAt")))
    auction_date = (item.get("auctionDate") or item.get("saleDate")
                    or (item.get("listingDate") if is_auction else None))
    flags = [str(f) for f in item.get("flags") or []
             if isinstance(f, str) and f.strip()][:4]
    if item.get("status") == "unchecked":
        flags.append("Synced from Muse — confirm still available")
    if is_auction and not any("bid only if you decide" in f for f in flags):
        flags.append("Auction — bid only if you decide; fees/tow extra")
    if item.get("drivetrain") and "unconfirmed" in str(item["drivetrain"]).lower():
        flags.append("V6/4x4 not proven")
    year = year_of(item)
    if year is None:
        flags.append(f"Year unknown — verify {MIN_YEAR} or newer before buying")
    category = category_for(item)
    if category == "prius-high-trim" and is_auction:
        category = "prius-2017-2026"  # high-trim section is private-seller only
    return {
        "id": lid,
        "category": category,
        "title": item.get("title") or f"{src} listing",
        "year": year,
        "price": price,
        "priceLabel": label or (f"${price:,}" if price else "Price not stated — ask seller"),
        "mileage": item.get("mileage"),
        "city": item.get("city"),
        "state": item.get("state"),
        "distanceMiles": distance,
        "distanceApprox": True,
        "distanceFromZip": BASE_ZIP,
        "radiusMiles": RADIUS_MILES,
        "florida": item.get("state") == "FL",
        "titleStatus": item.get("titleStatus") or "Title not stated",
        "damage": item.get("damage") or "Not stated",
        "source": f"{src} (synced from Muse)",
        "sourceName": src,
        "lotNumber": lot,
        "auctionDate": auction_date,
        "isAuction": is_auction,
        "saleType": "auction" if is_auction else "nonauction",
        "sellerType": item.get("sellerType") or "Not stated",
        "sellerName": item.get("sellerName") or item.get("dealerName")
                      or item.get("businessName"),
        "sellerId": item.get("sellerId") or item.get("seller_id"),
        "sellerProfileUrl": item.get("sellerProfileUrl") or item.get("profileUrl"),
        "phone": valid_phone(item.get("phone")),
        "sellerRating": item.get("sellerRating"),
        "postedAt": posted_at,
        "postedAtSource": posted_source,
        "postedAtApprox": item.get("postedAtApprox") if isinstance(item.get("postedAtApprox"), str) else None,
        "postedAtObservedAt": normalize_iso_utc(item.get("postedAtObservedAt")),
        "sourceUpdatedAtApprox": item.get("sourceUpdatedAtApprox"),
        "sourceUpdatedObservedAt": normalize_iso_utc(
            item.get("sourceUpdatedObservedAt")),
        "fetchedAt": fetched_at,
        "firstSeenAt": item.get("firstSeenAt") if normalize_iso_utc(item.get("firstSeenAt")) else None,
        "lastCheckedAt": normalize_iso_utc(item.get("lastCheckedAt")),
        "priceType": item.get("priceType") or ("asking" if not is_auction and price else "buy-it-now" if "buy it now" in label.lower() else "current-bid" if "current bid" in label.lower() else "unknown"),
        **{k: item[k] for k in ("sellerVerified","priceVerified","wholeCarVerified","titleVerified","recheckRequired") if item.get(k) is True},
        **{k: item[k] for k in ("make","model","trim","problem","vin") if isinstance(item.get(k), str)},
        "lastSeenAt": item.get("lastSeenAt"),
        **(sold_evidence(item) or {"sold": False, "soldAt": None, "soldSource": None,
           "listingStatus": item.get("listing_status") or item.get("listingStatus") or item.get("status")}),
        "syncedAt": synced_at,
        # Legacy alias only; exactly postedAt, never fetched/synced/seen.
        "listedAt": posted_at,
        # Primary link opens the actual bidding site (Copart/IAA)
        # when the lot is known; mirror kept as secondary details.
        "url": official or url,
        "officialUrl": official,
        "mirrorUrl": mirror or item.get("mirrorUrl"),
        "imageUrl": image,
        "catch": _clean_catch({"catch": item.get("catchText") or item.get("profitNote") or item.get("catch") or "Verify title, price and availability with seller", "phone": valid_phone(item.get("phone")), "imageUrl": image}),
        "profitScore": item.get("profitScore"),
        "aboveGuidance": bool(item.get("aboveGuidance")),
        "drivetrain": item.get("drivetrain"),
        "flags": list(dict.fromkeys(flags)),
        "verify": bool(item.get("verify")),
        "verifyReason": item.get("verifyReason"),
        "verifyAt": item.get("verifyAt"),
        "photoStatus": item.get("photoStatus"),
        "partsExcludedReason": item.get("partsExcludedReason"),
        "photoRefreshedAt": item.get("photoRefreshedAt"),
        "imageExpiresAt": item.get("imageExpiresAt"),
        "sellerContactStatus": (item.get("sellerContactStatus")
                                if item.get("sellerContactStatus") in
                                ("messaged", "replied", "new-reply") else None),
        "sellerMessagedAt": normalize_iso_utc(item.get("sellerMessagedAt")),
    }


def outside_focus_area(row):
    return not within_radius((row or {}).get("distanceMiles"))


def normalize_source_timestamp(value):
    if isinstance(value, str) and value.strip().isdigit():
        value = int(value.strip())
    return normalize_iso_utc(value)


def extract_listings(payload):
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        if isinstance(payload.get("listings"), list):
            return payload["listings"]
        data = payload.get("data")
        if isinstance(data, dict) and isinstance(data.get("listings"), list):
            return data["listings"]
    raise SystemExit("Input JSON has no listings array (expected listlistings output).")


def is_verify_item(item):
    """Facebook did not return it (details + search recovery): Verify
    tab, status unknown, never sold, never main. Explicit sold wins."""
    if is_sold_listing(item):
        return False
    return bool(item.get("verify")) \
        or str(item.get("listingStatus") or "").lower().startswith("status unknown") \
        or str(item.get("photoStatus") or "").startswith("details-not-returned")


def extract_verify(payload):
    if isinstance(payload, dict):
        if isinstance(payload.get("verifyListings"), list):
            return payload["verifyListings"]
        data = payload.get("data")
        if isinstance(data, dict):
            return extract_verify(data)
    return []


def extract_parts_excluded(payload):
    if isinstance(payload, dict):
        if isinstance(payload.get("partsExcludedListings"), list):
            return payload["partsExcludedListings"]
        data = payload.get("data")
        if isinstance(data, dict):
            return extract_parts_excluded(data)
    return []


def extract_sold(payload):
    if isinstance(payload, dict):
        for key in ("soldListings", "sold", "soldCars"):
            if isinstance(payload.get(key), list):
                return payload[key]
        data = payload.get("data")
        if isinstance(data, dict):
            return extract_sold(data)
    return []


def sanitize_hot_deal_alerts(raw):
    """Public-safe HOT-deal reply status for GitHub Pages.

    Dashboard is public: keep ONLY count/status/car link fields.
    Strip seller names, phones, thread/message IDs and reply text;
    full replies stay in Peace's private chat / local state file.
    """
    empty = {"messagedCount": 0, "replyCount": 0, "newReplyCount": 0,
             "checkedAt": None, "items": []}
    if not isinstance(raw, dict):
        return empty
    items, seen = [], set()
    for it in raw.get("items") or []:
        if not isinstance(it, dict):
            continue
        url = str(it.get("url") or "")
        url = url.split("?")[0].split("#")[0]
        if not re.fullmatch(r"https://(?:(?:www\.|m\.)?facebook\.com/marketplace/item/\d+|(?:www\.)?offerup\.com/item/detail/[a-zA-Z0-9-]+)/?", url) or url in seen:
            continue
        seen.add(url)
        status = str(it.get("status") or "messaged").lower()
        if status not in ("messaged", "replied", "new-reply"):
            status = "messaged"
        try:
            price = float(it["price"]) if it.get("price") is not None else None
            if price is not None and price == int(price):
                price = int(price)
        except (TypeError, ValueError):
            price = None
        platform_raw = str(it.get("platform") or it.get("source") or "").lower()
        platform = ("OfferUp" if "offerup" in platform_raw
                    else "Facebook" if "facebook" in platform_raw or "marketplace" in platform_raw
                    else "")
        items.append({

            "platform": platform,
            "title": str(it.get("title") or "HOT deal car")[:120],
            "url": url, "price": price,
            "city": str(it.get("city") or "")[:60],
            "state": str(it.get("state") or "")[:20],
            "status": status,
            "messagedAt": it.get("messagedAt") if isinstance(it.get("messagedAt"), str) else None,
            "lastReplyAt": it.get("lastReplyAt") if isinstance(it.get("lastReplyAt"), str) else None,
        })
    items.sort(key=lambda x: (x["status"] != "new-reply",
                              x["lastReplyAt"] or x["messagedAt"] or ""), reverse=False)
    return {"messagedCount": len(items),
            "replyCount": sum(1 for x in items if x["status"] in ("replied", "new-reply")),
            "newReplyCount": sum(1 for x in items if x["status"] == "new-reply"),
            "checkedAt": raw.get("checkedAt") if isinstance(raw.get("checkedAt"), str) else None,
            "items": items}


GROUPS = ("listings", "verifyListings", "partsExcludedListings", "soldListings")


def merge_sources(old, incoming):
    result = dict(old)
    for name, event in incoming.items():
        prev = old.get(name,{})
        if str(event.get("lastAttempt") or "") < str(prev.get("lastAttempt") or "") and event.get("lastAttempt"):
            continue
        result[name] = {**prev, **event}
        if event.get("status") in ("blocked","stale","not-checked") and prev.get("lastSuccessfulSync"):
            result[name]["lastSuccessfulSync"] = prev["lastSuccessfulSync"]
        if event.get("status") in ("checked","fresh","empty"):
            result[name]["error"] = event.get("error")
    return result


def merge_groups(old, incoming, now):
    """The exporter is a candidate store. Browser eligibility is evaluated on each load."""
    records, index = {}, {}
    def insert(group,row,prior):
        keys = stable_keys(row)
        if not keys:
            return
        matches = {index[key] for key in keys if key in index}
        for key in matches:
            old_group,previous,prior_keys = records[key]
            if group < old_group and (old_group==3 or not previous.get("_carried") or
                    str(row.get("listingStatus")).lower() not in ("available","pending")):
                return
            if old_group!=3 and group!=3:
                stamp=lambda r: normalize_iso_utc(r.get("lastCheckedAt") or r.get("fetchedAt"))
                if stamp(row) and stamp(previous) and stamp(row)<stamp(previous):
                    return
        for key in sorted(matches):
            _, previous, prior_keys=records.pop(key)
            keys.update(prior_keys)
            row["firstSeenAt"]=previous.get("firstSeenAt") or row.get("firstSeenAt")
            if not row.get("isAuction") and previous.get("price") and row.get("price"):
                if row["price"] < previous["price"]:
                    row["previousPrice"]=previous["price"]
                elif row["price"]==previous["price"] and previous.get("previousPrice"):
                    row["previousPrice"]=previous["previousPrice"]
            if not row.get("imageUrl") and previous.get("imageUrl"):
                for field in ("imageUrl","imageExpiresAt","photoRefreshedAt"):
                    row[field]=previous.get(field)
            if not row.get("postedAt") and previous.get("postedAtSource"):
                for field in ("postedAt","postedAtSource","listedAt"):
                    row[field]=previous.get(field)
        row["_carried"]=prior
        if not prior and not matches and not row.get("firstSeenAt"):
            row["firstSeenAt"]=now
        identity=min(keys)
        records[identity]=(group,row,keys)
        for key in keys:
            index[key]=identity
    for group,name in enumerate(GROUPS):
        for row in old.get(name,[]):
            insert(group,dict(row),True)
    for group,items in enumerate(incoming):
        for row in items:
            insert(group,row,False)
    result=[[],[],[],[]]
    for group,row,_ in records.values():
        if row.pop("_carried") and group==0:
            group=1
            row.update(verify=True,verifyReason="Not returned in latest export — recheck")
        if group==3 and not is_sold_listing(row):
            group=1
        result[group].append(public_row(row))
    return result


def main(argv):
    if len(argv) < 2:
        raise SystemExit(__doc__)
    src = argv[1]
    out = Path(argv[2]) if len(argv) > 2 else Path(__file__).resolve().parent.parent / "data" / "facebook.json"
    if out.resolve().name.lower() == "listings.json":
        raise ValueError("Muse sync cannot write listings.json")
    old = json.loads(out.read_text()) if out.exists() else {}
    if not isinstance(old, dict) or (out.exists() and not isinstance(old.get("listings"), list)):
        raise ValueError("Invalid previous export")
    text = sys.stdin.read() if src == "-" else Path(src).read_text()
    payload_in = json.loads(text)
    if isinstance(payload_in, dict) and isinstance(payload_in.get("data"),dict) and "listings" not in payload_in:
        payload_in = payload_in["data"]
    items = (extract_listings(payload_in)
             + [dict(r, verify=True) for r in extract_verify(payload_in)]
             + [dict(r, verify=True) if not is_sold_listing(r) else r for r in extract_sold(payload_in)]
             + [dict(r, _component=True, partsExcludedReason=r.get("partsExcludedReason") or "Component") for r in extract_parts_excluded(payload_in)])
    source_sync_in = payload_in.get("sourceSync") if isinstance(payload_in, dict) else None
    source_sync_in = merge_sources(old.get("sourceSync", {}), source_sync_in or {})
    synced_at = now_iso()
    candidates, sold_candidates, verify_candidates, parts_candidates = [], [], [], []
    excluded_dealer_finance, excluded_distance = 0, 0
    excluded_unknown_distance, excluded_out_of_area, excluded_sold = 0, 0, 0
    excluded_before_min_year = 0
    for item in items:
        if not isinstance(item, dict) or item.get("hidden"):
            continue
        sold_item = is_sold_listing(item)
        if str(item.get("status") or "").lower() in ("removed", "deleted") and not sold_item:
            continue  # disappearance/removal alone is never sold
        # Check the original Muse row too: it may carry description /
        # seller fields that the converted card does not keep.
        # Explicit Sold / Verify / parts rows are preserved in their
        # tabs; dealer/finance exclusion applies to main listings.
        _preserve_tab = sold_item or is_verify_item(item) or bool(parts_reason(item))
        if dealer_finance_reason(item) and not _preserve_tab:
            excluded_dealer_finance += 1
            continue
        row = convert(item, synced_at=synced_at)
        if row is None or outside_focus_area(row):
            excluded_distance += 1
            if _distance_miles(item) is None:
                excluded_unknown_distance += 1
            else:
                excluded_out_of_area += 1
            continue
        if not str(row.get("url") or "").startswith(("http://", "https://")):
            continue  # no usable ad link: never show a dead card
        _reason = _eligibility_reason(item, row)
        if _reason and not (sold_item and _reason in ("past auction","dead/service listing")):
            if "before" in _reason and "minimum" in _reason:
                excluded_before_min_year += 1
            continue
        row["catch"] = _clean_catch(row)
        _parts = (item.get("partsExcludedReason") if item.get("_component") else None) or parts_reason(item) or parts_reason(row)
        if _parts and (sold_item or item.get("_component")):
            row["partsExcludedReason"] = _parts
            parts_candidates.append(row)
        elif _parts:
            row["verify"] = True
            row["verifyReason"] = "Parts excluded from main: " + _parts
            row["partsExcludedReason"] = _parts
            verify_candidates.append(row)
        else:
            if is_part_out_vehicle(item) or is_part_out_vehicle(row):
                # Part-out WHOLE vehicle: stays main, labelled, never HOT
                # until complete-vehicle/title/whole-price verified.
                if "Part-out vehicle" not in (row.get("flags") or []):
                    row.setdefault("flags", []).append("Part-out vehicle")
                row["catch"] = PART_OUT_LABEL
                if row.get("profitScore") is not None:
                    row["profitScore"] = min(row["profitScore"], 40)
            if low_price_suspicion(row):
                row.setdefault("flags", []).append(
                    "very low price — verify whole car, not a part")
                if row.get("profitScore") is not None:
                    row["profitScore"] = min(row["profitScore"], 40)
            (sold_candidates if sold_item else verify_candidates if is_verify_item(item) else candidates).append(row)
    # Dealer/finance again on converted rows + dealer-like repeat
    # sellers (same id/profile/name/phone on 3+ distinct cars).
    candidates, excluded_repeat = filter_dealer_finance(candidates)
    excluded_dealer_finance += excluded_repeat
    groups = merge_groups(old, [candidates, verify_candidates, parts_candidates, sold_candidates], synced_at)
    listings, verify_listings, parts_listings, sold_listings = groups
    for row in verify_listings:
        row["verify"] = True
        row["verifyReason"] = row.get("verifyReason") or "Recheck availability and seller"
    parts_in_verify = sum(1 for r in verify_listings if r.get("partsExcludedReason"))
    excluded_sold = len(sold_listings)
    sold_listings.sort(key=lambda x: (x.get("soldAt") is None,
        -(datetime.fromisoformat(x["soldAt"].replace("Z", "+00:00")).timestamp()
          if x.get("soldAt") else 0), x["distanceMiles"]))
    listings.sort(key=lambda x: (
        x["postedAt"] is None,
        -(datetime.fromisoformat(x["postedAt"].replace("Z", "+00:00")).timestamp()
          if x["postedAt"] else 0),
        x["distanceMiles"]))
    with_phone = sum(1 for x in listings if x.get("phone"))
    by_source = {}
    for x in listings:
        by_source.setdefault(x["sourceName"], []).append(x)
    coverage = [{"source":src, **source_sync_in.get(src, {"status":"not-checked"}),
                 "listingsKept":len(by_source.get(src, []))}
                for src in sorted(set(by_source) | set(source_sync_in))]
    alerts = old.get("hotDealAlerts") or {}
    new_alerts = payload_in.get("hotDealAlerts") if isinstance(payload_in,dict) else None
    if isinstance(new_alerts,dict):
        alerts = {"items":(new_alerts.get("items") or []) + (alerts.get("items") or []),
                  "checkedAt":new_alerts.get("checkedAt") or alerts.get("checkedAt")}
    payload = {
        "generatedAt": synced_at,
        "syncedAt": synced_at,
        "baseZip": BASE_ZIP,
        "radiusMiles": RADIUS_MILES,
        "excludedDistance": excluded_distance,
        "excludedUnknownDistance": excluded_unknown_distance,
        "excludedOutOfArea": excluded_out_of_area,
        "excludedSold": excluded_sold,
        "soldCount": len(sold_listings),
        "soldListings": sold_listings,
        "verifyCount": len(verify_listings),
        "verifyListings": verify_listings,
        "partsExcludedCount": parts_in_verify + len(parts_listings),
        "partsExcludedListings": parts_listings,
        "minYear": MIN_YEAR,
        "excludedBeforeMinYear": excluded_before_min_year,
        "unknownYearKept": sum(1 for x in listings if not x.get("year")),
        "sourceSync": source_sync_in or {},
        "source": "All Muse Vehicle Dashboard sources synced (Facebook, Copart, IAA, etc.)",
        "excludedDealerFinance": excluded_dealer_finance,
        "note": "Private sellers and auctions only — dealer, dealer-fee and finance/down-payment/monthly-payment listings are excluded. Only known distances within 800 miles of ZIP 30168 are kept. postedAt is the verified original source posting time or null; fetchedAt and syncedAt are separate; auctionDate is the sale date, not postedAt. Confirm price, title and availability. Messaging paused. Drafts only; nothing is bid on. Private replies are never published here.",
        "listings": listings,
        "coverage": coverage,
        "hotDealAlerts": sanitize_hot_deal_alerts(alerts),
    }
    if isinstance(payload_in, dict):
        for _key in ("photoRefresh", "photoCoverage"):
            if isinstance(payload_in.get(_key), dict):
                payload[_key] = payload_in[_key]
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=out.parent, delete=False) as tmp:
        staged = Path(tmp.name)
        try:
            json.dump(payload, tmp, indent=2, allow_nan=False)
            tmp.write("\n")
            tmp.flush()
            if json.loads(staged.read_text()) != payload:
                raise ValueError("Export validation failed")
        except Exception:
            staged.unlink(missing_ok=True)
            raise
    staged.replace(out)
    with_photo = sum(1 for x in listings if x.get("imageUrl"))
    counts = ", ".join(f"{k} {len(v)}" for k, v in sorted(by_source.items(), key=lambda kv: -len(kv[1])))
    print(f"Wrote {out}: {len(listings)} car(s) [{counts}], {with_phone} with phone, "
          f"{with_photo} with photo, {excluded_dealer_finance} dealer/finance excluded, "
          f"{excluded_distance} unknown/over-800-mile excluded, "
          f"{excluded_before_min_year} pre-{MIN_YEAR} excluded, "
          f"{len(sold_listings)} explicit sold in Sold tab.")


if __name__ == "__main__":
    main(sys.argv)
