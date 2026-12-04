from __future__ import annotations

import io
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from biodetective.drugforge_api import DrugForgeError, load_activities, search_compound
import biodetective.webapp as webapp


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *_args):
        self.close()


class DrugForgeBridgeTests(unittest.TestCase):
    def test_integrated_workspace_route_and_search_proxy(self):
        routes = {getattr(route, "path", "") for route in webapp.app.routes}
        self.assertIn("/drugforge", routes)
        self.assertIn("/api/drugforge/search", routes)
        self.assertIn("/api/drugforge/activities", routes)
        self.assertTrue(webapp.drugforge_workspace().path.endswith("drugforge.html"))

    @patch("biodetective.drugforge_api.urlopen")
    def test_search_posts_query_and_forwards_valid_visitor_ip(self, urlopen):
        expected = {"query": "aspirin", "pubchem": {"status": "found"}}
        urlopen.return_value = FakeResponse(json.dumps(expected).encode())

        result = search_compound(" aspirin ", "Name", "203.0.113.7")

        self.assertEqual(result, expected)
        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, "https://drugforge.onrender.com/api/search")
        self.assertEqual(request.get_header("Cf-connecting-ip"), "203.0.113.7")
        self.assertEqual(json.loads(request.data), {"query": "aspirin", "query_type": "Name"})
        self.assertEqual(urlopen.call_args.kwargs["timeout"], 75)

    @patch("biodetective.drugforge_api.urlopen")
    def test_invalid_queries_are_rejected_before_network_access(self, urlopen):
        for query, query_type, status in [
            ("", "Name", 400),
            ("x" * 1201, "Name", 413),
            ("aspirin", "URL", 400),
        ]:
            with self.subTest(query_type=query_type, status=status):
                with self.assertRaises(DrugForgeError) as raised:
                    search_compound(query, query_type)
                self.assertEqual(raised.exception.status_code, status)
        urlopen.assert_not_called()

    @patch("biodetective.drugforge_api.urlopen")
    def test_activity_lookup_validates_id_and_maps_upstream_rate_limit(self, urlopen):
        with self.assertRaises(DrugForgeError) as invalid:
            load_activities("not-an-id")
        self.assertEqual(invalid.exception.status_code, 400)
        urlopen.assert_not_called()

        urlopen.side_effect = HTTPError("https://drugforge.onrender.com/api/activities", 429, "rate limited", {}, io.BytesIO())
        with self.assertRaises(DrugForgeError) as limited:
            load_activities("CHEMBL25")
        self.assertEqual(limited.exception.status_code, 429)

    @patch("biodetective.drugforge_api.time.sleep")
    @patch("biodetective.drugforge_api.urlopen")
    def test_temporary_upstream_error_retries_once(self, urlopen, sleep):
        expected = {"query": "aspirin"}
        urlopen.side_effect = [
            HTTPError("https://drugforge.onrender.com/api/search", 503, "waking", {}, io.BytesIO()),
            FakeResponse(json.dumps(expected).encode()),
        ]

        result = search_compound("aspirin")

        self.assertEqual(result, expected)
        self.assertEqual(urlopen.call_count, 2)
        sleep.assert_called_once_with(5)

    @patch("biodetective.drugforge_api.urlopen")
    def test_network_failure_has_actionable_public_error(self, urlopen):
        urlopen.side_effect = URLError("offline")
        with self.assertRaises(DrugForgeError) as raised:
            search_compound("aspirin")
        self.assertEqual(raised.exception.status_code, 502)
        self.assertIn("could not reach DrugForge", raised.exception.detail)


if __name__ == "__main__":
    unittest.main()
