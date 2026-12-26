const API_BASE = process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000/v1";

export type LiveSignal = {
  id: number;
  symbol: string;
  strategy: string;
  side: "BUY" | "SELL";
  confidence: number;
  reason: string;
  created_at: string;
};

export type StockScore = {
  id: number;
  symbol: string;
  horizon: "intraday" | "swing" | "longterm";
  score: number;
  sentiment: number;
  momentum: number;
  valuation: number;
  created_at: string;
};

export type BacktestRun = {
  id: number;
  strategy: string;
  symbol: string;
  timeframe: string;
  pnl: number;
  sharpe: number;
  max_drawdown: number;
  trades: number;
  created_at: string;
};

export type CandlePoint = {
  ts: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
};

export type IntelligenceSource = {
  title: string;
  url: string;
  source_name: string;
  snippet: string;
  published_at: string | null;
  retrieved_at: string;
  verification_status: string;
  quality: string;
  information_type: string;
  matched_queries: string[];
  extracted_content: string | null;
  news_signal?: "positive" | "negative" | "mixed" | "neutral";
  matched_terms?: string[];
};

export type StockResearch = {
  status: string;
  query: string;
  resolved_company: string | null;
  symbol: string | null;
  searched_at: string | null;
  provider: string;
  queries_executed?: string[];
  successful_query_count?: number;
  query_errors?: string[];
  sources_checked?: { name: string; url: string; type: string }[];
  successful_feed_count?: number;
  feed_errors?: string[];
  coverage_note?: string;
  cache_hit?: boolean;
  error?: string;
  sources: IntelligenceSource[];
  news_sentiment?: { label: string; positive_terms: number; negative_terms: number; method: string };
  analyst_recommendations?: { status: string; items: unknown[]; note: string };
  market_data?: {
    status: string; note?: string; provider?: string; market_data_type?: string; retrieved_at?: string; as_of?: string; quote_url?: string; bse_quote_url?: string; company?: string; symbol?: string;
    price?: number; change?: number | null; change_percent?: number | null; volume?: number | null;
    year_high?: number | null; year_low?: number | null;
    candles?: { date: string; open: number; high: number; low: number; close: number; volume: number }[];
  };
  technical_analysis?: { status: string; [key: string]: unknown };
  fundamentals?: { status: string; note: string };
  recommendation?: { view: string; score: number | null; confidence: string; weights?: Record<string, number>; note: string; method?: string };
  valuation?: { status: string; fair_value: number | null; bear_case: number | null; base_case: number | null; bull_case: number | null };
};

async function parseJson(res: Response) {
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || "Request failed");
  }
  return res.json();
}

export async function fetchLiveSignals(): Promise<LiveSignal[]> {
  const res = await fetch(`${API_BASE}/signals/intraday/live`, { cache: "no-store" });
  return parseJson(res);
}

export async function generateSignal(symbol: string, strategy: string) {
  const res = await fetch(`${API_BASE}/signals/intraday/generate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ symbol, strategy }),
  });
  return parseJson(res);
}

export async function toggleAutoTrading(input: {
  user_id: string;
  enabled: boolean;
  max_daily_loss: number;
  max_position_size: number;
}) {
  const res = await fetch(`${API_BASE}/trading/auto/enable`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
  return parseJson(res);
}

export async function placeOrder(input: { user_id: string; symbol: string; side: "BUY" | "SELL"; qty: number }) {
  const res = await fetch(`${API_BASE}/orders/place`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
  return parseJson(res);
}

export async function fetchPortfolio(userId: string) {
  const res = await fetch(`${API_BASE}/portfolio/analytics?user_id=${encodeURIComponent(userId)}`, { cache: "no-store" });
  return parseJson(res);
}

export async function fetchLongtermRecommendations(symbolsCsv: string) {
  const res = await fetch(`${API_BASE}/recommendations/longterm?symbols=${encodeURIComponent(symbolsCsv)}`, { cache: "no-store" });
  return parseJson(res);
}

export async function scoreStock(input: { symbol: string; horizon: "intraday" | "swing" | "longterm"; sentiment_text: string }) {
  const res = await fetch(`${API_BASE}/ai/score`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
  return parseJson(res);
}

export async function fetchLatestScores(symbol?: string): Promise<StockScore[]> {
  const suffix = symbol ? `?symbol=${encodeURIComponent(symbol)}` : "";
  const res = await fetch(`${API_BASE}/ai/score/latest${suffix}`, { cache: "no-store" });
  return parseJson(res);
}

export async function runBacktest(input: {
  strategy: string;
  symbol: string;
  timeframe: string;
  start_date: string;
  end_date: string;
}) {
  const res = await fetch(`${API_BASE}/backtest/run`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
  return parseJson(res);
}

export async function fetchBacktestRuns(strategy?: string): Promise<BacktestRun[]> {
  const suffix = strategy ? `?strategy=${encodeURIComponent(strategy)}` : "";
  const res = await fetch(`${API_BASE}/backtest/runs${suffix}`, { cache: "no-store" });
  return parseJson(res);
}

export async function fetchMarketCandles(symbol: string, days = 90): Promise<{ symbol: string; points: CandlePoint[] }> {
  const res = await fetch(`${API_BASE}/market/candles?symbol=${encodeURIComponent(symbol)}&days=${days}`, { cache: "no-store" });
  return parseJson(res);
}

export async function fetchMarketQuote(symbol: string): Promise<{ symbol: string; ltp: number }> {
  const res = await fetch(`${API_BASE}/market/quote?symbol=${encodeURIComponent(symbol)}`, { cache: "no-store" });
  return parseJson(res);
}

export async function researchStock(query: string, refresh = false): Promise<StockResearch> {
  const res = await fetch(`${API_BASE}/intelligence/research`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    cache: "no-store",
    body: JSON.stringify({ query, refresh }),
  });
  return parseJson(res);
}
