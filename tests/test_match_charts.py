import unittest
from unittest.mock import patch

from match_charts import metrics, render
from pricing import DEFAULT_OPENAI_MODEL, openai_cost


class MatchChartTests(unittest.TestCase):
    def test_openai_price_accounts_for_cached_usage(self):
        usage = {
            "prompt_tokens": 1_000,
            "completion_tokens": 50,
            "prompt_tokens_details": {"cached_tokens": 600},
        }
        self.assertAlmostEqual(
            openai_cost(DEFAULT_OPENAI_MODEL, usage, "default"), 0.000300
        )
        self.assertIsNone(
            openai_cost(DEFAULT_OPENAI_MODEL, {"total_tokens": 1050}, None)
        )
        self.assertIsNone(openai_cost("unpriced-model", usage, "default"))
        self.assertIsNone(openai_cost(DEFAULT_OPENAI_MODEL, usage, "priority"))

    def test_chart_keeps_unknown_cost_separate_from_zero(self):
        history = [
            {
                "review": "verified",
                "answer": 2,
                "votes": {"JEV": 2, "OpenAI": 1},
                "analysis": {
                    "JEV": {"provider": "JEV", "ms": 320, "cost_usd": 0.000024},
                    "OpenAI": {"provider": "openai", "ms": 700, "cost_usd": None},
                },
            }
        ]
        votes, decisions = metrics(history)
        self.assertEqual(len(decisions), 2)
        self.assertEqual([vote["Svar"] for vote in votes], ["Rätt", "Fel"])
        self.assertEqual(
            [vote["Kostnadstyp"] for vote in votes], ["Rapporterad", "Okänd"]
        )
        self.assertIsNone(votes[1]["Kostnad"])
        with patch("match_charts.st") as streamlit:
            render(history)
            spec = streamlit.altair_chart.call_args.args[0].to_dict()
        self.assertEqual(
            [panel["title"] for panel in spec["vconcat"]],
            ["Rätt eller fel", "Svarstid", "Kostnad per gissning"],
        )
