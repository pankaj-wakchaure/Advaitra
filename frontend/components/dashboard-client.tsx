"use client";

import { useEffect, useMemo, useState, type ReactNode } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";

import { MarketLineChart } from "@/components/market-line-chart";
import {
  fetchBacktestRuns,
  fetchLatestScores,
  fetchLiveSignals,
  fetchLongtermRecommendations,
  fetchMarketCandles,
  fetchMarketQuote,
  fetchPortfolio,
  generateSignal,
  placeOrder,
  runBacktest,
  scoreStock,
  toggleAutoTrading,
} from "@/lib/api/client";
import { useSignalSocket } from "@/lib/ws/use-signal-socket";
import { useOrderStore } from "@/store/order-store";
import { useSignalStore } from "@/store/signal-store";

type Horizon = "intraday" | "swing" | "longterm";
type AdvisoryItem = { symbol: string; score: number; view: string };

export default function DashboardClient() {
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
  }, []);

  if (!mounted) {
    return (
      <main className="mx-auto max-w-7xl p-6">
        <div className="rounded-2xl border border-gray-800 bg-card/70 p-6">
          <h1 className="text-3xl font-bold">Advaitra AI Market Command Center</h1>
          <p className="mt-2 text-sm text-gray-300">Loading dashboard...</p>
        </div>
      </main>
    );
  }

  return <DashboardInner />;
}

function DashboardInner() {
  useSignalSocket();
  const liveSocketSignals = useSignalStore((s) => s.live);
  const orderEvents = useOrderStore((s) => s.events);

  const [selectedSymbol, setSelectedSymbol] = useState("");
  const [chartSearch, setChartSearch] = useState("");
  const [strategy, setStrategy] = useState("momentum_v1");
  const [userId, setUserId] = useState("u1");
  const [sentimentText, setSentimentText] = useState("Strong earnings growth and robust order pipeline");
  const [horizon, setHorizon] = useState<Horizon>("longterm");
  const [statusMsg, setStatusMsg] = useState("Enter an NSE symbol to begin.");

  const [backtest, setBacktest] = useState({ strategy: "ema_breakout_v1", symbol: "", timeframe: "1d", start_date: "2025-01-01", end_date: "2026-01-01" });
  const [risk, setRisk] = useState({ enabled: true, max_daily_loss: 5000, max_position_size: 100000 });
  const [order, setOrder] = useState({ symbol: "", side: "BUY" as "BUY" | "SELL", qty: 1 });

  const normalizedSelectedSymbol = selectedSymbol.trim().toUpperCase().replace("NSE:", "").replace("BSE:", "");
  const hasSymbol = normalizedSelectedSymbol.length > 0;

  const signalsQ = useQuery({ queryKey: ["signals"], queryFn: fetchLiveSignals, refetchInterval: 5000 });
  const scoreQ = useQuery({ queryKey: ["scores", normalizedSelectedSymbol], queryFn: () => fetchLatestScores(normalizedSelectedSymbol), enabled: hasSymbol });
  const backtestsQ = useQuery({ queryKey: ["backtests"], queryFn: () => fetchBacktestRuns() });
  const portfolioQ = useQuery({ queryKey: ["portfolio", userId], queryFn: () => fetchPortfolio(userId) });
  const longtermQ = useQuery({ queryKey: ["longterm", normalizedSelectedSymbol], queryFn: () => fetchLongtermRecommendations(normalizedSelectedSymbol), enabled: hasSymbol });
  const candlesQ = useQuery({ queryKey: ["candles", normalizedSelectedSymbol], queryFn: () => fetchMarketCandles(normalizedSelectedSymbol, 120), enabled: hasSymbol });
  const quoteQ = useQuery({ queryKey: ["quote", normalizedSelectedSymbol], queryFn: () => fetchMarketQuote(normalizedSelectedSymbol), enabled: hasSymbol, refetchInterval: 10000 });

  const applyChartSymbol = () => {
    const s = chartSearch.trim().toUpperCase().replace("NSE:", "").replace("BSE:", "");
    if (!s) {
      setStatusMsg("Enter a valid NSE symbol like RELIANCE or TCS.");
      return;
    }
    setSelectedSymbol(s);
    setOrder((prev) => ({ ...prev, symbol: s }));
    setBacktest((prev) => ({ ...prev, symbol: s }));
    setStatusMsg(`Loaded symbol ${s} from Groww market data.`);
  };

  const generateSignalM = useMutation({ mutationFn: () => generateSignal(normalizedSelectedSymbol, strategy), onSuccess: () => { setStatusMsg("Signal generated successfully."); signalsQ.refetch(); }, onError: (err) => setStatusMsg(`Signal generation failed: ${(err as Error).message}`) });
  const scoreM = useMutation({ mutationFn: () => scoreStock({ symbol: normalizedSelectedSymbol, horizon, sentiment_text: sentimentText }), onSuccess: () => { setStatusMsg("AI score created."); scoreQ.refetch(); }, onError: (err) => setStatusMsg(`AI score failed: ${(err as Error).message}`) });
  const backtestM = useMutation({ mutationFn: () => runBacktest(backtest), onSuccess: () => { setStatusMsg("Backtest completed."); backtestsQ.refetch(); }, onError: (err) => setStatusMsg(`Backtest failed: ${(err as Error).message}`) });
  const riskM = useMutation({ mutationFn: () => toggleAutoTrading({ user_id: userId, enabled: risk.enabled, max_daily_loss: risk.max_daily_loss, max_position_size: risk.max_position_size }), onSuccess: () => setStatusMsg("Risk policy saved."), onError: (err) => setStatusMsg(`Risk policy update failed: ${(err as Error).message}`) });
  const orderM = useMutation({ mutationFn: () => placeOrder({ user_id: userId, symbol: order.symbol, side: order.side, qty: order.qty }), onSuccess: (data) => setStatusMsg(`Order queued successfully (#${data.order_id}).`), onError: (err) => setStatusMsg(`Order placement failed: ${(err as Error).message}`) });

  const mergedSignals = useMemo(() => [...liveSocketSignals, ...(signalsQ.data ?? [])].slice(0, 30), [liveSocketSignals, signalsQ.data]);

  return (
    <main className="mx-auto max-w-7xl p-6">
      <div className="rounded-2xl border border-gray-800 bg-card/70 p-6">
        <h1 className="text-3xl font-bold">Advaitra AI Market Command Center</h1>
        <p className="mt-2 text-sm text-gray-300">Fully dynamic India market mode. Chart, quote and recommendations are backend-driven.</p>
        <div className="mt-4 flex flex-wrap gap-2">
          <a className="inline-flex rounded bg-cyan-900 px-3 py-2 text-sm font-semibold text-cyan-100 hover:bg-cyan-800" href="/stock-intelligence">Open Stock Intelligence →</a>
          <a className="inline-flex rounded border border-cyan-800 px-3 py-2 text-sm font-semibold text-cyan-200 hover:bg-cyan-950" href={hasSymbol ? `/ai-research?symbol=${encodeURIComponent(normalizedSelectedSymbol)}` : "/ai-research"}>Ask AI Research Assistant →</a>
        </div>
        <p className="mt-3 rounded bg-slate-900 px-3 py-2 text-xs text-cyan-300">Status: {statusMsg}</p>
      </div>

      <section className="mt-6">
        <Card title={`Live Market Chart${hasSymbol ? ` - NSE:${normalizedSelectedSymbol}` : ""}`}>
          <div className="mb-3 flex flex-wrap gap-2">
            <input className="min-w-[220px] rounded bg-slate-900 px-3 py-2" placeholder="Enter NSE symbol (example: RELIANCE)" value={chartSearch} onChange={(e) => setChartSearch(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter") applyChartSymbol(); }} />
            <button className="rounded bg-accent px-3 py-2 font-semibold text-black" onClick={applyChartSymbol}>Load Symbol</button>
            <div className="rounded border border-gray-800 px-3 py-2 text-xs text-gray-300">LTP: {quoteQ.data ? `INR ${quoteQ.data.ltp.toFixed(2)}` : "NA"}</div>
          </div>
          <QueryErrorText text={candlesQ.error ? (candlesQ.error as Error).message : ""} />
          <MarketLineChart symbol={hasSymbol ? `NSE:${normalizedSelectedSymbol}` : "NSE:--"} points={candlesQ.data?.points ?? []} />
        </Card>
      </section>

      <section className="mt-6 grid gap-4 md:grid-cols-4">
        <Kpi title="Live Signals" value={String(mergedSignals.length)} />
        <Kpi title="Latest AI Score" value={scoreQ.data?.[0] ? `${(scoreQ.data[0].score * 100).toFixed(1)}%` : "NA"} />
        <Kpi title="Backtests" value={String(backtestsQ.data?.length ?? 0)} />
        <Kpi title="Day PnL" value={portfolioQ.data ? `INR ${portfolioQ.data.day_pnl.toLocaleString()}` : "NA"} />
      </section>

      <section className="mt-6 grid gap-6 lg:grid-cols-2">
        <Card title="Intraday Signals">
          <div className="mb-3 flex gap-2">
            <input className="rounded bg-slate-900 px-3 py-2" value={normalizedSelectedSymbol} readOnly placeholder="Load symbol first" />
            <input className="rounded bg-slate-900 px-3 py-2" value={strategy} onChange={(e) => setStrategy(e.target.value)} />
            <button className="rounded bg-accent px-3 py-2 font-semibold text-black disabled:opacity-60" onClick={() => generateSignalM.mutate()} disabled={generateSignalM.isPending || !hasSymbol}>{generateSignalM.isPending ? "Generating..." : "Generate"}</button>
          </div>
          <QueryErrorText text={signalsQ.error ? (signalsQ.error as Error).message : ""} />
          <div className="space-y-2">{mergedSignals.slice(0, 8).map((s, i) => (<motion.div key={`${s.id}-${i}`} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} className="rounded bg-slate-900 p-3"><div className="flex justify-between"><span className="font-medium">{s.symbol}</span><span className={s.side === "BUY" ? "text-green-400" : "text-red-400"}>{s.side}</span></div><p className="text-xs text-gray-400">{s.strategy} | {(s.confidence * 100).toFixed(1)}%</p></motion.div>))}</div>
        </Card>

        <Card title="AI Stock Scoring">
          <div className="space-y-2">
            <select className="w-full rounded bg-slate-900 px-3 py-2" value={horizon} onChange={(e) => setHorizon(e.target.value as Horizon)}><option value="intraday">intraday</option><option value="swing">swing</option><option value="longterm">longterm</option></select>
            <textarea className="w-full rounded bg-slate-900 px-3 py-2" rows={3} value={sentimentText} onChange={(e) => setSentimentText(e.target.value)} />
            <button className="rounded bg-accent px-3 py-2 font-semibold text-black disabled:opacity-60" onClick={() => scoreM.mutate()} disabled={scoreM.isPending || !hasSymbol}>{scoreM.isPending ? "Scoring..." : "Run AI Score"}</button>
            <QueryErrorText text={scoreQ.error ? (scoreQ.error as Error).message : ""} />
            <div className="rounded bg-slate-900 p-3 text-sm">{(scoreQ.data ?? []).slice(0, 3).map((r) => (<p key={r.id}>{r.symbol} | {r.horizon} | Score {(r.score * 100).toFixed(1)}%</p>))}</div>
          </div>
        </Card>
      </section>

      <section className="mt-6 grid gap-6 lg:grid-cols-2">
        <Card title="Long-Term Advisory (Non-Auto)"><p className="mb-2 text-xs text-yellow-300">{longtermQ.data?.disclaimer ?? "Advisory output"}</p><QueryErrorText text={longtermQ.error ? (longtermQ.error as Error).message : ""} /><div className="space-y-2 text-sm">{((longtermQ.data?.items as AdvisoryItem[] | undefined) ?? []).map((x) => (<div key={x.symbol} className="rounded bg-slate-900 p-3">{x.symbol} | {(x.score * 100).toFixed(1)}% | {x.view}</div>))}</div></Card>
        <Card title="Live Order Status">{orderEvents.length === 0 ? <p className="text-sm text-gray-400">No order status events yet.</p> : (<div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead><tr className="text-gray-400"><th className="py-2">Order ID</th><th className="py-2">Status</th><th className="py-2">Timestamp</th></tr></thead><tbody>{orderEvents.slice(0, 12).map((evt) => (<tr key={`${evt.orderId}-${evt.at}`} className="border-t border-gray-800"><td className="py-2">{evt.orderId}</td><td className={evt.status === "EXECUTED" ? "py-2 text-green-400" : "py-2 text-red-400"}>{evt.status}</td><td className="py-2 text-gray-300">{new Date(evt.at).toLocaleString()}</td></tr>))}</tbody></table></div>)}</Card>
      </section>
    </main>
  );
}

function Kpi({ title, value }: { title: string; value: string }) {
  return <div className="rounded-xl border border-gray-800 bg-card p-4"><p className="text-xs uppercase tracking-wide text-gray-400">{title}</p><p className="mt-2 text-2xl font-semibold">{value}</p></div>;
}

function Card({ title, children }: { title: string; children: ReactNode }) {
  return <div className="relative z-10 overflow-hidden rounded-2xl border border-gray-800 bg-card p-4"><h2 className="mb-3 text-lg font-semibold">{title}</h2>{children}</div>;
}

function QueryErrorText({ text }: { text: string }) {
  if (!text) return null;
  return <p className="rounded bg-red-900/40 px-2 py-1 text-xs text-red-300">{text}</p>;
}
