"use client";

import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { researchStock, type IntelligenceSource } from "@/lib/api/client";

const examples = ["Reliance Industries", "TCS", "Infosys", "HDFC Bank", "Tata Motors"];

export default function StockIntelligenceClient() {
  const [query, setQuery] = useState("");
  const research = useMutation({ mutationFn: ({ value, refresh }: { value: string; refresh: boolean }) => researchStock(value, refresh) });
  const report = research.data;
  const start = (refresh = false, value = query) => {
    const cleaned = value.trim();
    if (cleaned) {
      setQuery(cleaned);
      research.mutate({ value: cleaned, refresh });
    }
  };

  return (
    <main className="mx-auto max-w-7xl p-6">
      <header className="mb-6 rounded-2xl border border-gray-800 bg-card/70 p-6">
        <a className="text-xs text-cyan-300 hover:underline" href="/">Back to Market Command Center</a>
        {report?.symbol && <a className="ml-4 text-xs text-cyan-300 hover:underline" href={`/ai-research?symbol=${encodeURIComponent(report.symbol)}`}>Continue in AI Research Assistant →</a>}
        <div className="mt-2 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-3xl font-bold">Stock Intelligence</h1>
            <p className="mt-2 max-w-3xl text-sm text-gray-300">Checks publicly available Indian business-news and exchange announcement feeds. It labels positive, negative, and mixed headlines with an explainable rule and links to the original source.</p>
          </div>
          <span className="rounded-full border border-cyan-900 bg-cyan-950/50 px-3 py-1 text-xs text-cyan-200">Direct public feeds - no API key</span>
        </div>
      </header>

      <section className="rounded-2xl border border-gray-800 bg-card p-5">
        <form className="flex flex-col gap-3 sm:flex-row" onSubmit={(event) => { event.preventDefault(); start(); }}>
          <input className="min-w-0 flex-1 rounded-lg border border-gray-700 bg-slate-950 px-4 py-3 outline-none focus:border-cyan-500" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Company name or NSE ticker, e.g. Reliance Industries" aria-label="Company name or stock ticker" maxLength={100} />
          <button className="rounded-lg bg-accent px-5 py-3 font-semibold text-black disabled:opacity-60" type="submit" disabled={research.isPending || !query.trim()}>{research.isPending ? "Checking public feeds..." : "Research stock"}</button>
          {report && <button className="rounded-lg border border-gray-700 px-4 py-3 text-sm hover:bg-slate-800 disabled:opacity-60" type="button" onClick={() => start(true)} disabled={research.isPending}>Refresh</button>}
        </form>
        <div className="mt-3 flex flex-wrap items-center gap-2 text-xs text-gray-400"><span>Try:</span>{examples.map((item) => <button key={item} className="rounded-full border border-gray-700 px-3 py-1 hover:border-cyan-700 hover:text-cyan-200" type="button" onClick={() => { setQuery(item); start(false, item); }}>{item}</button>)}</div>
      </section>

      {research.isError && <p className="mt-4 rounded-lg border border-red-900 bg-red-950/50 p-4 text-sm text-red-200">Research request failed: {(research.error as Error).message}</p>}
      {report && <>
        <section className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Metric title="News signal" value={report.recommendation?.view ?? "Insufficient news"} detail={report.recommendation?.note ?? "No evidence-based news call available."} />
          <Metric title="Current price" value={report.market_data?.status === "link_only" ? "Open exchange quote" : report.market_data?.price != null ? `INR ${report.market_data.price.toLocaleString("en-IN", { maximumFractionDigits: 2 })}` : "Unavailable"} detail={report.market_data?.status === "ok" ? `${report.market_data.company ?? report.resolved_company ?? report.query}${report.market_data.change_percent != null ? ` · ${report.market_data.change_percent > 0 ? "+" : ""}${report.market_data.change_percent}%` : ""} · ${report.market_data.as_of ?? "source time unavailable"}` : report.market_data?.note ?? "No public quote was available."} />
          <Metric title="Analyst ratings" value="Not confirmed" detail={report.analyst_recommendations?.note ?? "No structured rating found in feeds checked."} />
          <Metric title="News tone" value={report.news_sentiment?.label ?? "Unavailable"} detail="Keyword classification of publisher-feed headlines and summaries." />
        </section>

        <section className="mt-5 grid gap-5 lg:grid-cols-[minmax(0,1.6fr)_minmax(280px,0.8fr)]">
          <div className="rounded-2xl border border-gray-800 bg-card p-5">
            <div className="flex flex-wrap items-start justify-between gap-3"><div><h2 className="text-xl font-semibold">Public news and filings</h2><p className="mt-1 text-xs text-gray-400">{report.sources.length} unique headlines · {report.successful_feed_count ?? 0} feeds available of {report.sources_checked?.length ?? 0}</p></div><span className="text-right text-xs text-gray-400">{report.cache_hit ? "Cached result" : "Feeds checked now"}<br />{report.searched_at ? new Date(report.searched_at).toLocaleString() : ""}</span></div>
            {report.feed_errors?.length ? <Notice title="Some public sources could not be reached">{report.feed_errors.length} feed(s) failed. Results may be incomplete.</Notice> : null}
            <div className="mt-4 grid gap-3 sm:grid-cols-2">
              <HeadlineGroup title="Potential positive headlines" sources={report.sources.filter((source) => source.news_signal === "positive")} tone="green" />
              <HeadlineGroup title="Potential risk headlines" sources={report.sources.filter((source) => source.news_signal === "negative")} tone="red" />
            </div>
            {report.sources.length === 0 ? <p className="mt-4 rounded-lg bg-slate-950 p-4 text-sm text-gray-300">No matching headlines were found in the feeds checked. This does not mean the company has no news.</p> : <div className="mt-4 space-y-3">{report.sources.map((source) => <SourceCard key={source.url} source={source} />)}</div>}
          </div>

          <aside className="space-y-5">
            <div className="rounded-2xl border border-gray-800 bg-card p-5"><h2 className="text-lg font-semibold">News-only assessment</h2><p className="mt-3 rounded-lg border border-amber-900 bg-amber-950/40 p-3 text-sm font-semibold text-amber-200">{report.recommendation?.view ?? "INSUFFICIENT NEWS"}</p><p className="mt-3 text-sm text-gray-300">{report.recommendation?.note}</p><p className="mt-3 text-xs text-gray-500">This is a headline rule, not a full investment recommendation. It excludes price valuation, financial statements, and your risk tolerance.</p></div>
            <div className="rounded-2xl border border-gray-800 bg-card p-5">
              <h2 className="text-lg font-semibold">Data availability</h2>
              <Availability title="Current exchange quote" status={report.market_data?.status} note={report.market_data?.note} />
              <div className="mt-2 flex flex-wrap gap-4 text-sm">
                {report.market_data?.quote_url && <a className="text-cyan-300 hover:underline" href={report.market_data.quote_url} target="_blank" rel="noreferrer">Open NSE quote</a>}
                {report.market_data?.bse_quote_url && <a className="text-cyan-300 hover:underline" href={report.market_data.bse_quote_url} target="_blank" rel="noreferrer">Open BSE quote search</a>}
              </div>
              <Availability title="Financial statements" status={report.fundamentals?.status} note={report.fundamentals?.note} />
              <Availability title="Analyst targets" status={report.analyst_recommendations?.status} note={report.analyst_recommendations?.note} />
              <Availability title="Estimated valuation" status={report.valuation?.status} note="Not calculated from headline-only evidence." />
            </div>
            <HeadlineGroup title="Exchange announcements" sources={report.sources.filter((source) => source.information_type === "exchange announcements")} tone="blue" note="NSE public RSS entries. Open the exchange link for the complete filing." />
            <div className="rounded-2xl border border-gray-800 bg-card p-5"><h2 className="text-lg font-semibold">Sources checked</h2><ul className="mt-3 space-y-2 text-xs text-gray-300">{(report.sources_checked ?? []).map((source) => <li key={source.url} className="border-l border-cyan-700 pl-2"><a href={source.url} target="_blank" rel="noreferrer" className="hover:text-cyan-200 hover:underline">{source.name} · {source.type}</a></li>)}</ul><p className="mt-3 text-xs text-gray-500">Exchange filings and feed summaries are displayed with links to the original source.</p></div>
          </aside>
        </section>
        <p className="mt-4 text-xs text-gray-500">{report.coverage_note}</p>
      </>}
    </main>
  );
}

function Metric({ title, value, detail }: { title: string; value: string; detail: string }) {
  return <div className="rounded-xl border border-gray-800 bg-card p-4"><p className="text-xs uppercase tracking-wide text-gray-400">{title}</p><p className="mt-2 text-xl font-semibold">{value}</p><p className="mt-2 text-xs leading-relaxed text-gray-500">{detail}</p></div>;
}

function SourceCard({ source }: { source: IntelligenceSource }) {
  const color = source.news_signal === "positive" ? "text-emerald-300" : source.news_signal === "negative" ? "text-rose-300" : "text-gray-300";
  return <article className="rounded-xl border border-gray-800 bg-slate-950/70 p-4">
    <div className="flex flex-wrap items-center justify-between gap-2"><span className={`rounded-full bg-slate-800 px-2 py-1 text-[10px] uppercase tracking-wide ${color}`}>{source.news_signal ?? "neutral"} headline · public feed</span><span className="text-xs text-gray-500">{source.source_name}</span></div>
    <a className="mt-3 block font-medium text-cyan-200 hover:underline" href={source.url} target="_blank" rel="noreferrer">{source.title}</a>
    {source.snippet && <p className="mt-2 text-sm leading-relaxed text-gray-300">{source.snippet}</p>}
    <p className="mt-3 text-xs text-gray-500">Published: {source.published_at || "Not available"} · Retrieved: {new Date(source.retrieved_at).toLocaleString()}</p>
    {source.matched_terms?.length ? <p className="mt-1 text-[11px] text-gray-500">Matched wording: {source.matched_terms.join(", ")}. This is a headline heuristic.</p> : null}
  </article>;
}

function HeadlineGroup({ title, sources, tone, note }: { title: string; sources: IntelligenceSource[]; tone: "green" | "red" | "blue"; note?: string }) {
  const color = tone === "green" ? "text-emerald-300" : tone === "red" ? "text-rose-300" : "text-cyan-300";
  return <div className="rounded-xl border border-gray-800 bg-slate-950/70 p-4"><h3 className={`text-sm font-semibold ${color}`}>{title}</h3>{note && <p className="mt-2 text-xs text-gray-500">{note}</p>}{sources.length ? <ul className="mt-2 space-y-2">{sources.slice(0, 5).map((source) => <li key={source.url}><a className="text-xs text-gray-300 hover:text-cyan-200 hover:underline" href={source.url} target="_blank" rel="noreferrer">{source.title}</a></li>)}</ul> : <p className="mt-2 text-xs text-gray-500">No matching headlines.</p>}</div>;
}

function Availability({ title, status, note }: { title: string; status?: string; note?: string }) {
  return <div className="mt-3 border-t border-gray-800 pt-3"><div className="flex justify-between gap-2 text-sm"><span>{title}</span><span className="text-amber-300">{status ?? "unavailable"}</span></div><p className="mt-1 text-xs text-gray-500">{note}</p></div>;
}

function Notice({ title, children }: { title: string; children?: React.ReactNode }) {
  return <div className="mt-4 rounded-lg border border-amber-900 bg-amber-950/40 p-4"><p className="text-sm font-semibold text-amber-200">{title}</p><p className="mt-1 text-sm text-amber-100/80">{children}</p></div>;
}
