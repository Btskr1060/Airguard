"""Unit checks for the forecast module using clearly synthetic in-memory rows."""

import math
import unittest

from datetime import datetime

from ml.forecast import MODEL_FEATURES, make_model_features


class ForecastTests(unittest.TestCase):
    def test_saved_model_feature_order(self):
        weather = {"observed_at": datetime(2026, 5, 4, 13), "temperature_c": 28,
                   "relative_humidity_pct": 62, "wind_speed_10m_kmh": 9}
        row = make_model_features(weather, 11.0168, 76.9558)
        self.assertEqual(list(row), MODEL_FEATURES)
        self.assertEqual(row["day"], 4)
        self.assertEqual(row["dayofweek"], 0)
        self.assertTrue(all(math.isfinite(float(row[name])) for name in MODEL_FEATURES))


if __name__ == "__main__":
    unittest.main()
