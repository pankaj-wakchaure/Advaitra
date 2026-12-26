from __future__ import annotations

import math
import re
from dataclasses import dataclass

import numpy as np


POSITIVE_WORDS = {"growth", "beat", "profit", "upgrade", "bullish", "strong", "expansion"}
NEGATIVE_WORDS = {"downgrade", "loss", "weak", "fraud", "war", "sanction", "bearish", "decline"}


@dataclass
class ScoreBreakdown:
    symbol: str
    horizon: str
    score: float
    sentiment: float
    momentum: float
    valuation: float


def _simple_sentiment(text: str) -> float:
    tokens = re.findall(r"[a-zA-Z]+", text.lower())
    if not tokens:
        return 0.0
    pos = sum(1 for t in tokens if t in POSITIVE_WORDS)
    neg = sum(1 for t in tokens if t in NEGATIVE_WORDS)
    return max(-1.0, min(1.0, (pos - neg) / max(1, len(tokens))))


def _synthetic_momentum(symbol: str) -> float:
    seed = sum(ord(c) for c in symbol.upper())
    val = math.sin(seed) * 0.5 + 0.5
    return float(max(0.0, min(1.0, val)))


def _synthetic_valuation(symbol: str) -> float:
    seed = sum(ord(c) * 3 for c in symbol.upper())
    val = math.cos(seed) * 0.5 + 0.5
    return float(max(0.0, min(1.0, val)))


def build_stock_score(symbol: str, horizon: str, sentiment_text: str) -> ScoreBreakdown:
    sentiment = (_simple_sentiment(sentiment_text) + 1.0) / 2.0
    momentum = _synthetic_momentum(symbol)
    valuation = _synthetic_valuation(symbol)

    features = np.array([sentiment, momentum, valuation], dtype=float)
    weights = np.array([0.35, 0.4, 0.25], dtype=float)

    if horizon == "intraday":
        weights = np.array([0.2, 0.65, 0.15], dtype=float)
    elif horizon == "swing":
        weights = np.array([0.3, 0.5, 0.2], dtype=float)

    score = float(np.dot(features, weights))
    return ScoreBreakdown(symbol=symbol.upper(), horizon=horizon, score=score, sentiment=sentiment, momentum=momentum, valuation=valuation)
