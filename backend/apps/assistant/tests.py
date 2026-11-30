from django.test import SimpleTestCase

from apps.assistant.services import faq_answer, navigation_answer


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
