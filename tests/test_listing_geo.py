import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from scripts.sync_facebook import convert, main, outside_focus_area


class ListingGeographyTests(unittest.TestCase):
    def test_far_non_florida_listing_is_outside_focus_area(self):
        row = convert({
            "title": "2012 Toyota Prius",
            "category": "prius_early",
            "distanceMi": 601,
            "state": "NC",
            "url": "https://example.com/car/1",
        })

        self.assertTrue(outside_focus_area(row))

    def test_far_florida_listing_remains_in_scope(self):
        row = convert({
            "title": "2012 Toyota Prius",
            "category": "prius_early",
            "distanceMi": 900,
            "state": "fl",
            "url": "https://example.com/car/2",
        })

        self.assertFalse(outside_focus_area(row))

    def test_high_trim_prius_remains_nationwide(self):
        row = convert({
            "title": "2019 Toyota Prius Limited",
            "category": "prius_high_trim",
            "distanceMi": 1900,
            "state": "CA",
            "url": "https://example.com/car/3",
        })

        self.assertFalse(outside_focus_area(row))

    def test_unknown_distance_is_retained_without_claiming_locality(self):
        row = convert({
            "title": "2012 Toyota Prius",
            "category": "prius_early",
            "state": "NC",
            "url": "https://example.com/car/4",
        })

        self.assertIsNone(row["distanceMiles"])
        self.assertFalse(outside_focus_area(row))

    def test_listing_at_radius_boundary_remains_in_scope(self):
        row = convert({
            "title": "2012 Toyota Prius",
            "category": "prius_early",
            "distanceMi": 600,
            "state": "NC",
            "url": "https://example.com/car/5",
        })

        self.assertFalse(outside_focus_area(row))

    def test_import_excludes_far_standard_listing_and_keeps_national_high_trim(self):
        listings = [
            {
                "title": "2012 Toyota Prius",
                "category": "prius_early",
                "distanceMi": 601,
                "state": "NC",
                "url": "https://example.com/car/6",
            },
            {
                "title": "2019 Toyota Prius Limited",
                "category": "prius_high_trim",
                "distanceMi": 1900,
                "state": "CA",
                "url": "https://example.com/car/7",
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
        self.assertEqual(result["excludedOutOfArea"], 1)


if __name__ == "__main__":
    unittest.main()
