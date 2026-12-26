import unittest
from datetime import date

from app.services.ai_research_lab import parse_research, process_research, score_research, validate_research


class ParserTests(unittest.TestCase):
    def test_parses_json_scores_and_metadata(self):
        parsed = parse_research('{"company_name":"Example Ltd","ticker":"EXM","scores":{"fundamental":8,"risk":3}}')
        self.assertEqual(parsed["company_name"], "Example Ltd")
        self.assertEqual(parsed["ticker"], "EXM")
        self.assertEqual(parsed["scores"]["fundamental"], 8)
        self.assertEqual(parsed["scores"]["risk"], 3)

    def test_parses_markdown_headings_and_fields(self):
        parsed = parse_research("## Executive Summary\nA sample.\n\n## Fundamental Analysis\nStrong.\n\nTicker: EXM\nMarket Price: 100")
        self.assertEqual(parsed["ticker"], "EXM")
        self.assertEqual(parsed["market_price"], "100")
        self.assertEqual(parsed["sections"]["executive_summary"], "A sample.")

    def test_missing_data_is_reported_and_unverified(self):
        report = validate_research({"scores": {}})
        self.assertEqual(report["quality"], "UNVERIFIED")
        self.assertIn("ticker", report["missing_fields"])
        self.assertEqual(len(report["missing_scores"]), 8)

    def test_invalid_score_range_is_reported(self):
        report = validate_research({"company_name": "A", "ticker": "A", "research_date": date.today().isoformat(), "scores": {"fundamental": 11}})
        self.assertTrue(any("between 1 and 10" in item for item in report["warnings"]))

    def test_percentage_numeric_extraction_preserves_percentage(self):
        parsed = parse_research('{"company_name":"A","upside_downside":"20%"}')
        report = validate_research(parsed)
        self.assertEqual(parsed["upside_downside"], "20%")
        self.assertEqual(report["calculated_upside_downside_percent"], None)


class DecisionTests(unittest.TestCase):
    def _research(self, **changes):
        research = {"company_name": "Example", "ticker": "EXM", "research_date": date.today().isoformat(),
                    "market_price": 100, "intrinsic_value": 130,
                    "scores": {"fundamental": 8, "financial_health": 8, "growth": 8, "valuation": 8,
                               "competitive": 8, "technical": 8, "management": 8, "risk": 2}}
        research.update(changes)
        return research

    def test_risk_normalisation_and_weighted_score(self):
        report = self._research()
        result = score_research(report, validate_research(report))
        self.assertEqual(result["overall_score"], 80)
        self.assertEqual(result["algorithmic_verdict"], "BUY")

    def test_missing_score_reduces_confidence_and_defaults_wait(self):
        report = self._research()
        report["scores"].pop("growth")
        result = score_research(report, validate_research(report))
        self.assertEqual(result["confidence_percent"], 88)
        self.assertIsNone(result["overall_score"])
        self.assertEqual(result["algorithmic_verdict"], "WAIT")

    def test_serious_risk_overrides_score(self):
        report = self._research(risks="Potential insolvency and financial distress")
        result = score_research(report, validate_research(report))
        self.assertEqual(result["algorithmic_verdict"], "AVOID")
        self.assertIn("insolvency", result["risk_override_flags"])

    def test_decision_thresholds(self):
        for value, expected in ((8, "BUY"), (7, "ACCUMULATE"), (5.5, "HOLD"), (4, "WAIT"), (3, "AVOID")):
            report = self._research(scores={**{key: value for key in ("fundamental", "financial_health", "growth", "valuation", "competitive", "technical", "management")}, "risk": 2})
            result = score_research(report, validate_research(report))
            self.assertEqual(result["algorithmic_verdict"], expected)

    def test_processing_preserves_original(self):
        output = process_research(self._research(), "original report")
        self.assertEqual(output["original_text"], "original report")


if __name__ == "__main__":
    unittest.main()
