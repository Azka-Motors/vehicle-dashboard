import unittest

from scripts.search import source_posted_at
from scripts.sync_facebook import convert, normalize_source_timestamp


class ListingDateTests(unittest.TestCase):
    def test_sync_first_seen_is_not_reported_as_posted_time(self):
        row = convert({
            "distanceMi": 100,
            "title": "2019 Toyota Prius Prime Limited",
            "source": "Facebook Marketplace",
            "firstSeenAt": "2026-12-19T00:22:54.889Z",
            "url": "https://www.facebook.com/marketplace/item/123",
        })

        self.assertIsNone(row["listedAt"])
        self.assertEqual(row["firstSeenAt"], "2026-12-19T00:22:54.889Z")

    def test_source_listing_date_is_preserved(self):
        row = convert({
            "distanceMi": 100,
            "title": "2019 Toyota Prius Prime Limited",
            "source": "Facebook Marketplace",
            "listingDate": "2026-12-17T23:00:00Z",
            "firstSeenAt": "2026-12-19T00:22:54Z",
            "url": "https://www.facebook.com/marketplace/item/123",
        })

        self.assertEqual(row["listedAt"], "2026-12-17T23:00:00Z")
        self.assertEqual(row["firstSeenAt"], "2026-12-19T00:22:54Z")

    def test_facebook_creation_time_is_used_as_the_posted_time(self):
        row = convert({
            "distanceMi": 100,
            "title": "2019 Toyota Prius Prime Limited",
            "source": "Facebook Marketplace",
            "created_time": 1797634800,
            "url": "https://www.facebook.com/marketplace/item/123",
        })

        self.assertEqual(row["listedAt"], "2026-12-18T23:00:00Z")

    def test_generic_created_at_is_not_used_as_the_posted_time(self):
        row = convert({
            "distanceMi": 100,
            "title": "2019 Toyota Prius Prime Limited",
            "source": "Facebook Marketplace",
            "createdAt": "2026-12-19T00:22:54.889Z",
            "url": "https://www.facebook.com/marketplace/item/123",
        })

        self.assertIsNone(row["listedAt"])

    def test_offerup_source_creation_date_is_preserved(self):
        row = convert({
            "distanceMi": 100,
            "title": "2019 Toyota Prius Prime Limited",
            "source": "OfferUp",
            "dateCreated": 1797634800000,
            "url": "https://offerup.com/item/detail/123",
        })

        self.assertEqual(row["listedAt"], "2026-12-18T23:00:00Z")

    def test_auction_sale_date_is_not_used_as_posted_time(self):
        row = convert({
            "distanceMi": 100,
            "title": "2019 Toyota Prius Prime Limited",
            "source": "Copart",
            "isAuction": True,
            "listingDate": "2026-12-22",
            "firstSeenAt": "2026-12-19T00:22:54Z",
            "url": "https://www.copart.com/lot/123",
            "lotNumber": "123",
        })

        self.assertIsNone(row["listedAt"])
        self.assertEqual(row["auctionDate"], "2026-12-22")

    def test_auction_record_creation_time_is_not_used_as_posted_time(self):
        row = convert({
            "distanceMi": 100,
            "title": "2019 Toyota Prius Prime Limited",
            "source": "Copart",
            "isAuction": True,
            "createdAt": "2026-12-19T00:22:54.889Z",
            "url": "https://www.copart.com/lot/123",
            "lotNumber": "123",
        })

        self.assertIsNone(row["listedAt"])

    def test_offerup_posted_epoch_milliseconds_are_normalized(self):
        self.assertEqual(
            source_posted_at({"dateCreated": 1797634800000}),
            "2026-12-18T23:00:00Z",
        )

    def test_crawl_time_is_not_used_as_a_posted_time(self):
        self.assertIsNone(source_posted_at({
            "firstSeenAt": "2026-12-19T00:22:54Z",
            "lastSeenAt": "2026-12-19T01:22:54Z",
        }))

    def test_generic_created_at_is_not_used_as_a_posted_time(self):
        self.assertIsNone(source_posted_at({
            "createdAt": "2026-12-19T00:22:54Z",
        }))

    def test_numeric_string_seen_time_is_normalized(self):
        self.assertEqual(
            normalize_source_timestamp("1797634800000"),
            "2026-12-18T23:00:00Z",
        )


if __name__ == "__main__":
    unittest.main()


class SyncInvariantTests(unittest.TestCase):
    def test_fetched_and_synced_never_become_posted(self):
        row = convert({
            "distanceMi": 100,
            "title": "2019 Toyota Prius Prime Limited", "source": "Facebook Marketplace",
            "distanceMi": 100, "fetchedAt": "2026-12-31T00:00:00Z",
            "syncedAt": "2026-12-31T01:00:00Z",
            "url": "https://www.facebook.com/marketplace/item/999",
        }, synced_at="2026-12-31T01:00:00Z")
        self.assertIsNone(row["postedAt"])
        self.assertIsNone(row["postedAtSource"])
        self.assertEqual(row["fetchedAt"], "2026-12-31T00:00:00Z")
        self.assertEqual(row["syncedAt"], "2026-12-31T01:00:00Z")

    def test_explicitly_sold_moves_to_sold_tab_and_duplicates_excluded(self):
        import contextlib, io, json, tempfile
        from pathlib import Path
        from scripts.sync_facebook import main
        base = {"title": "2019 Toyota Prius Limited", "source": "Facebook Marketplace",
                "distanceMi": 100, "price": 9000, "city": "Atlanta", "state": "GA",
                "creation_date": "2026-12-30T00:00:00Z",
                "url": "https://www.facebook.com/marketplace/item/111"}
        listings = [base, dict(base), dict(base, listing_status="Sold",
                    url="https://www.facebook.com/marketplace/item/222")]
        with tempfile.TemporaryDirectory() as d:
            src, out = Path(d)/"in.json", Path(d)/"out.json"
            src.write_text(json.dumps(listings))
            with contextlib.redirect_stdout(io.StringIO()):
                main(["sync_facebook.py", str(src), str(out)])
            result = json.loads(out.read_text())
        self.assertEqual(len(result["listings"]), 1)
        self.assertEqual(result["excludedSold"], 1)
        self.assertFalse(result["listings"][0]["sold"])
        self.assertEqual(len(result["soldListings"]), 1)
        self.assertTrue(result["soldListings"][0]["sold"])

class AccordRemovedTest(unittest.TestCase):
    def test_accord_excluded(self):
        import sys
        sys.path.insert(0, "scripts")
        from sync_facebook import category_for
        self.assertEqual(category_for({"title":"2022 Honda Accord Hybrid EX-L","year":2022,"category":"accord"}), "accord-removed")
        self.assertEqual(category_for({"title":"2019 Honda Accord","year":2019}), "accord-removed")

class MinYear2006Test(unittest.TestCase):
    def test_before_2006_excluded_unknown_flagged(self):
        import sys
        sys.path.insert(0, "scripts")
        from sync_facebook import year_of, _eligibility_reason, MIN_YEAR
        self.assertEqual(MIN_YEAR, 2006)
        self.assertEqual(year_of({"title": "01 4Runner"}), 2001)
        self.assertEqual(year_of({"title": "2005 Toyota 4Runner"}), 2005)
        self.assertIsNone(year_of({"title": "Toyota 4runner"}))
        self.assertIn("before 2006", _eligibility_reason({}, {"title": "2005 Toyota 4Runner", "year": 2005, "category": "4runner"}))
        self.assertIsNone(_eligibility_reason({}, {"title": "Toyota 4runner", "year": None, "category": "4runner"}))
        self.assertIsNone(_eligibility_reason({}, {"title": "2006 Toyota 4Runner", "year": 2006, "category": "4runner"}))
