import unittest

from scripts.listing_rules import normalize_iso_utc, verified_posted_at
from scripts.sync_facebook import convert


def listing(**overrides):
    row = {
        "title": "2019 Toyota Prius Prime Limited",
        "source": "Facebook Marketplace",
        "city": "Atlanta",
        "state": "GA",
        "distanceMiles": 50,
        "distanceFromZip": "30168",
        "url": "https://www.facebook.com/marketplace/item/123",
    }
    row.update(overrides)
    return row


class ListingDateTests(unittest.TestCase):
    def test_sync_first_seen_is_not_reported_as_posted_time(self):
        row = convert(listing(
            firstSeenAt="2026-12-19T00:22:54.889Z",
        ))

        self.assertIsNone(row["listedAt"])
        self.assertIsNone(row["postedAt"])
        self.assertEqual(row["fetchedAt"], "2026-12-19T00:22:54Z")

    def test_source_listing_date_is_preserved(self):
        row = convert(listing(
            listingDate="2026-12-17T23:00:00Z",
            firstSeenAt="2026-12-19T00:22:54Z",
        ))

        self.assertEqual(row["postedAt"], "2026-12-17T23:00:00Z")
        self.assertEqual(row["listedAt"], row["postedAt"])
        self.assertEqual(row["postedAtSource"],
                         "Facebook Marketplace listing_created_at.utc")

    def test_facebook_creation_time_is_used_as_the_posted_time(self):
        row = convert(listing(
            postedAt=1797634800,
            postedAtSource="Facebook Marketplace created_time",
        ))

        self.assertEqual(row["postedAt"], "2026-12-18T23:00:00Z")

    def test_generic_created_at_is_not_used_as_the_posted_time(self):
        row = convert(listing(
            createdAt="2026-12-19T00:22:54.889Z",
        ))

        self.assertIsNone(row["listedAt"])
        self.assertIsNone(row["postedAt"])

    def test_offerup_source_creation_date_is_preserved(self):
        row = convert(listing(
            source="OfferUp",
            postedAt=1797634800000,
            postedAtSource="OfferUp postDate",
            url="https://offerup.com/item/detail/123",
        ))

        self.assertEqual(row["postedAt"], "2026-12-18T23:00:00Z")

    def test_offerup_generic_date_created_is_not_trusted(self):
        row = convert(listing(
            source="OfferUp",
            dateCreated=1797634800000,
            url="https://offerup.com/item/detail/123",
        ))

        self.assertIsNone(row["postedAt"])

    def test_auction_sale_date_is_not_used_as_posted_time(self):
        row = convert(listing(
            source="Copart",
            isAuction=True,
            listingDate="2026-12-22",
            firstSeenAt="2026-12-19T00:22:54Z",
            url="https://www.copart.com/lot/123",
            lotNumber="123",
        ))

        self.assertIsNone(row["listedAt"])
        self.assertEqual(row["auctionDate"], "2026-12-22")

    def test_auction_record_creation_time_is_not_used_as_posted_time(self):
        row = convert(listing(
            source="Copart",
            isAuction=True,
            createdAt="2026-12-19T00:22:54.889Z",
            url="https://www.copart.com/lot/123",
            lotNumber="123",
        ))

        self.assertIsNone(row["listedAt"])

    def test_verified_posted_epoch_milliseconds_are_normalized(self):
        self.assertEqual(
            verified_posted_at("OfferUp", 1797634800000, "OfferUp postDate"),
            ("2026-12-18T23:00:00Z", "OfferUp postDate"),
        )

    def test_crawl_time_is_not_used_as_a_posted_time(self):
        self.assertEqual(
            verified_posted_at("Facebook Marketplace", None, "firstSeenAt"),
            (None, None),
        )

    def test_generic_created_at_is_not_used_as_a_posted_time(self):
        self.assertEqual(
            verified_posted_at(
                "Facebook Marketplace", "2026-12-19T00:22:54Z", "createdAt"),
            (None, None),
        )

    def test_verified_epoch_is_normalized(self):
        self.assertEqual(
            normalize_iso_utc(1797634800000),
            "2026-12-18T23:00:00Z",
        )


if __name__ == "__main__":
    unittest.main()
