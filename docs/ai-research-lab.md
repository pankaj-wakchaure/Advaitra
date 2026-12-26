# AI Research Lab

AI Research Lab is a separate page at `/ai-research-lab`. It accepts pasted plain text, Markdown, and JSON research. JSON files can be imported directly. The parser extracts only recognized values; edit the input fields and category scores to confirm or manually map values the parser did not identify.

## Import a report

1. Open AI Research Lab in the top navigation.
2. Enter or review the company, ticker, exchange, research date, and optional price, valuation, and holding details.
3. Paste the whole research report or choose **Import JSON**.
4. Review extracted score fields. Enter missing scores on the 1–10 scale only when the report provides evidence for them.
5. Select **Validate Research**, review missing fields and warnings, then select **Process Research** to save a new version.
6. Open saved versions from Research History. Select two or more reports there to compare them; the table calls out different reporting dates.

Each processed version stores the original text and parsed fields in its own SQLite file at `backend/data/ai_research_lab.sqlite3`. Separate tables hold reports, metrics, scores, flags, and history events. Deleting a report requires confirmation.

## Deterministic methodology

Scores are 1–10. Fundamental strength 20%, financial health 15%, growth 15%, valuation attractiveness 15%, competitive advantage 10%, technical strength 10%, management quality 5%, and risk assessment 10%. Risk is inverted for scoring: `risk_quality_score = 10 - risk_score`. The weighted average is converted to 100 points.

- 80–100: BUY
- 70–79: ACCUMULATE
- 55–69: HOLD
- 40–54: WAIT
- Below 40: AVOID

Missing or invalid category scores withhold the total score and force WAIT. Recognized severe risks (fraud, insolvency, financial distress, going concern, severe negative cash flow, governance failure, material deterioration, or severe technical breakdown), a risk score of 9+, and a market price at least 50% above the imported intrinsic value trigger AVOID. These phrase and numeric rules are deterministic screening flags, not an independent assessment of the underlying company.

All imported reports are UNVERIFIED. This module does not check cited links against independent sources or fetch current market data. It flags missing fields, malformed values, stale research dates, and calculable upside/margin differences. Parser limitations, manually mapped scores, and absent data should be reviewed against the preserved source text. This is an informational decision aid and not financial advice.
