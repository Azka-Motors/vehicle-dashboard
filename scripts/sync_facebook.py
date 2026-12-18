#!/usr/bin/env python3
"""Convert Muse Vehicle Dashboard listlistings output into data/facebook.json.

Usage:
  python3 scripts/sync_facebook.py <listlistings-output.json> [data/facebook.json]
  cat output.json | python3 scripts/sync_facebook.py - [data/facebook.json]

The input may be the full artifact tool result ({"data": {"listings": [...]}}),
the data object itself, or a bare list of listings. Only Facebook-sourced
cars are kept. No credentials are read or stored; seller phone numbers are
copied only when the Muse dashboard already captured one from the ad.
Never messages sellers.
"""
import hashlib
import json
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
}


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
    return None if cents is None else round(cents / 100)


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


def convert(item):
    url = item.get("url") or ""
    m = re.search(r"/marketplace/item/(\d+)", url)
    lid = "fb-" + m.group(1) if m else "fb-" + hashlib.sha1(url.encode()).hexdigest()[:16]
    image = public_image(item)  # photoUrl first; internal blob paths dropped
    price = dollars(item.get("priceCents"))
    flags = []
    if item.get("status") == "unchecked":
        flags.append("Synced from Muse — confirm still available")
    if item.get("drivetrain") and "unconfirmed" in str(item["drivetrain"]).lower():
        flags.append("V6/4x4 not proven")
    return {
        "id": lid,
        "category": CATEGORY_MAP.get(item.get("category"), item.get("category")),
        "title": item.get("title") or "Facebook listing",
        "year": item.get("year"),
        "price": price,
        "priceLabel": item.get("priceLabel") or (f"${price:,}" if price else "Price not stated — ask seller"),
        "mileage": item.get("mileage"),
        "city": item.get("city"),
        "state": item.get("state"),
        "distanceMiles": item.get("distanceMi"),
        "distanceApprox": True if item.get("distanceMi") is not None else None,
        "florida": item.get("state") == "FL",
        "titleStatus": item.get("titleStatus") or "Title not stated",
        "damage": item.get("damage") or "Not stated",
        "source": "Facebook Marketplace (synced from Muse)",
        "sellerType": item.get("sellerType") or "Not stated",
        "phone": valid_phone(item.get("phone")),
        "sellerRating": item.get("sellerRating"),
        "listedAt": item.get("listingDate") or item.get("lastSeenAt"),
        "url": url,
        "imageUrl": image,
        "catch": item.get("catchText") or item.get("profitNote") or "Verify title, price and availability with seller",
        "profitScore": item.get("profitScore"),
        "suggestedOffer": dollars(item.get("suggestedOfferCents")),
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
    listings, seen = [], set()
    for item in items:
        if not str(item.get("source") or "").startswith("Facebook"):
            continue
        if item.get("hidden"):
            continue
        row = convert(item)
        if not row["url"] or row["url"] in seen:
            continue
        seen.add(row["url"])
        listings.append(row)
    with_phone = sum(1 for x in listings if x["phone"])
    payload = {
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "source": "Facebook Marketplace synced from Muse Vehicle Dashboard",
        "note": "Facebook cars synced from Muse, with seller phone numbers when the seller posted one in the ad. Confirm price, title and availability with the seller. No seller is messaged.",
        "listings": listings,
        "coverage": [{
            "source": "Facebook Marketplace",
            "status": "checked",
            "listingsKept": len(listings),
            "rawFound": len(listings),
            "note": f"Synced from Muse · {with_phone} car(s) with a seller phone number from the ad.",
        }],
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2) + "\n")
    with_photo = sum(1 for x in listings if x["imageUrl"])
    print(f"Wrote {out}: {len(listings)} Facebook car(s), {with_phone} with phone, {with_photo} with photo.")


if __name__ == "__main__":
    main(sys.argv)
