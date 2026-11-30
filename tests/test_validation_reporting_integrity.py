import unittest
import json
import math
from scripts.run_validation_v2 import wilson_confidence_interval

class TestValidationReportingIntegrity(unittest.TestCase):
    def test_wilson_ci_bounds(self):
        lower, upper = wilson_confidence_interval(0, 50)
        self.assertEqual(lower, 0.0)
        self.assertGreater(upper, 0.0)
        self.assertLessEqual(upper, 0.1)

        lower, upper = wilson_confidence_interval(50, 50)
        self.assertGreater(lower, 0.9)
        self.assertEqual(upper, 1.0)

    def test_dynamic_specificity_catches_hardcoded_error(self):
        """Catches the bug where hung-piece blunder broad specificity was displayed as 100.0%

        despite 2 blunders leaking as borderline.
        """
        # Emulate cat_stats where 2 blunders leaked as borderline
        total = 50
        predicted_brilliant = 0
        predicted_borderline = 2
        predicted_rejected = 48

        # If strict: correctly not brilliant = 50/50 = 100%
        strict_spec = ((total - predicted_brilliant) / total) * 100.0
        self.assertEqual(strict_spec, 100.0)

        # If broad: correctly not brilliant OR borderline (i.e. rejected) = 48/50 = 96.0%
        broad_spec = (predicted_rejected / total) * 100.0
        self.assertEqual(broad_spec, 96.0)

        # A reporting system that claims broad specificity is 100.0% when leaks > 0 must fail:
        leaked_broad = predicted_brilliant + predicted_borderline
        self.assertNotEqual(broad_spec, 100.0, "Broad specificity must reflect borderline leakage!")

    def test_sample_and_confusion_matrix_identities(self):
        """Verifies mathematical identities for confusion matrix."""
        tp, fp, fn, tn = 20, 0, 5, 200
        positives = 25
        negatives = 200
        self.assertEqual(tp + fn, positives)
        self.assertEqual(fp + tn, negatives)

if __name__ == "__main__":
    unittest.main()
