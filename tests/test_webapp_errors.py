from __future__ import annotations

import unittest

import httpx
from google.genai.errors import APIError

from biodetective.webapp import _api_error


class WebAppErrorMessageTests(unittest.TestCase):
    def test_quota_message_is_distinct_and_actionable(self) -> None:
        failure = _api_error(APIError(429, {"error": {"message": "quota exceeded"}}))

        self.assertEqual(failure.status_code, 429)
        self.assertIn("quota", failure.detail.lower())
        self.assertIn("not a connection failure", failure.detail.lower())
        self.assertIn("wait", failure.detail.lower())

    def test_connection_failure_has_separate_guidance(self) -> None:
        failure = _api_error(httpx.ConnectError("server is unreachable"))

        self.assertEqual(failure.status_code, 503)
        self.assertIn("could not get a response", failure.detail.lower())
        self.assertIn("server connection", failure.detail.lower())

    def test_temporary_overload_message_suggests_waiting(self) -> None:
        failure = _api_error(APIError(503, {"error": {"message": "high demand"}}))

        self.assertEqual(failure.status_code, 503)
        self.assertIn("temporarily overloaded", failure.detail.lower())
        self.assertIn("wait briefly", failure.detail.lower())


if __name__ == "__main__":
    unittest.main()
