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
    "ebay": ("starttime", "itemstarttime", "listingstarttime"),
}

_SOLD_STATUSES = {
    "sold", "marked sold", "sold out", "transaction complete",
    "transaction completed", "ended", "closed", "listing ended",
    "auction ended", "sale ended",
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
    if not posted or not provenance:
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
    return round(2 * radius * math.asin(math.sqrt(a)))


def within_radius(distance_miles):
    try:
        distance = float(distance_miles)
    except (TypeError, ValueError):
        return False
    return 0 <= distance <= RADIUS_MILES
