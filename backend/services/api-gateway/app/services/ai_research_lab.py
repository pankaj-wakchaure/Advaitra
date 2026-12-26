from __future__ import annotations

import json
import re
import sqlite3
import uuid
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

DB_PATH = Path("backend/data/ai_research_lab.sqlite3")
WEIGHTS = {
    "fundamental": 20, "financial_health": 15, "growth": 15,
    "valuation": 15, "competitive": 10, "technical": 10,
    "management": 5, "risk": 10,
}
LABELS = {
    "fundamental": "Fundamental strength", "financial_health": "Financial health",
    "growth": "Growth potential", "valuation": "Valuation attractiveness",
    "competitive": "Competitive advantage", "technical": "Technical strength",
    "management": "Management quality", "risk": "Risk assessment",
}
ALIASES = {
    "company_name": ("company_name", "company", "company name"),
    "ticker": ("ticker", "symbol", "stock ticker"),
    "exchange": ("exchange",), "research_date": ("research_date", "research date", "date"),
    "market_price": ("market_price", "current market price", "market price", "current price"),
    "intrinsic_value": ("intrinsic_value", "intrinsic value", "fair value"),
    "chatgpt_verdict": ("chatgpt_verdict", "analyst verdict", "final investment verdict", "recommendation"),
    "revenue_growth": ("revenue_growth", "revenue growth"),
    "profitability": ("profitability", "profitability"),
    "risks": ("risks", "major risks", "risk analysis"),
    "positive_factors": ("positive_factors", "positive factors", "strengths"),
    "monitoring_points": ("monitoring_points", "monitoring points", "watch items"),
    "sources": ("sources", "source references", "references"),
    "upside_downside": ("upside_downside", "upside downside", "upside/downside", "upside"),
}


def _connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.executescript("""
    CREATE TABLE IF NOT EXISTS ai_research_reports (
      id TEXT PRIMARY KEY, company_name TEXT NOT NULL, ticker TEXT NOT NULL,
      exchange TEXT NOT NULL, research_date TEXT, original_text TEXT NOT NULL,
      parsed_json TEXT NOT NULL, result_json TEXT NOT NULL, created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS ai_research_metrics (
      report_id TEXT PRIMARY KEY REFERENCES ai_research_reports(id) ON DELETE CASCADE,
      metrics_json TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS ai_research_scores (
      report_id TEXT PRIMARY KEY REFERENCES ai_research_reports(id) ON DELETE CASCADE,
      scores_json TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS ai_research_flags (
      report_id TEXT PRIMARY KEY REFERENCES ai_research_reports(id) ON DELETE CASCADE,
      flags_json TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS ai_research_history (
      id TEXT PRIMARY KEY, report_id TEXT NOT NULL REFERENCES ai_research_reports(id) ON DELETE CASCADE,
      created_at TEXT NOT NULL, event TEXT NOT NULL
    );
    """)
    return connection


def _norm_key(key: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", key.casefold()).strip("_")


def _number(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    match = re.search(r"[-+]?(?:\d[\d,]*\.?\d*|\.\d+)", str(value).replace(",", ""))
    if not match:
        return None
    result = float(match.group(0))
    return result


def _walk(obj: Any) -> dict[str, Any]:
    found: dict[str, Any] = {}
    if isinstance(obj, dict):
        for key, value in obj.items():
            found[_norm_key(str(key))] = value
            if isinstance(value, dict):
                found.update(_walk(value))
    return found


def parse_research(text: str) -> dict[str, Any]:
    """Extract explicit, recognized fields from JSON or Markdown; never infer values."""
    source = text.strip()
    parsed: dict[str, Any] = {}
    if source.startswith("```"):
        source = re.sub(r"^```(?:json)?\s*|\s*```$", "", source, flags=re.I)
    try:
        raw = json.loads(source)
        if isinstance(raw, dict):
            parsed = _walk(raw)
    except (json.JSONDecodeError, TypeError):
        for line in text.splitlines():
            match = re.match(r"^\s{0,3}(?:#{1,6}\s*)?([^:|]+?)\s*:\s*(.+?)\s*$", line)
            if match:
                parsed[_norm_key(match.group(1))] = match.group(2).strip(" `|")
            else:
                cells = [cell.strip(" `") for cell in line.strip().strip("|").split("|")]
                if len(cells) == 2 and cells[0] and cells[1] and not set(cells[0]) <= set("-:"):
                    parsed[_norm_key(cells[0])] = cells[1]

    result: dict[str, Any] = {"scores": {}, "sections": {}, "raw_fields": parsed}
    for output, names in ALIASES.items():
        for name in names:
            key = _norm_key(name)
            if key in parsed:
                result[output] = parsed[key]
                break
    score_aliases = {
        "fundamental": ("fundamental", "fundamental_score", "fundamental_strength"),
        "financial_health": ("financial_health", "financial_health_score", "financial"),
        "growth": ("growth", "growth_score", "growth_potential"),
        "valuation": ("valuation", "valuation_score", "valuation_attractiveness"),
        "competitive": ("competitive", "competitive_score", "competitive_moat", "moat"),
        "technical": ("technical", "technical_score", "technical_strength"),
        "management": ("management", "management_score", "management_quality"),
        "risk": ("risk", "risk_score", "risk_assessment"),
    }
    for category, aliases in score_aliases.items():
        for alias in aliases:
            value = parsed.get(_norm_key(alias))
            if value is not None:
                result["scores"][category] = _number(value)
                break
    headings = {
        "executive_summary": ("executive summary", "summary"), "fundamental_analysis": ("fundamental analysis",),
        "financial_health": ("financial health", "financial analysis"), "growth_analysis": ("growth analysis",),
        "dcf_valuation": ("dcf valuation", "valuation analysis"), "earnings_analysis": ("earnings analysis",),
        "competitive_analysis": ("competitive analysis", "competitive advantage"), "management_quality": ("management quality",),
        "technical_analysis": ("technical analysis",), "quantitative_research": ("quantitative research",),
        "risk_analysis": ("risk analysis", "risks"), "final_verdict": ("final investment verdict", "final verdict"),
    }
    for section, aliases in headings.items():
        for heading in aliases:
            match = re.search(rf"(?ims)^\s*#{{1,6}}\s*(?:\d{{1,2}}[.)]\s*)?{re.escape(heading)}\s*\n(.*?)(?=^\s*#{{1,6}}\s|\Z)", text)
            if match:
                result["sections"][section] = match.group(1).strip()
                break
    return result


def validate_research(research: dict[str, Any]) -> dict[str, Any]:
    missing = [field for field in ("company_name", "ticker", "research_date") if not str(research.get(field, "")).strip()]
    missing_scores = [key for key in WEIGHTS if research.get("scores", {}).get(key) is None]
    issues: list[str] = []
    if missing:
        issues.append("Missing required fields: " + ", ".join(missing))
    if research.get("market_price") in (None, ""):
        issues.append("Current market price is missing; upside/downside cannot be calculated.")
    if missing_scores:
        issues.append("Scores unavailable for: " + ", ".join(LABELS[key] for key in missing_scores))
    for key, score in research.get("scores", {}).items():
        if score is not None and not 1 <= score <= 10:
            issues.append(f"{LABELS.get(key, key)} must be between 1 and 10.")
    price = _number(research.get("market_price"))
    fair = _number(research.get("intrinsic_value"))
    if research.get("market_price") not in (None, "") and (price is None or price <= 0):
        issues.append("Market price must be a positive number.")
    if research.get("intrinsic_value") not in (None, "") and (fair is None or fair <= 0):
        issues.append("Intrinsic value must be a positive number.")
    risks_text = str(research.get("risks", "")).casefold()
    verdict_text = str(research.get("chatgpt_verdict", "")).casefold()
    severe_terms = ("fraud", "insolvency", "financial distress", "going concern", "severe negative cash flow", "governance failure", "material deterioration")
    if verdict_text in {"buy", "strong buy", "accumulate"} and any(term in risks_text for term in severe_terms):
        issues.append("The analyst verdict is positive while the risk section contains severe-risk language; review for contradictions.")
    upside = round((fair - price) / price * 100, 2) if price and fair else None
    if research.get("upside_downside") is not None:
        supplied = _number(research["upside_downside"])
        if supplied is not None and upside is not None and abs(supplied - upside) > 2:
            issues.append("Reported upside/downside differs from the calculation using supplied price and intrinsic value.")
    if price and fair and research.get("margin_of_safety") is not None:
        margin = _number(research["margin_of_safety"])
        expected_margin = (fair - price) / fair * 100
        if margin is not None and abs(margin - expected_margin) > 2:
            issues.append("Reported margin of safety differs from the calculation using supplied price and intrinsic value.")
    research_day = None
    try:
        research_day = date.fromisoformat(str(research.get("research_date", ""))[:10])
    except ValueError:
        if research.get("research_date"):
            issues.append("Research date should use YYYY-MM-DD format.")
    if research_day and (date.today() - research_day).days > 90:
        issues.append("Research date is more than 90 days old; market information may be outdated.")
    if not research.get("sources"):
        issues.append("No source references were identified; references in the pasted report are not independently verified.")
    return {
        "valid": not missing and not any("must be between" in item or "must be a positive" in item for item in issues),
        "quality": "UNVERIFIED", "missing_fields": missing, "missing_scores": missing_scores,
        "warnings": issues, "calculated_upside_downside_percent": upside,
        "independent_source_check": False,
    }


def score_research(research: dict[str, Any], validation: dict[str, Any]) -> dict[str, Any]:
    supplied = research.get("scores", {})
    complete = all(isinstance(supplied.get(key), (int, float)) and 1 <= supplied[key] <= 10 for key in WEIGHTS)
    scores = {key: supplied.get(key) for key in WEIGHTS}
    if complete:
        risk_quality_score = 10 - scores["risk"]
        base = sum((risk_quality_score if key == "risk" else scores[key]) * weight for key, weight in WEIGHTS.items()) / 100
        score100 = round(base * 10, 1)
    else:
        score100 = None
    risks = research.get("risks", "")
    risk_text = str(risks).casefold()
    serious_terms = ("fraud", "insolvency", "financial distress", "going concern", "severe negative cash flow", "governance failure", "material deterioration")
    flags = [term for term in serious_terms if term in risk_text]
    price = _number(research.get("market_price"))
    fair = _number(research.get("intrinsic_value"))
    if price and fair and price >= fair * 1.5:
        flags.append("excessive valuation relative to imported intrinsic value")
    if "technical breakdown" in risk_text or "severe technical breakdown" in risk_text:
        flags.append("severe technical breakdown")
    if not validation["valid"] or not complete:
        flags.append("inadequate data quality")
    if complete:
        risk = scores["risk"]
        if risk is not None and risk >= 9:
            flags.append("severe risk score")
    decision = "AVOID" if any(flag != "inadequate data quality" for flag in flags) else "WAIT" if not complete else ("BUY" if score100 >= 80 else "ACCUMULATE" if score100 >= 70 else "HOLD" if score100 >= 55 else "WAIT" if score100 >= 40 else "AVOID")
    confidence = round(sum(isinstance(scores[key], (int, float)) for key in WEIGHTS) / len(WEIGHTS) * 100)
    verdict = str(research.get("chatgpt_verdict") or "Unavailable").upper()
    agreement = verdict == decision
    explanation = "All eight supplied scores were weighted using the published 20/15/15/15/10/10/5/10 formula." if complete else "The report does not provide all eight valid category scores. The score is withheld and the decision defaults to WAIT until missing values are confirmed."
    if flags:
        explanation += " Risk override: " + ", ".join(flags) + "."
    return {"scores": scores, "weights": WEIGHTS, "overall_score": score100, "confidence_percent": confidence,
            "algorithmic_verdict": decision, "chatgpt_verdict": verdict, "verdicts_agree": agreement,
            "risk_override_flags": flags, "explanation": explanation,
            "positive_factors": research.get("positive_factors", []), "negative_factors": risks or [],
            "monitoring_points": research.get("monitoring_points", []),
            "conditions_to_revisit": ["New financial statements", "Material price or valuation changes", "Resolution or escalation of flagged risks"]}


def process_research(research: dict[str, Any], original_text: str) -> dict[str, Any]:
    research = dict(research)
    validation = validate_research(research)
    return {"parsed": research, "validation": validation, "decision": score_research(research, validation),
            "original_text": original_text}


def save_report(research: dict[str, Any], original_text: str) -> dict[str, Any]:
    result = process_research(research, original_text)
    report_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    company = str(research.get("company_name") or "Unknown company").strip()
    ticker = str(research.get("ticker") or "UNKNOWN").strip().upper()
    exchange = str(research.get("exchange") or "Other").strip().upper()
    with _connect() as db:
        db.execute("INSERT INTO ai_research_reports VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                   (report_id, company, ticker, exchange, str(research.get("research_date") or ""), original_text,
                    json.dumps(research), json.dumps(result), now))
        db.execute("INSERT INTO ai_research_metrics VALUES (?, ?)", (report_id, json.dumps({k: research.get(k) for k in ("market_price", "intrinsic_value", "revenue_growth", "profitability")})))
        db.execute("INSERT INTO ai_research_scores VALUES (?, ?)", (report_id, json.dumps(result["decision"]["scores"])))
        db.execute("INSERT INTO ai_research_flags VALUES (?, ?)", (report_id, json.dumps(result["decision"]["risk_override_flags"])))
        db.execute("INSERT INTO ai_research_history VALUES (?, ?, ?, ?)", (str(uuid.uuid4()), report_id, now, "created"))
    return {"id": report_id, "created_at": now, **result}


def list_reports() -> list[dict[str, Any]]:
    with _connect() as db:
        rows = db.execute("SELECT id, company_name, ticker, exchange, research_date, result_json, created_at FROM ai_research_reports ORDER BY created_at DESC").fetchall()
    return [{"id": row["id"], "company_name": row["company_name"], "ticker": row["ticker"], "exchange": row["exchange"],
             "research_date": row["research_date"], "created_at": row["created_at"], "result": json.loads(row["result_json"])} for row in rows]


def get_report(report_id: str) -> dict[str, Any] | None:
    with _connect() as db:
        row = db.execute("SELECT * FROM ai_research_reports WHERE id = ?", (report_id,)).fetchone()
    if row is None:
        return None
    return {"id": row["id"], "company_name": row["company_name"], "ticker": row["ticker"], "exchange": row["exchange"],
            "research_date": row["research_date"], "created_at": row["created_at"], "original_text": row["original_text"],
            **json.loads(row["result_json"])}


def delete_report(report_id: str) -> bool:
    with _connect() as db:
        cursor = db.execute("DELETE FROM ai_research_reports WHERE id = ?", (report_id,))
    return cursor.rowcount > 0
