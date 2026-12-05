import os
from unittest.mock import Mock, patch

from django.test import SimpleTestCase

from apps.assistant.services import (
    MAX_MODEL_REQUESTS_PER_DAY,
    MAX_MODEL_OUTPUT_TOKENS,
    MAX_HISTORY_CHARS,
    _model_config,
    _response_text,
    faq_answer,
    model_answer,
    navigation_answer,
    respond,
)


class AssistantRoutingTests(SimpleTestCase):
    def test_bia_navigation_uses_zero_model_route(self):
        result = navigation_answer("BIA bo‘limi qayerda?")
        self.assertEqual(result["route"], "navigation")
        self.assertEqual(result["source_links"][0]["href"], "/bia")

    def test_rto_faq_is_deterministic(self):
        result = faq_answer("RTO nima?")
        self.assertEqual(result["route"], "faq")
        self.assertIn("MTPD", result["answer"])

    def test_unmatched_faq_is_not_routed(self):
        self.assertIsNone(faq_answer("Tasodifiy savol"))

    def test_rto_explanation_precedes_navigation_without_model(self):
        request = Mock(user=Mock(organization_id=1))
        with patch('apps.assistant.services.enforce_minute_limit', return_value=None), patch('apps.assistant.services.model_answer') as model:
            result = respond(request, 'RTO nima?')
        self.assertEqual(result['route'], 'faq')
        model.assert_not_called()

    def test_free_model_daily_limit_matches_openrouter_allowance(self):
        self.assertEqual(MAX_MODEL_REQUESTS_PER_DAY, 50)

    def test_model_output_budget_stays_compact(self):
        self.assertEqual(MAX_MODEL_OUTPUT_TOKENS, 250)


class AssistantModelTests(SimpleTestCase):
    @patch.dict(
        os.environ,
        {
            "OPENROUTER_API_KEY": "test-openrouter-key",
            "UZHI_ASSISTANT_MODEL": "openrouter/free",
        },
        clear=True,
    )
    def test_openrouter_is_the_preferred_free_provider(self):
        key, endpoint, model, headers = _model_config()
        self.assertEqual(key, "test-openrouter-key")
        self.assertEqual(endpoint, "https://openrouter.ai/api/v1/chat/completions")
        self.assertEqual(model, "openrouter/free")
        self.assertEqual(headers["X-Title"], "UzHi Assistant")

    def test_openresponses_text_is_extracted_from_output_items(self):
        data = {
            "output": [
                {
                    "type": "message",
                    "content": [
                        {"type": "output_text", "text": "Tiklash rejasini sinovdan o‘tkazing."}
                    ],
                }
            ]
        }
        self.assertEqual(_response_text(data), "Tiklash rejasini sinovdan o‘tkazing.")

    def test_chat_completion_text_is_extracted_from_choices(self):
        data = {"choices": [{"message": {"content": "Mashq natijasini qayd eting."}}]}
        self.assertEqual(_response_text(data), "Mashq natijasini qayd eting.")

    def test_chat_completion_content_parts_are_combined(self):
        data = {
            "choices": [
                {"message": {"content": [{"type": "text", "text": "Birinchi qadam."}, {"type": "text", "text": "Ikkinchi qadam."}]}}
            ]
        }
        self.assertEqual(_response_text(data), "Birinchi qadam.\nIkkinchi qadam.")

    @patch.dict(
        os.environ,
        {
            "OPENROUTER_API_KEY": "test-openrouter-key",
            "UZHI_ASSISTANT_MODEL": "openrouter/free",
        },
        clear=True,
    )
    @patch("apps.assistant.services.requests.post")
    def test_model_answer_calls_openrouter_without_exposing_the_key(self, post):
        response = Mock()
        response.json.return_value = {"choices": [{"message": {"content": "Qisqa javob"}}]}
        post.return_value = response

        result = model_answer("Nima qilish kerak?", "dashboard")

        self.assertEqual(result["route"], "model")
        self.assertEqual(result["answer"], "Qisqa javob")
        call = post.call_args
        self.assertEqual(call.args[0], "https://openrouter.ai/api/v1/chat/completions")
        self.assertEqual(call.kwargs["json"]["model"], "openrouter/free")
        self.assertEqual(call.kwargs["json"]["messages"][0]["role"], "system")
        self.assertEqual(call.kwargs["json"]["max_tokens"], MAX_MODEL_OUTPUT_TOKENS)
        self.assertEqual(call.kwargs["json"]["reasoning_effort"], "none")
        self.assertNotIn("test-openrouter-key", str(call.kwargs["json"]))
        self.assertEqual(call.kwargs["timeout"], 15)

    @patch.dict(os.environ, {"OPENROUTER_API_KEY": "test-openrouter-key"}, clear=True)
    @patch("apps.assistant.services.requests.post")
    def test_history_context_has_a_fixed_small_budget(self, post):
        response = Mock()
        response.json.return_value = {"choices": [{"message": {"content": "Qisqa javob"}}]}
        post.return_value = response
        model_answer("Davom eting", "bia", [{"role": "user", "text": "x" * 800}] * 4)
        history = post.call_args.kwargs["json"]["messages"][1:-1]
        self.assertLessEqual(sum(len(item["content"]) for item in history), MAX_HISTORY_CHARS)
        self.assertLessEqual(len(history), 4)

    @patch.dict(os.environ, {}, clear=True)
    def test_model_is_disabled_without_a_server_side_key(self):
        self.assertIsNone(_model_config())
