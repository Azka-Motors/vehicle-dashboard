import unittest

from scripts.search import source_posted_at
from scripts.sync_facebook import convert, normalize_source_timestamp


class ListingDateTests(unittest.TestCase):
    def test_sync_first_seen_is_not_reported_as_posted_time(self):
        row = convert({
            "title": "2019 Toyota Prius Prime Limited",
            "source": "Facebook Marketplace",
            "firstSeenAt": "2026-12-19T00:22:54.889Z",
            "url": "https://www.facebook.com/marketplace/item/123",
        })

        self.assertIsNone(row["listedAt"])
        self.assertEqual(row["firstSeenAt"], "2026-12-19T00:22:54.889Z")

    def test_source_listing_date_is_preserved(self):
        row = convert({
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
            "title": "2019 Toyota Prius Prime Limited",
            "source": "Facebook Marketplace",
            "created_time": 1797634800,
            "url": "https://www.facebook.com/marketplace/item/123",
        })

        self.assertEqual(row["listedAt"], "2026-12-18T23:00:00+00:00")

    def test_generic_created_at_is_not_used_as_the_posted_time(self):
        row = convert({
            "title": "2019 Toyota Prius Prime Limited",
            "source": "Facebook Marketplace",
            "createdAt": "2026-12-19T00:22:54.889Z",
            "url": "https://www.facebook.com/marketplace/item/123",
        })

        self.assertIsNone(row["listedAt"])

    def test_offerup_source_creation_date_is_preserved(self):
        row = convert({
            "title": "2019 Toyota Prius Prime Limited",
            "source": "OfferUp",
            "dateCreated": 1797634800000,
            "url": "https://offerup.com/item/detail/123",
        })

        self.assertEqual(row["listedAt"], "2026-12-18T23:00:00+00:00")

    def test_auction_sale_date_is_not_used_as_posted_time(self):
        row = convert({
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
            "2026-12-18T23:00:00+00:00",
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
            "2026-12-18T23:00:00+00:00",
        )


if __name__ == "__main__":
    unittest.main()
