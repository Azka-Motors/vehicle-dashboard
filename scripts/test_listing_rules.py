#!/usr/bin/env python3
"""Regression tests for postedAt semantics and the 800-mile rule."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import search
import sync_facebook


FACEBOOK = {
    "source": "Facebook Marketplace",
    "title": "2012 Toyota Prius",
    "category": "prius_early",
    "url": "https://www.facebook.com/marketplace/item/1875580433450884",
    "city": "Orlando",
    "state": "FL",
    "listingDate": "2026-12-19T01:47:40.000Z",
    "firstSeenAt": "2026-12-19T02:57:55.626Z",
    "lastSeenAt": "2026-12-19T03:00:00Z",
    "priceCents": 320000,
}


class PostedAtRules(unittest.TestCase):
    def test_facebook_original_posting_time_and_invariance(self):
        first = sync_facebook.convert(
            dict(FACEBOOK), synced_at="2026-12-19T04:00:00Z")
        second = sync_facebook.convert(
            {**FACEBOOK, "fetchedAt": "2027-01-01T00:00:00Z",
             "lastSeenAt": "2027-01-02T00:00:00Z"},
            synced_at="2027-01-03T00:00:00Z")
        self.assertEqual(first["postedAt"], "2026-12-19T01:47:40Z")
        self.assertEqual(first["postedAtSource"],
                         "Facebook Marketplace listing_created_at.utc")
        self.assertEqual(first["postedAt"], second["postedAt"])
        self.assertNotEqual(first["fetchedAt"], second["fetchedAt"])
        self.assertNotEqual(first["syncedAt"], second["syncedAt"])
        self.assertEqual(first["listedAt"], first["postedAt"])

    def test_missing_or_unverified_dates_stay_null(self):
        for source, extra in (
            ("OfferUp", {"listingDate": "2026-12-14"}),
            ("Craigslist", {"listingDate": "2026-12-15T12:04:00"}),
            ("Copart", {"listingDate": "2026-12-21", "isAuction": True}),
        ):
            row = sync_facebook.convert(
                {**FACEBOOK, "source": source,
                 "url": "https://example.com/listing", **extra},
                synced_at="2026-12-19T04:00:00Z")
            self.assertIsNone(row["postedAt"], source)
            self.assertIsNone(row["postedAtSource"], source)
            self.assertIsNone(row["listedAt"], source)
        auction = sync_facebook.convert(
            {**FACEBOOK, "source": "Copart", "isAuction": True,
             "listingDate": "2026-12-21"},
            synced_at="2026-12-19T04:00:00Z")
        self.assertEqual(auction["auctionDate"], "2026-12-21")

    def test_explicitly_sold_listings_go_to_sold_tab(self):
        sold_rows = (
            {"status": "sold"},
            {"listingStatus": "marked_sold"},
            {"isSold": True},
            {"sold": "yes"},
        )
        for sold in sold_rows:
            self.assertTrue(sync_facebook.is_sold_listing(sold))
            row = search.classify({
                "title": "2012 Toyota Prius salvage",
                "description": "needs repair",
                "price": 2000,
                "url": "https://offerup.com/item/detail/sold",
                "source": "OfferUp",
                "city": "Atlanta",
                "state": "GA",
                **sold,
            })
            self.assertTrue(row["sold"])

    def test_sold_as_is_description_is_not_a_sold_status(self):
        self.assertFalse(sync_facebook.is_sold_listing({
            "status": "active",
            "description": "Sold as-is; needs a hybrid battery",
        }))

    def test_offerup_finance_bait_is_rejected(self):
        self.assertIsNone(search.classify({
            "title": "2018 Toyota 4Runner 4x4 4999 down se va w.a.c",
            "description": "",
            "price": None,
            "url": "https://offerup.com/item/detail/finance-bait",
            "source": "OfferUp",
            "city": "Houston",
            "state": "TX",
        }))

    def test_muse_import_moves_explicitly_sold_to_sold_tab(self):
        active = {
            **FACEBOOK,
            "title": "2012 Toyota Prius salvage",
            "priceCents": 200000,
            "status": "active",
        }
        sold = {
            **active,
            "url": "https://www.facebook.com/marketplace/item/987",
            "isSold": True,
        }
        with tempfile.TemporaryDirectory() as temp_dir:
            input_path = Path(temp_dir) / "muse.json"
            output_path = Path(temp_dir) / "facebook.json"
            input_path.write_text(json.dumps([active, sold]))

            sync_facebook.main([
                "sync_facebook.py", str(input_path), str(output_path),
            ])

            exported = json.loads(output_path.read_text())
        self.assertEqual(len(exported["listings"]), 1)
        self.assertEqual(exported["listings"][0]["url"], active["url"])
        self.assertEqual(len(exported["soldListings"]), 1)
        self.assertTrue(exported["soldListings"][0]["sold"])

    def test_offerup_search_keeps_explicitly_sold_for_sold_tab(self):
        data = {
            "props": {"pageProps": {"searchFeedResponse": {"looseTiles": [
                {"listing": {
                    "listingId": "sold", "title": "2012 Toyota Prius",
                    "locationName": "Atlanta, GA", "status": "sold",
                }},
                {"listing": {
                    "listingId": "active", "title": "2012 Toyota Prius",
                    "locationName": "Atlanta, GA", "price": "$2,000",
                    "status": "active",
                }},
            ]}}}
        }
        page = '<script id="__NEXT_DATA__">' + json.dumps(data) + "</script>"
        with patch.object(search, "fetch", return_value=(200, page)) as fetch:
            rows, ok = search._offerup_query("toyota prius")

        self.assertTrue(ok)
        self.assertIn("sort=-posted", fetch.call_args.args[0])
        self.assertEqual(len(rows), 2)
        self.assertTrue(any(r["sold"] and r["url"].endswith("/sold") for r in rows))

    def test_offerup_search_covers_high_trim_prius_variants(self):
        with patch.object(search.time, "sleep"), patch.object(search, "_offerup_query", return_value=([], True)) as query:
            search.search_offerup()

        queries = {call.args[0] for call in query.call_args_list}
        self.assertTrue({
            "prius prime advanced", "prius prime limited", "prius prime xle",
            "prius prime xse", "prius four touring", "prius four",
            "prius xle", "prius limited",
        }.issubset(queries))

    def test_unknown_and_over_800_miles_excluded(self):
        self.assertIsNone(sync_facebook.convert(
            {**FACEBOOK, "city": "Nowhere", "state": "ZZ"}))
        self.assertIsNone(sync_facebook.convert(
            {**FACEBOOK, "city": "Denver", "state": "CO"}))
        self.assertIsNone(search.classify({
            "title": "2011 Toyota Prius salvage",
            "description": "salvage",
            "price": 2000,
            "url": "https://offerup.com/item/detail/example",
            "source": "OfferUp",
            "city": "Nowhere",
            "state": "ZZ",
            "postedAt": None,
            "fetchedAt": "2026-12-19T04:00:00Z",
        }))

    def test_craigslist_rss_provenance(self):
        row = search.classify({
            "title": "2011 Toyota Prius salvage",
            "description": "salvage",
            "price": 2000,
            "url": "https://atlanta.craigslist.org/example",
            "source": "Craigslist",
            "city": "Atlanta",
            "state": "GA",
            "postedAt": "2026-12-18T12:00:00-05:00",
            "postedAtSource": "Craigslist RSS dc:date",
            "fetchedAt": "2026-12-19T04:00:00Z",
            "sellerType": "Private — Craigslist owner",
        })
        self.assertEqual(row["postedAt"], "2026-12-18T17:00:00Z")
        self.assertEqual(row["postedAtSource"], "Craigslist RSS dc:date")
        self.assertEqual(row["distanceFromZip"], "30168")


if __name__ == "__main__":
    unittest.main()

class PartsRules(unittest.TestCase):
    def test_brake_booster_screenshot_excluded(self):
        # $200 OfferUp "2015 Prius", photo was a brake booster.
        self.assertIsNotNone(sync_facebook.parts_reason(
            {"title": "2015 Toyota Prius", "price": 200, "source": "OfferUp"}))
        self.assertIsNone(search.classify({
            "title": "2015 Toyota Prius", "description": "brake booster",
            "price": 200, "url": "https://offerup.com/item/detail/parts",
            "source": "OfferUp", "city": "Atlanta", "state": "GA"}))

    def test_whole_problem_car_stays(self):
        self.assertIsNone(sync_facebook.parts_reason(
            {"title": "2015 Toyota Prius", "price": 1200,
             "damage": "Battery/brake booster, tow"}))
        self.assertIsNone(sync_facebook.parts_reason(
            {"title": "2010 Toyota Prius", "price": 1997,
             "damage": "FOR PARTS ONLY. Selling entire vehicle only. "
                       "Individual parts will not be sold separately"}))

    def test_part_out_and_component_title(self):
        # Peace 2026-12-31: part-out whole vehicles are okay.
        self.assertIsNone(sync_facebook.parts_reason(
            {"title": "2012 Toyota Prius part out.", "price": None}))
        self.assertIsNone(sync_facebook.parts_reason(
            {"title": "2010 Toyota Prius Four", "price": 3900,
             "damage": "Parts listing",
             "partsExcludedReason": "parts/part-out listing — not a confirmed whole car"}))
        self.assertIsNotNone(sync_facebook.parts_reason(
            {"title": "Prius hybrid battery for sale", "price": 600}))

    def test_auction_low_bid_exempt(self):
        self.assertIsNone(sync_facebook.parts_reason(
            {"title": "2012 Toyota Prius", "price": 200,
             "source": "Copart", "isAuction": True}))
