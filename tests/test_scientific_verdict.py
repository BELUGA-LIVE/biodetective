"""No-network regression tests for cautious evidence summaries."""

import unittest

from biodetective.cloud_pipeline import pilot_bes, scientific_verdict


class ScientificVerdictTests(unittest.TestCase):
    def test_no_records_is_insufficient_evidence(self):
        result = scientific_verdict([], 0)
        self.assertEqual(result["code"], "insufficient_evidence")
        self.assertEqual(result["label"], "Insufficient evidence")

    def test_unresolved_retrieved_records_are_inconclusive(self):
        evidence = [{"polarity": "insufficient"} for _ in range(3)]
        result = scientific_verdict(evidence, 3)
        self.assertEqual(result["code"], "inconclusive")

    def test_support_is_provisional_and_not_truth(self):
        result = scientific_verdict([{"polarity": "supporting"}], 1)
        self.assertEqual(result["code"], "support_detected")
        self.assertIn("provisional", result["summary"].lower())

    def test_contradiction_is_provisional(self):
        result = scientific_verdict([{"polarity": "contradicting"}], 1)
        self.assertEqual(result["code"], "contradiction_detected")

    def test_both_polarities_are_mixed(self):
        evidence = [{"polarity": "supporting"}, {"polarity": "contradicting"}]
        result = scientific_verdict(evidence, 2)
        self.assertEqual(result["code"], "mixed")

    def test_pilot_score_shows_its_denominator(self):
        evidence = [
            {"polarity": "supporting", "study_design": "experimental", "directness": "direct"},
            {"polarity": "supporting", "study_design": "experimental", "directness": "direct"},
            *[{"polarity": "insufficient"} for _ in range(16)],
        ]
        result = pilot_bes(evidence)
        self.assertEqual(result["score"], 100)
        self.assertEqual(result["classified_records"], 2)
        self.assertEqual(result["retrieved_records"], 18)
        self.assertEqual(result["insufficient"], 16)


if __name__ == "__main__":
    unittest.main()
