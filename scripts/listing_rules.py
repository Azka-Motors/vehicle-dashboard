#!/usr/bin/env python3
"""Shared timestamp and distance rules for dashboard exports.

The central invariant: ``postedAt`` is only the seller/lot's original
posting time from a verified source field. Fetch, sync, crawl, export,
first-seen, last-seen, record-creation and last-updated times are never
substituted for it. Missing/unverifiable posting times stay ``None``.
"""
import math
import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

BASE_ZIP = "30168"
BASE_LAT, BASE_LON = 33.78787, -84.60449  # Austell, GA 30168
RADIUS_MILES = 800

_FORBIDDEN_POSTED_SOURCE = (
    "firstseen", "first seen", "lastseen", "last seen", "fetched",
    "synced", "crawl", "export", "record creation", "record-created",
    "muse record", "updatedat", "updated at", "last updated",
    "lastupdated", "modified", "auctiondate", "auction date",
    "saledate", "sale date",
)

# Exact source fields that have been verified to mean original posting
# time for the named platform. A generic createdAt is deliberately not
# accepted. New fields should be added only after checking the source.
_VERIFIED_POSTED_FIELDS = {
    "facebook": ("listing_created_at.utc", "creation_date", "created_time"),
    "offerup": ("postdate", "post_date"),
    "craigslist": ("dc:date", "pubdate"),
    "ebay": ("starttime", "itemstarttime", "listingstarttime", "itemstartdate"),
    "govdeals": ("auction start", "assetauctionstartdate", "startdate"),
}

_SOLD_STATUSES = {
    "sold", "marked sold", "sold out", "transaction complete",
    "transaction completed", "ended", "closed", "listing ended",
    "auction ended", "sale ended", "out of stock", "removed",
}


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def is_sold_listing(record):
    """Return true only when the source explicitly marks a listing sold."""
    if not isinstance(record, dict):
        return False
    for key in ("isSold", "is_sold", "sold"):
        value = record.get(key)
        if value is True or (isinstance(value, (int, float)) and value == 1):
            return True
        if isinstance(value, str) and value.strip().lower() in ("true", "yes", "1", "sold"):
            return True
    for key in ("status", "listingStatus", "listing_status", "saleStatus",
                "sale_status", "availability", "availabilityStatus",
                "availability_status"):
        value = record.get(key)
        if value is None:
            continue
        status = re.sub(r"[\s_-]+", " ", str(value).strip().lower())
        if status in _SOLD_STATUSES:
            return True
    return False


def sold_evidence(record):
    """Explicit sold/ended evidence only; never disappearance/inference."""
    if not is_sold_listing(record):
        return None
    status = None
    for key in ("listingStatus", "listing_status", "status", "saleStatus",
                "sale_status", "availability", "availabilityStatus",
                "availability_status"):
        if record.get(key):
            status = str(record[key]); break
    sold_at = None
    for key in ("soldAt", "sold_at", "soldDate", "endedAt", "ended_at", "closedAt"):
        sold_at = normalize_iso_utc(record.get(key))
        if sold_at: break
    source = record.get("soldSource") or record.get("sold_source")
    if not source:
        source = ("explicit source status: " + status) if status else "explicit source sold flag"
    return {"sold": True, "listingStatus": status or "Sold",
            "soldAt": sold_at, "soldSource": source}


def normalize_iso_utc(value):
    """Normalize an exact timestamp to ISO-8601 UTC, or return None.

    Date-only and timezone-naive values are not exact posting times and
    therefore return None. Epoch seconds/milliseconds are accepted only
    when a caller has already established the field's meaning.
    """
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        seconds = float(value)
        if seconds > 10_000_000_000:  # milliseconds
            seconds /= 1000.0
        try:
            return datetime.fromtimestamp(seconds, timezone.utc).isoformat(
                timespec="seconds").replace("+00:00", "Z")
        except (OverflowError, OSError, ValueError):
            return None
    text = str(value).strip()
    if not text or re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return None
    dt = None
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        try:
            dt = parsedate_to_datetime(text)
        except (TypeError, ValueError, IndexError):
            return None
    if dt is None or dt.tzinfo is None:
        return None
    return dt.astimezone(timezone.utc).isoformat(
        timespec="seconds").replace("+00:00", "Z")


def _platform_key(source):
    s = str(source or "").lower()
    if "facebook" in s:
        return "facebook"
    if "offerup" in s:
        return "offerup"
    if "craigslist" in s:
        return "craigslist"
    if "ebay" in s:
        return "ebay"
    return None


def verified_posted_at(source, value, posted_at_source):
    """Return (postedAt, postedAtSource) only for verified provenance."""
    posted = normalize_iso_utc(value)
    provenance = str(posted_at_source or "").strip()
    if not posted or not provenance or posted > now_iso():
        return None, None
    low = provenance.lower()
    if any(word in low for word in _FORBIDDEN_POSTED_SOURCE):
        return None, None
    platform = _platform_key(source)
    if platform:
        fields = _VERIFIED_POSTED_FIELDS[platform]
        compact = re.sub(r"[^a-z0-9:._]+", "", low)
        if not any(field in low or field.replace("_", "") in compact.replace("_", "")
                   for field in fields):
            return None, None
    else:
        # Other platforms must at least name both the platform/source and
        # a specific field; a bare generic createdAt is not provenance.
        if low in ("createdat", "created_at", "created", "datecreated",
                   "date_created", "timestamp", "date"):
            return None, None
        if not re.search(r"[a-z0-9]+[._:][a-z0-9_.:]+|\b(postdate|post_date|"
                         r"dateposted|date_posted|publishedat|published_at)\b", low):
            return None, None
    return posted, provenance


def haversine_miles(lat, lon):
    try:
        lat = float(lat)
        lon = float(lon)
    except (TypeError, ValueError):
        return None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    radius = 3958.8
    p1, p2 = math.radians(BASE_LAT), math.radians(lat)
    dp = math.radians(lat - BASE_LAT)
    dl = math.radians(lon - BASE_LON)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    miles = 2 * radius * math.asin(math.sqrt(min(1, a)))
    return math.ceil(miles) if miles > RADIUS_MILES else round(miles)


def within_radius(distance_miles):
    try:
        distance = float(distance_miles)
    except (TypeError, ValueError):
        return False
    return 0 <= distance <= RADIUS_MILES

# --- Parts / part-out exclusion (Peace screenshot 2026-12-31: $200
# "2015 Prius" OfferUp photo was a brake booster, scored HOT 100).
# Whole problem cars ("needs hybrid battery", "bad brake booster",
# "engine issue") stay: a component named as the PROBLEM is not a
# component for sale. Peace 2026-12-31: part-out WHOLE vehicles are
# okay and stay in main, labelled part-out. Only individual component
# listings, or non-auction price <=$500 without explicit part-out-vehicle
# wording (likely part/bait), are flagged.
_PART_COMPONENTS = (
    r"brake booster|abs pump|hybrid battery|battery pack|engine|motor|"
    r"transmission|bumper|door|fender|hood|mirror|headlight|tail ?light|"
    r"wheel|tire|rim|seat|catalytic converter|alternator|starter|radiator|"
    r"inverter|ecu|airbag|floor mats?|key fob|owners? manual")
_PART_OUT_VEHICLE = [
    r"\bpart(?:ing|ed|s)?[ -]?out\b", r"\bparts car\b",
    r"\bfor parts\b", r"\bparts[ -]?only\b", r"\bonly parts\b",
]
_PART_STRONG = [
    r"\bselling (?:the )?parts\b",
    r"\bparts for sale\b",
    r"\b(?:" + _PART_COMPONENTS + r")s? only\b",
    r"\b(?:" + _PART_COMPONENTS + r") for sale\b",
    r"\bfor parts\s*[-–:]\s*(?:" + _PART_COMPONENTS + r")\b",
    r"\boem part\b",
]
_ENTIRE_VEHICLE = [
    r"entire vehicle only", r"whole car (?:only|offered|for sale)",
    r"selling (?:the )?entire (?:car|vehicle)",
    r"individual parts will not be sold",
    r"not (?:selling|separating) (?:individual )?parts",
]
def _parts_text(record):
    bits = []
    for k in ("title","description","desc","catch","damage","priceLabel"):
        if record.get(k): bits.append(str(record[k]))
    flags = record.get("flags")
    if isinstance(flags, list): bits.extend(str(f) for f in flags)
    return " ".join(bits).lower()

def _is_auction_record(record):
    if record.get("isAuction") or record.get("is_auction"):
        return True
    src = str(record.get("sourceName") or record.get("source") or "").lower()
    return any(w in src for w in ("copart","iaa","iaai","sca","autobidmaster","ridesafely","a better bid"))

def parts_reason(record):
    """Reason this is a part/part-out/low-price bait, or None.
    Auction current bids are exempt from the low-price rule."""
    if not isinstance(record, dict):
        return None
    old_reason = str(record.get("partsExcludedReason") or "")
    if old_reason and not re.search(r"part-out|listed for parts", old_reason, re.I):
        return old_reason
    text = _parts_text(record)
    # Whole-car damage scope ("damage was limited to cosmetic scratches
    # on the driver's door only") is not a component for sale.
    text = re.sub(r"damage (?:was )?limited to[^.]*", " ", text)
    text = re.sub(r"limited to cosmetic[^.]*", " ", text)
    title = str(record.get("title") or "").lower()
    entire = any(re.search(p, text) for p in _ENTIRE_VEHICLE)
    # Title is a component (no model year, component named up front).
    if re.search(r"\b(?:" + _PART_COMPONENTS + r")\b", title) \
            and not re.search(r"\b(19|20)\d\d\b", title):
        return "parts listing — component in title, not a whole car"
    for p in _PART_STRONG:
        if re.search(p, text):
            if entire and "part" not in p:
                continue
            if entire:
                # "entire vehicle only / parts will not be sold separately"
                # is a whole salvage car, keep it.
                if re.search(r"parts[ -]?only|only parts|for parts", text):
                    continue
            return "parts/part-out listing — not a confirmed whole car"
    part_out_vehicle = any(re.search(p, text) for p in _PART_OUT_VEHICLE)
    if not _is_auction_record(record):
        try:
            price = float(record.get("price"))
        except (TypeError, ValueError):
            price = None
        if price is not None and 0 < price <= 500 and not part_out_vehicle and record.get("wholeCarVerified") is not True:
            return "very low non-auction price — likely part/bait, verify whole car"
    return None

def is_part_out_vehicle(record):
    """Explicit part-out / parts-car / for-parts WHOLE vehicle wording.
    Such vehicles stay in main labelled, never HOT until complete-vehicle
    sale, title and whole-vehicle price are verified (Peace 2026-12-31)."""
    if not isinstance(record, dict):
        return False
    text = _parts_text(record)
    # "Will not part out" is a whole-car sale, not a part-out.
    text = re.sub(r"\b(?:will not|won't|wont|not|never|no)\s+(?:be\s+)?"
                  r"part(?:ing|ed|s)?[ -]?out\b", " ", text)
    return any(re.search(pat, text) for pat in _PART_OUT_VEHICLE)

PART_OUT_LABEL = ("Part-out vehicle \u2014 verify complete vehicle/title/"
                  "whole-vehicle price")

def low_price_suspicion(record):
    """$501-$999 non-auction: keep, but never HOT, flag verify."""
    if _is_auction_record(record):
        return False
    try:
        price = float(record.get("price"))
    except (TypeError, ValueError):
        return False
    return 500 < price < 1000


def wrecked_match(title, evidence, year):
    """Require both the requested vehicle family and actual damage evidence."""
    if not year or not 2022 <= int(year) <= 2027:
        return False
    if not re.search(r"\b(bmw|lexus|mercedes(?:[ -]benz)?|(?:toyota )?corolla(?: cross)?)\b", title, re.I):
        return False
    text = re.sub(r"\b(?:no|without) (?:reported |known )?(?:damage|accident|problem)s?\b|accident[- ]free|not damaged", "", evidence.lower())
    return bool(re.search(r"wreck|collision|accident|damage|salvage|rebuilt|total.loss|airbags? deployed|non.running|not running|won.t start|no.start|stationary|front end|rear end|mechanical|(?:bad|needs|blown|seized) (?:engine|transmission|motor)|(?:engine|transmission) (?:problem|issue|failure)", text))


def stable_keys(row):
    """Separate auction houses. A shared title/price/city isn't identity."""
    src = str(row.get('sourceName') or row.get('source') or '').split(' (')[0].lower()
    keys = set()
    if row.get('id'):
        keys.add(('id',src,str(row['id'])))
    if row.get('url'):
        keys.add(('url',str(row['url']).split('?')[0].split('#')[0].rstrip('/')))
    if row.get('lotNumber') and row.get('isAuction'):
        keys.add(('lot',src,str(row['lotNumber'])))
    return keys


def public_row(row):
    for k in ('sellerId','sellerName','sellerProfileUrl','threadId','threadUrl','replyText','messageId','sellerPhone','privatePhone','messages','reply'):
        row.pop(k,None)
    return row
