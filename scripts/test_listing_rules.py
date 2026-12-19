#!/usr/bin/env python3
"""Regression tests for postedAt semantics and the 800-mile rule."""
import unittest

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
