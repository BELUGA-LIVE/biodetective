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


class CitationValidationTests(unittest.TestCase):
    def test_removes_out_of_range_references_and_keeps_valid_numbers(self):
        from biodetective.cloud_pipeline import _validate_citation_references

        text, audit = _validate_citation_references("Supported [1, 2, 9]. Unknown [0].", 2)
        self.assertEqual(text, "Supported [1, 2]. Unknown.")
        self.assertEqual(audit["valid_references"], [1, 2])
        self.assertEqual(audit["removed_references"], [0, 9])

    def test_per_record_text_can_only_reference_its_own_source(self):
        from biodetective.cloud_pipeline import _validate_citation_references

        text, audit = _validate_citation_references("Finding [1, 2].", 2, {2})
        self.assertEqual(text, "Finding [2].")
        self.assertEqual(audit["valid_references"], [2])
        self.assertEqual(audit["removed_references"], [1])

    def test_classification_sanitizes_all_synthesis_fields_and_record_cards(self):
        from unittest.mock import patch
        from biodetective.cloud_pipeline import _classify

        generated = {
            "evidence": [
                {"article_index": 0, "polarity": "supporting", "finding_summary": "Finding [1, 8]"},
                {"article_index": 1, "polarity": "supporting", "finding_summary": "Finding [1]"},
            ],
            "summary": "Candidate support [1, 99].",
            "major_uncertainty": "Scope is unclear [7].",
            "next_validation": "Repeat [2].",
        }
        articles = [
            {"title": "Study one", "abstract": "An abstract.", "doi": "10.1/one", "source_catalogs": ["PubMed"]},
            {"title": "Study two", "abstract": "Another abstract.", "doi": "10.1/two", "source_catalogs": ["Europe PMC"]},
        ]
        with patch("biodetective.cloud_pipeline.response_json", return_value=generated):
            evidence, synthesis = _classify("A biological claim", {"relationships": []}, articles, "", "model", "medium")

        self.assertEqual(evidence[0]["finding_summary"], "Finding [1]")
        self.assertEqual(evidence[1]["finding_summary"], "Finding")
        self.assertEqual(synthesis["summary"], "Candidate support [1].")
        self.assertEqual(synthesis["major_uncertainty"], "Scope is unclear.")
        self.assertEqual(synthesis["next_validation"], "Repeat [2].")
        self.assertEqual(synthesis["citation_audit"]["source_count"], 2)
        self.assertFalse(synthesis["citation_audit"]["semantic_support_verified"])


    def test_report_explains_limits_of_reference_number_checks(self):
        from biodetective.cloud_pipeline import investigation_markdown

        report = investigation_markdown({
            "provider_notices": [],
            "evidence": [],
            "bes": {"supporting": 0, "contradicting": 0, "insufficient": 0, "score": None, "label": "Unscored"},
            "verdict": {"label": "Inconclusive"},
            "assessment": "No conclusion.",
            "summary": "No source candidates.",
            "analysis": {"hypotheses": []},
            "weakest_relationship": None,
            "strongest_relationship": None,
            "major_uncertainty": "The sample is incomplete.",
            "next_validation": "Review the search terms.",
            "citation_audit": {"source_count": 2},
            "articles": [],
        })

        self.assertIn("2 source record numbers were in scope", report)
        self.assertIn("does not verify that a paper supports", report)


if __name__ == "__main__":
    unittest.main()
