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
import math
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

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
RADIUS_MILES = 800


def focus_area_exclusion(item):
    """Return why a listing cannot be verified inside the search radius."""
    try:
        distance = float(item.get("distanceMiles"))
    except (TypeError, ValueError):
        return "unknown-distance"
    if not math.isfinite(distance):
        return "unknown-distance"
    return "out-of-area" if distance > RADIUS_MILES else None


def outside_focus_area(item):
    return focus_area_exclusion(item) is not None


def catch_text(item):
    text = str(item.get("catchText") or item.get("catch") or item.get("profitNote")
               or "Verify title, price and availability with seller")
    text = re.sub(r"\b(?:beyond\s+~?\s*|far:\s*)?600\s+mi\b", "", text,
                  flags=re.IGNORECASE)
    text = re.sub(r"\s*[;·]\s*(?:[;·]\s*)+", " · ", text)
    return text.strip(" ;·") or "Verify title, price and availability with seller"


def category_for(item):
    """CT 200h (2010+) always lands in its own category, whatever the
    Muse dashboard called it; other categories map as before."""
    title = str(item.get("title") or "").lower()
    raw = str(item.get("category") or "")
    if re.search(r"\bct\s?200h\b", title) or "ct200h" in raw.replace("_", "").replace("-", ""):
        try:
            year = int(item.get("year"))
        except (TypeError, ValueError):
            year = None
        if year is None or year >= 2010:
            return "ct200h"
    return CATEGORY_MAP.get(raw, item.get("category"))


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


AUCTION_SOURCES = ("Copart", "IAA", "SCA", "AutoBidMaster", "A Better Bid", "RideSafely")

# Pashtunzai does not buy from dealers and does not want finance cars.
# Non-auction listings must look like private sellers; auctions are the
# only exception. Dealer-heavy marketplaces need explicit private/owner
# evidence, because an unlabelled Cars.com/Autotrader/CarGurus/TrueCar
# listing is normally dealer inventory.
AUCTION_SOURCE_WORDS = ("copart", "iaa", "iaai", "sca", "autobidmaster",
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
    keys = ("title", "description", "desc", "sellerType", "seller_type",
            "sellerName", "seller", "dealerName", "businessName",
            "priceLabel", "catch", "catchText", "damage", "profitNote",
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
    return str(item.get("source") or "Muse dashboard").strip()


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


def normalize_source_timestamp(value):
    if value is None or value == "":
        return None
    if not isinstance(value, bool):
        numeric = isinstance(value, (int, float)) or re.fullmatch(
            r"\d{10,13}", str(value).strip())
    else:
        numeric = False
    if numeric:
        timestamp = float(value)
        if timestamp > 10**12:
            timestamp /= 1000
        try:
            return datetime.fromtimestamp(timestamp, timezone.utc).isoformat()
        except (OverflowError, OSError, ValueError):
            return None
    return str(value).strip() or None


def source_posted_at(item, is_auction):
    """Return a source-provided posting timestamp, never a sync/seen time."""
    for key in ("postedAt", "posted_at", "datePosted", "date_posted",
                "publishedAt", "published_at", "publishedTime",
                "published_time", "postDate", "post_date"):
        value = item.get(key)
        if value:
            return normalize_source_timestamp(value)
    source = str(item.get("sourceName") or item.get("source") or "").lower()
    if "facebook" in source and item.get("created_time"):
        return normalize_source_timestamp(item["created_time"])
    if "offerup" in source:
        value = item.get("dateCreated") or item.get("date_created")
        if value:
            return normalize_source_timestamp(value)
    if not is_auction:
        return normalize_source_timestamp(
            item.get("listingDate") or item.get("listing_date"))
    return None


def convert(item):
    url = item.get("url") or ""
    src = source_name(item)
    slug = re.sub(r"[^a-z0-9]+", "-", src.lower()).strip("-") or "muse"
    lot = lot_number(item, url)
    official = official_auction_url(src, lot, url)
    mirror = url if official and url and url != official else None
    lid = f"{slug}-" + (lot if lot else hashlib.sha1(url.encode()).hexdigest()[:16])
    is_auction = src.lower().startswith(tuple(a.lower() for a in AUCTION_SOURCES)) or bool(item.get("isAuction"))
    image = public_image(item)  # photoUrl first; internal blob paths dropped
    price = dollars(item.get("priceCents"))
    if price is not None and price <= 0:
        price = None
    label = str(item.get("priceLabel") or "").strip()
    if price and "$" not in label:
        label = f"${price:,}" + (f" · {label}" if label else "")
    flags = []
    if item.get("status") == "unchecked":
        flags.append("Synced from Muse — confirm still available")
    if is_auction:
        flags.append("Auction — bid only if you decide; fees/tow extra")
    if item.get("drivetrain") and "unconfirmed" in str(item["drivetrain"]).lower():
        flags.append("V6/4x4 not proven")
    return {
        "id": lid,
        "category": category_for(item),
        "title": item.get("title") or f"{src} listing",
        "year": item.get("year"),
        "price": price,
        "priceLabel": label or (f"${price:,}" if price else "Price not stated — ask seller"),
        "mileage": item.get("mileage"),
        "city": item.get("city"),
        "state": item.get("state"),
        "distanceMiles": item.get("distanceMi"),
        "distanceApprox": True if item.get("distanceMi") is not None else None,
        "florida": item.get("state") == "FL",
        "titleStatus": item.get("titleStatus") or "Title not stated",
        "damage": item.get("damage") or "Not stated",
        "source": f"{src} (synced from Muse)",
        "sourceName": src,
        "lotNumber": lot,
        "auctionDate": (item.get("auctionDate") or item.get("saleDate")
                        or (item.get("listingDate") if is_auction else None)),
        "isAuction": is_auction,
        "saleType": "auction" if is_auction else "nonauction",
        "sellerType": item.get("sellerType") or "Not stated",
        "sellerName": item.get("sellerName") or item.get("dealerName")
                      or item.get("businessName"),
        "sellerId": item.get("sellerId") or item.get("seller_id"),
        "sellerProfileUrl": item.get("sellerProfileUrl") or item.get("profileUrl"),
        "phone": valid_phone(item.get("phone")),
        "sellerRating": item.get("sellerRating"),
        # Source posting dates are distinct from when Muse first/last saw
        # the listing. Never use a sync timestamp as the listing age.
        "listedAt": source_posted_at(item, is_auction),
        "firstSeenAt": normalize_source_timestamp(item.get("firstSeenAt")),
        "lastSeenAt": normalize_source_timestamp(item.get("lastSeenAt")),
        # Primary link opens the actual bidding site (Copart/IAA)
        # when the lot is known; mirror kept as secondary details.
        "url": official or url,
        "officialUrl": official,
        "mirrorUrl": mirror,
        "imageUrl": image,
        "catch": catch_text(item),
        "profitScore": item.get("profitScore"),
        "aboveGuidance": bool(item.get("aboveGuidance")),
        "drivetrain": item.get("drivetrain"),
        "flags": flags,
    }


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


def main(argv):
    if len(argv) < 2:
        raise SystemExit(__doc__)
    src = argv[1]
    out = Path(argv[2]) if len(argv) > 2 else Path(__file__).resolve().parent.parent / "data" / "facebook.json"
    text = sys.stdin.read() if src == "-" else Path(src).read_text()
    items = extract_listings(json.loads(text))
    candidates = []
    excluded_dealer_finance = excluded_out_of_area = excluded_unknown_distance = 0
    for item in items:
        if not isinstance(item, dict) or item.get("hidden"):
            continue
        if str(item.get("status") or "").lower() in ("sold", "removed", "deleted"):
            continue
        # Check the original Muse row too: it may carry description /
        # seller fields that the converted card does not keep.
        if dealer_finance_reason(item):
            excluded_dealer_finance += 1
            continue
        row = convert(item)
        exclusion = focus_area_exclusion(row)
        if exclusion == "out-of-area":
            excluded_out_of_area += 1
            continue
        if exclusion == "unknown-distance":
            excluded_unknown_distance += 1
            continue
        if not str(row.get("url") or "").startswith(("http://", "https://")):
            continue  # no usable ad link: never show a dead card
        candidates.append(row)
    # Dealer/finance again on converted rows + dealer-like repeat
    # sellers (same id/profile/name/phone on 3+ distinct cars).
    candidates, excluded_repeat = filter_dealer_finance(candidates)
    excluded_dealer_finance += excluded_repeat
    listings, seen = [], set()
    for row in candidates:
        key = row["url"] or row["id"]
        if not key or key in seen or row["id"] in seen:
            continue
        seen.add(key); seen.add(row["id"])
        listings.append(row)
    with_phone = sum(1 for x in listings if x["phone"])
    by_source = {}
    for x in listings:
        by_source.setdefault(x["sourceName"], []).append(x)
    coverage = []
    for src in sorted(by_source, key=lambda k: -len(by_source[k])):
        rows = by_source[src]
        phones = sum(1 for x in rows if x["phone"])
        if src.startswith("Facebook"):
            note = f"Private sellers synced from Muse · {phones} car(s) with a seller phone number from the ad. Dealer/finance ads excluded."
        elif src.lower().startswith(tuple(a.lower() for a in AUCTION_SOURCES)):
            note = "Auction lots synced from Muse. Seeing is public; bidding is your decision only — fees and tow are extra."
        else:
            note = f"Private sellers synced from Muse · {phones} car(s) with a seller phone number. Dealer/finance ads excluded."
        coverage.append({"source": src, "status": "checked", "synced": True,
                         "listingsKept": len(rows), "rawFound": len(rows),
                         "note": note})
    payload = {
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "source": "All Muse Vehicle Dashboard sources synced (Facebook, Copart, IAA, etc.)",
        "excludedDealerFinance": excluded_dealer_finance,
        "excludedUnknownDistance": excluded_unknown_distance,
        "excludedOutOfArea": excluded_out_of_area,
        "note": "Private sellers and auctions only — dealer, dealer-fee and finance/down-payment/monthly-payment listings are excluded. All listings must have a known distance within 800 miles of ZIP 30168. Confirm price, title and availability. No seller is messaged and nothing is bid on.",
        "listings": listings,
        "coverage": coverage,
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2) + "\n")
    with_photo = sum(1 for x in listings if x["imageUrl"])
    counts = ", ".join(f"{k} {len(v)}" for k, v in sorted(by_source.items(), key=lambda kv: -len(kv[1])))
    print(f"Wrote {out}: {len(listings)} car(s) [{counts}], {with_phone} with phone, "
          f"{with_photo} with photo, {excluded_dealer_finance} dealer/finance excluded, "
          f"{excluded_out_of_area} out-of-area and "
          f"{excluded_unknown_distance} unknown-distance excluded.")


if __name__ == "__main__":
    main(sys.argv)
