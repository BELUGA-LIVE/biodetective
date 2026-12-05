"""No-network tests for literature retrieval caching."""

import unittest
from unittest.mock import patch

from biodetective.web_research import _publication_type_label, literature_cache_stats, search_literature


class LiteratureCacheTests(unittest.TestCase):
    def test_successful_search_is_cached_and_copied_for_callers(self):
        query = "cache regression interleukin alpha"
        article = {
            "title": "Interleukin alpha example study",
            "year": "2023",
            "journal": "Example Journal",
            "authors": "A. Researcher",
            "doi": "10.1234/cache-test",
            "pmid": "123456",
            "abstract": "Interleukin alpha was studied in this example.",
            "url": "https://doi.org/10.1234/cache-test",
            "source_catalogs": ["Europe PMC / PubMed"],
            "publication_types": ["Journal Article"],
            "citation_count": 1,
            "access_level": "abstract",
        }
        before = literature_cache_stats()
        with (
            patch("biodetective.web_research._europe_pmc", return_value=[article]) as europe,
            patch("biodetective.web_research._openalex", return_value=[]) as openalex,
            patch("biodetective.web_research._crossref", return_value=[]) as crossref,
        ):
            first, first_warnings = search_literature([query], query)
            first[0]["title"] = "caller changed this"
            second, second_warnings = search_literature([query], query)

        self.assertEqual(first_warnings, [])
        self.assertEqual(second_warnings, [])
        self.assertEqual(second[0]["title"], "Interleukin alpha example study")
        self.assertEqual(second[0]["publication_type_label"], "Journal Article")
        self.assertEqual(europe.call_count, 1)
        self.assertEqual(openalex.call_count, 1)
        self.assertEqual(crossref.call_count, 1)
        self.assertEqual(literature_cache_stats()["hits"], before["hits"] + 1)

    def test_partial_source_failure_is_not_cached(self):
        query = "cache regression transient source failure"
        with (
            patch("biodetective.web_research._europe_pmc", side_effect=TimeoutError) as europe,
            patch("biodetective.web_research._openalex", return_value=[]),
            patch("biodetective.web_research._crossref", return_value=[]),
        ):
            first, first_warnings = search_literature([query], query)
            second, second_warnings = search_literature([query], query)

        self.assertIn("Europe PMC / PubMed search could not be completed.", first_warnings)
        self.assertEqual(first_warnings, second_warnings)
        self.assertEqual(europe.call_count, 2)

class PublicationTypeLabelTests(unittest.TestCase):
    def test_only_explicit_source_types_receive_category_labels(self):
        cases = [
            (["Preprint"], "Preprint"),
            (["Systematic Review"], "Review"),
            (["Clinical Trial"], "Clinical trial"),
            (["Research Article"], "Research article"),
            (["Journal Article"], "Journal Article"),
            ([], "Not indexed"),
        ]
        for source_types, expected in cases:
            with self.subTest(source_types=source_types):
                self.assertEqual(_publication_type_label(source_types), expected)



if __name__ == "__main__":
    unittest.main()
