import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from scripts.search import BASE_ZIP, RADIUS_MILES, facebook_links
from scripts.sync_facebook import _clean_catch, convert, main


class ListingGeographyTests(unittest.TestCase):
    def test_facebook_searches_use_zip_30168_and_800_miles(self):
        self.assertEqual(BASE_ZIP, "30168")
        self.assertEqual(RADIUS_MILES, 800)
        for link in facebook_links():
            params = parse_qs(urlsplit(link["url"]).query)
            self.assertEqual(params["radius"], ["800"])

    def test_far_non_florida_listing_is_outside_focus_area(self):
        row = convert({
            "title": "2012 Toyota Prius",
            "category": "prius_early",
            "distanceMi": 801,
            "distanceFromZip": BASE_ZIP,
            "state": "NC",
            "url": "https://example.com/car/1",
        })

        self.assertIsNone(row)

    def test_far_florida_listing_is_outside_hard_limit(self):
        row = convert({
            "title": "2012 Toyota Prius",
            "category": "prius_early",
            "distanceMi": 900,
            "distanceFromZip": BASE_ZIP,
            "state": "fl",
            "url": "https://example.com/car/2",
        })

        self.assertIsNone(row)

    def test_high_trim_prius_is_also_limited_to_800_miles(self):
        row = convert({
            "title": "2019 Toyota Prius Limited",
            "category": "prius_high_trim",
            "distanceMi": 1900,
            "distanceFromZip": BASE_ZIP,
            "state": "CA",
            "url": "https://example.com/car/3",
        })

        self.assertIsNone(row)

    def test_unknown_distance_is_excluded_because_radius_cannot_be_verified(self):
        row = convert({
            "title": "2012 Toyota Prius",
            "category": "prius_early",
            "state": "NC",
            "url": "https://example.com/car/4",
        })

        self.assertIsNone(row)

    def test_old_600_mile_warning_is_removed_from_synced_catch(self):
        row = convert({
            "title": "2012 Toyota Prius",
            "category": "prius_early",
            "distanceMi": 800,
            "distanceFromZip": BASE_ZIP,
            "state": "NC",
            "catchText": "Updated recently; beyond ~600 mi; no phone",
            "url": "https://example.com/car/10",
        })

        catch = _clean_catch(row)
        self.assertNotIn("600 mi", catch)
        self.assertIn("no phone", catch)

    def test_listing_at_800_mile_boundary_remains_in_scope(self):
        row = convert({
            "title": "2012 Toyota Prius",
            "category": "prius_early",
            "distanceMi": 800,
            "distanceFromZip": BASE_ZIP,
            "state": "NC",
            "url": "https://example.com/car/5",
        })

        self.assertIsNotNone(row)
        self.assertEqual(row["distanceMiles"], 800)

    def test_import_excludes_every_out_of_radius_and_unknown_listing(self):
        listings = [
            {
                "title": "2012 Toyota Prius",
                "category": "prius_early",
                "distanceMi": 801,
                "distanceFromZip": BASE_ZIP,
                "state": "NC",
                "url": "https://example.com/car/6",
            },
            {
                "title": "2019 Toyota Prius Limited",
                "category": "prius_high_trim",
                "distanceMi": 750,
                "distanceFromZip": BASE_ZIP,
                "state": "CA",
                "url": "https://example.com/car/7",
            },
            {
                "title": "2019 Toyota Prius Limited",
                "category": "prius_high_trim",
                "distanceMi": 1900,
                "distanceFromZip": BASE_ZIP,
                "state": "CA",
                "url": "https://example.com/car/8",
            },
            {
                "title": "2012 Toyota Prius",
                "category": "prius_early",
                "state": "NC",
                "url": "https://example.com/car/9",
            },
        ]
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "input.json"
            output = Path(directory) / "output.json"
            source.write_text(json.dumps(listings))
            with contextlib.redirect_stdout(io.StringIO()):
                main(["sync_facebook.py", str(source), str(output)])
            result = json.loads(output.read_text())

        self.assertEqual(len(result["listings"]), 1)
        self.assertEqual(result["listings"][0]["category"], "prius-high-trim")
        self.assertEqual(result["excludedDistance"], 3)


if __name__ == "__main__":
    unittest.main()
