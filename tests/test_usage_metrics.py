from __future__ import annotations

import unittest
from types import SimpleNamespace

from biodetective.usage_metrics import record_success, usage_metrics_snapshot


class UsageMetricsTests(unittest.TestCase):
    def test_records_provider_latency_and_provider_reported_tokens(self) -> None:
        before = usage_metrics_snapshot()
        record_success(
            "groq:openai/gpt-oss-120b",
            125.0,
            SimpleNamespace(prompt_token_count=12, candidates_token_count=34),
        )
        after = usage_metrics_snapshot()

        self.assertEqual(after["successful_requests"], before["successful_requests"] + 1)
        self.assertEqual(after["provider_requests"]["groq"], before["provider_requests"]["groq"] + 1)
        self.assertEqual(after["provider_reported_prompt_tokens"], before["provider_reported_prompt_tokens"] + 12)
        self.assertEqual(after["provider_reported_response_tokens"], before["provider_reported_response_tokens"] + 34)
        self.assertIsInstance(after["average_response_ms"], int)
        self.assertIsNone(after["infrastructure_energy_or_water_estimate"])

    def test_missing_provider_usage_is_not_invented(self) -> None:
        before = usage_metrics_snapshot()
        record_success("gemini-3.5-flash", 40.0)
        after = usage_metrics_snapshot()

        self.assertEqual(after["successful_requests"], before["successful_requests"] + 1)
        self.assertEqual(after["requests_with_token_usage"], before["requests_with_token_usage"])
        self.assertEqual(after["provider_reported_prompt_tokens"], before["provider_reported_prompt_tokens"])
        self.assertEqual(after["provider_reported_response_tokens"], before["provider_reported_response_tokens"])


if __name__ == "__main__":
    unittest.main()

