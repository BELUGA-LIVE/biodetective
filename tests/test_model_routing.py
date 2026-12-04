from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from google.genai.errors import APIError

from biodetective import cloud_ai


class ModelRoutingTests(unittest.TestCase):
    def test_gemini_fallback_models_precede_groq(self) -> None:
        generation = Mock(
            side_effect=[APIError(503, {"error": {"message": "high demand"}}) for _ in range(4)]
        )
        fake_client = SimpleNamespace(models=SimpleNamespace(generate_content=generation))
        groq_result = (SimpleNamespace(text="answer"), "groq:openai/gpt-oss-120b")
        with (
            patch.object(cloud_ai, "client", return_value=fake_client),
            patch.object(cloud_ai, "GROQ_API_KEY", "configured"),
            patch.object(cloud_ai, "groq_generate_content", return_value=groq_result) as groq,
        ):
            response, used_model = cloud_ai._generate_content("gemini-3.8-flash", "prompt")

        self.assertIs(response, groq_result[0])
        self.assertEqual(used_model, "groq:openai/gpt-oss-120b")
        self.assertEqual(
            [call.kwargs["model"] for call in generation.call_args_list],
            ["gemini-3.8-flash", "gemini-3.5-flash", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"],
        )
        groq.assert_called_once()

    def test_safety_refusal_does_not_switch_provider(self) -> None:
        generation = Mock(side_effect=APIError(400, {"error": {"message": "safety policy blocked"}}))
        fake_client = SimpleNamespace(models=SimpleNamespace(generate_content=generation))
        with (
            patch.object(cloud_ai, "client", return_value=fake_client),
            patch.object(cloud_ai, "GROQ_API_KEY", "configured"),
            patch.object(cloud_ai, "groq_generate_content") as groq,
        ):
            with self.assertRaises(APIError):
                cloud_ai._generate_content("gemini-3.8-flash", "prompt")

        groq.assert_not_called()
        generation.assert_called_once()

    def test_groq_fallback_is_named_clearly(self) -> None:
        notice = cloud_ai._fallback_notice("gemini-3.8-flash", "groq:openai/gpt-oss-120b")
        self.assertEqual(
            notice,
            "Gemini 3.8 Flash was unavailable, so this response used Groq · openai/gpt-oss-120b.",
        )


if __name__ == "__main__":
    unittest.main()

