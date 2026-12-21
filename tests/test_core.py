"""
Unit tests for the logic layer (no browser or GUI needed).

Run from the project folder:  python -m unittest discover tests
"""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd  # noqa: E402

from slf import data, geo  # noqa: E402


class GeoTests(unittest.TestCase):
    def test_zero_distance(self):
        self.assertAlmostEqual(geo.haversine(10.0, 76.3, 10.0, 76.3), 0.0)

    def test_one_degree_latitude(self):
        # one degree of latitude is about 111.19 km on a 6371 km sphere
        self.assertAlmostEqual(geo.haversine(10, 76, 11, 76), 111.19, places=1)

    def test_symmetric(self):
        d1 = geo.haversine(10.04, 76.32, 9.97, 76.28)
        d2 = geo.haversine(9.97, 76.28, 10.04, 76.32)
        self.assertAlmostEqual(d1, d2)

    def test_vectorised_matches_scalar(self):
        lats, lons = [10.0, 10.1, 9.9], [76.3, 76.4, 76.2]
        fast = geo.haversine_many(10.05, 76.35, lats, lons)
        slow = [geo.haversine(10.05, 76.35, a, b) for a, b in zip(lats, lons)]
        for x, y in zip(fast, slow):
            self.assertAlmostEqual(x, y, places=9)

    def test_compass(self):
        self.assertEqual(geo.compass_direction(geo.bearing(10, 76, 11, 76)), "North")
        self.assertEqual(geo.compass_direction(geo.bearing(10, 76, 10, 77)), "East")
        self.assertEqual(geo.compass_direction(geo.bearing(10, 76, 9, 75)), "South-West")


class DatasetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.df = data.load_data()

    def test_dataset_is_clean(self):
        self.assertEqual(len(self.df), 26)
        self.assertTrue(self.df["Location_ID"].is_unique)
        self.assertEqual(data.validate(self.df), [])

    def test_search(self):
        self.assertEqual(len(data.search(self.df, "cusat")), 1)
        self.assertGreaterEqual(len(data.search(self.df, "RAJAGIRI")), 3)
        self.assertTrue(data.search(self.df, "").empty)
        self.assertTrue(data.search(self.df, "kalamassery", "city").shape[0] >= 5)

    def test_get_by_id(self):
        self.assertEqual(data.get_by_id(self.df, "cu01")["Location_ID"], "CU01")
        self.assertIsNone(data.get_by_id(self.df, "CU99"))

    def test_nearest_sorted_and_excludes_start(self):
        start = data.get_by_id(self.df, "CU01")
        near = geo.nearest_locations(self.df, start["Latitude"], start["Longitude"], 5, "CU01")
        self.assertEqual(len(near), 5)
        self.assertNotIn("CU01", set(near["Location_ID"]))
        self.assertTrue(near["Distance_km"].is_monotonic_increasing)

    def test_radius(self):
        start = data.get_by_id(self.df, "CU02")
        inside = geo.within_radius(self.df, start["Latitude"], start["Longitude"], 1.0, "CU02")
        self.assertTrue((inside["Distance_km"] <= 1.0).all())
        self.assertIn("CU03", set(inside["Location_ID"]))  # St. Teresa's is next door

    def test_matrix(self):
        m = geo.distance_matrix(self.df)
        self.assertEqual(m.shape, (26, 26))
        self.assertTrue((m.to_numpy().diagonal() == 0).all())
        self.assertTrue((m == m.T).all().all())

    def test_pair_stats(self):
        s = geo.pair_stats(self.df)
        self.assertEqual(s["pairs"], 26 * 25 // 2)
        self.assertLess(s["closest"]["km"], s["average_km"])
        self.assertLess(s["average_km"], s["farthest"]["km"])


class LoadingTests(unittest.TestCase):
    def test_missing_file(self):
        with self.assertRaises(data.DataError):
            data.load_data("/no/such/file.csv")

    def test_bad_coordinates_are_caught(self):
        bad = pd.DataFrame([{
            "Location_ID": "X1", "Location_Name": "Test", "Category": "C", "Type": "College",
            "Full_Address": "A", "City": "B", "Latitude": 76.3, "Longitude": 10.0,  # swapped!
        }])
        path = Path(tempfile.mkdtemp()) / "bad.csv"
        bad.to_csv(path, index=False)
        with self.assertRaises(data.DataError):
            data.load_data(path)


if __name__ == "__main__":
    unittest.main()
