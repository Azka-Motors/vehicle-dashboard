import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import search

class Collectors(unittest.TestCase):
    def test_govdeals_mapper(self):
        raw = search.govdeals_asset_to_raw({
            "assetShortDescription": "2015 Toyota Prius", "assetLongDescription": "salvage",
            "assetBidPrice": 900, "locationCity": "Atlanta", "locationState": "GA",
            "assetId": 123, "accountId": 456, "lotNumber": "456-123",
            "assetAuctionEndDate": "2027-01-10T18:00:00Z"})
        self.assertEqual(raw["url"], "https://www.govdeals.com/en/asset/123/456")
        self.assertEqual(raw["priceType"], "current-bid")
        item = search.classify(raw)
        self.assertIsNotNone(item); self.assertTrue(item["isAuction"])
    def test_iaa_parser_acv_not_price(self):
        text = ("2023 BMW X7 XDRIVE40I Stock #: 46349700 Front End Collision "
                "39,991 mi Stationary Deployed Key Available Atlanta South (Georgia) "
                "ACV: $49,622 USD Auction Not Assigned")
        rows = search.parse_iaa_listing_page(text)
        self.assertEqual(len(rows), 1)
        self.assertIsNone(rows[0]["price"])
        self.assertEqual((rows[0]["city"], rows[0]["state"]), ("Atlanta", "GA"))
    def test_craigslist_rdf(self):
        xml = """<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
          xmlns="http://purl.org/rss/1.0/" xmlns:dc="http://purl.org/dc/elements/1.1/"
          xmlns:enc="http://purl.oclc.org/ooxml/">
          <item rdf:about="https://atlanta.craigslist.org/cto/d/x/1.html">
          <title>2012 Toyota Prius salvage - $1500 (Atlanta)</title>
          <link>https://atlanta.craigslist.org/cto/d/x/1.html</link>
          <description>Atlanta, GA needs work</description>
          <dc:date>2026-12-31T20:00:00-05:00</dc:date>
          <enc:enclosure resource="https://images.craigslist.org/x.jpg"/>
          </item></rdf:RDF>"""
        rows = search.parse_rss(xml, "Craigslist", "atlanta")
        self.assertEqual(len(rows), 1)
        self.assertIsNotNone(rows[0]["postedAt"])
        self.assertEqual(rows[0]["imageUrl"], "https://images.craigslist.org/x.jpg")
if __name__ == "__main__":
    unittest.main()
