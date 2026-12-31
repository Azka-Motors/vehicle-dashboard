import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from sync_facebook import sanitize_hot_deal_alerts


class HotDealAlertsTest(unittest.TestCase):
    def test_offerup_status_is_public_safe(self):
        out = sanitize_hot_deal_alerts({
            "checkedAt": "2026-12-31T11:47:00Z",
            "items": [{
                "listingId": "offerup-aef287b23ad5a0e6",
                "platform": "OfferUp",
                "title": "2014 Lexus CT 200h",
                "url": "https://offerup.com/item/detail/c8210c80-6c4f-3208-864d-6cdb90aaf7f8/",
                "price": 2600,
                "city": "Pompano Beach",
                "state": "FL",
                "status": "messaged",
                "messagedAt": "2026-12-31T11:47:00Z",
                "sellerName": "private seller",
                "threadUrl": "https://offerup.com/inbox/message/private",
                "threadId": "private",
                "replyText": "private reply",
                "phone": "private",
            }],
        })
        self.assertEqual(out["messagedCount"], 1)
        self.assertEqual(out["replyCount"], 0)
        self.assertEqual(out["items"][0]["platform"], "OfferUp")
        self.assertEqual(out["items"][0]["status"], "messaged")
        for private_key in ("sellerName", "threadUrl", "threadId", "replyText", "phone"):
            self.assertNotIn(private_key, out["items"][0])


if __name__ == "__main__":
    unittest.main()
