"use client";

import { ChatKit, useChatKit } from "@openai/chatkit-react";
import { FormEvent, useCallback, useEffect, useState } from "react";

const API_BASE = (process.env.NEXT_PUBLIC_API_BASE ?? "http://127.0.0.1:8000/v1").replace(/\/$/, "");
const SUGGESTED_PROMPTS = [
  "Analyse this stock using the data available to you.",
  "Find undervalued stocks and explain what data you would need.",
  "Run a DCF valuation. Ask me for any inputs that are missing.",
  "Compare this company with its competitors.",
  "Analyse the latest quarterly results and link your sources.",
  "Evaluate my portfolio. Ask me for holdings and position sizes first.",
  "What are the key risks and what evidence supports them?",
];

type SessionResponse = { status: "ready" | "needs_api_key"; model: string; identity: string };

export default function AIResearchClient({ initialSymbol }: { initialSymbol: string }) {
  const [symbolInput, setSymbolInput] = useState(initialSymbol.toUpperCase());
  const [stockSymbol, setStockSymbol] = useState(initialSymbol.toUpperCase());
  const [session, setSession] = useState<SessionResponse | null>(null);
  const [sessionError, setSessionError] = useState("");
  const [chatError, setChatError] = useState("");
  const [chatReady, setChatReady] = useState(false);

  useEffect(() => {
    let cancelled = false;
    fetch(`${API_BASE}/chatkit/session`, { credentials: "include", cache: "no-store" })
      .then(async (response) => {
        if (!response.ok) throw new Error(`Backend returned ${response.status}`);
        return (await response.json()) as SessionResponse;
      })
      .then((data) => { if (!cancelled) setSession(data); })
      .catch((error: unknown) => {
        if (!cancelled) setSessionError(`Could not start an assistant session: ${error instanceof Error ? error.message : "Unknown error"}`);
      });
    return () => { cancelled = true; };
  }, []);

  const chatFetch = useCallback<typeof fetch>((input, init) => {
    const headers = new Headers(init?.headers);
    if (stockSymbol) headers.set("X-Advaitra-Stock-Symbol", stockSymbol);
    else headers.delete("X-Advaitra-Stock-Symbol");
    return fetch(input, { ...init, headers, credentials: "include" });
  }, [stockSymbol]);

  const { control, sendUserMessage } = useChatKit({
    api: {
      url: `${API_BASE}/chatkit`,
      domainKey: process.env.NEXT_PUBLIC_CHATKIT_DOMAIN_KEY ?? "local-dev",
      fetch: chatFetch,
    },
    history: { enabled: true, showDelete: true, showRename: true },
    onReady: () => setChatReady(true),
    onError: ({ error }) => setChatError(error.message || "ChatKit encountered an error. Retry your message."),
    onResponseStart: () => setChatError(""),
  });

  const applySymbol = (event: FormEvent) => {
    event.preventDefault();
    const normalized = symbolInput.trim().toUpperCase().replace(/^(NSE|BSE):/, "");
    if (!/^[A-Z0-9][A-Z0-9.&_-]{0,19}$/.test(normalized)) {
      setChatError("Enter an exchange ticker such as TCS or RELIANCE.");
      return;
    }
    setStockSymbol(normalized);
    setSymbolInput(normalized);
    setChatError("");
  };

  const sendPrompt = async (text: string) => {
    try {
      setChatError("");
      await sendUserMessage({ text });
    } catch (error) {
      setChatError(error instanceof Error ? error.message : "Could not send the prompt. Please retry.");
    }
  };

  return (
    <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
      <header className="mb-5 rounded-2xl border border-gray-800 bg-card/70 p-5 sm:p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.2em] text-cyan-300">Advaitra Research</p>
            <h1 className="mt-2 text-2xl font-bold sm:text-3xl">AI Research Assistant</h1>
            <p className="mt-2 max-w-3xl text-sm text-gray-300">Ask company and market questions. The assistant labels missing data and links connected sources when available.</p>
          </div>
          <span className="rounded-full border border-cyan-900 bg-cyan-950/50 px-3 py-1.5 text-xs text-cyan-200">
            {session?.model ?? "Connecting to API"}
          </span>
        </div>

        <form className="mt-5 flex flex-col gap-2 sm:flex-row" onSubmit={applySymbol}>
          <label className="sr-only" htmlFor="research-symbol">Stock context</label>
          <input
            id="research-symbol"
            className="min-w-0 flex-1 rounded-lg border border-gray-700 bg-slate-950 px-4 py-3 outline-none focus:border-cyan-500"
            value={symbolInput}
            onChange={(event) => setSymbolInput(event.target.value)}
            placeholder="Optional stock context, e.g. TCS"
            maxLength={24}
          />
          <button className="rounded-lg border border-gray-700 px-4 py-3 text-sm font-semibold hover:bg-slate-800" type="submit">Use stock context</button>
          {stockSymbol && <button className="rounded-lg border border-gray-700 px-4 py-3 text-sm hover:bg-slate-800" type="button" onClick={() => { setStockSymbol(""); setSymbolInput(""); }}>Clear context</button>}
        </form>
        {stockSymbol && <p className="mt-2 text-xs text-cyan-200">Current context: NSE:{stockSymbol}. Change this at any time.</p>}
      </header>

      {sessionError && <div role="alert" className="mb-4 rounded-xl border border-red-900 bg-red-950/50 p-4 text-sm text-red-200">{sessionError}</div>}
      {session?.status === "needs_api_key" && <div role="status" className="mb-4 rounded-xl border border-amber-900 bg-amber-950/40 p-4 text-sm text-amber-100">Add <code>OPENAI_API_KEY</code> to the backend environment to enable responses. The API key stays on the server.</div>}
      {chatError && <div role="alert" className="mb-4 rounded-xl border border-red-900 bg-red-950/50 p-4 text-sm text-red-200">{chatError}</div>}

      {!sessionError && <section aria-label="Research conversation" className="overflow-hidden rounded-2xl border border-gray-800 bg-slate-950/60">
        {!session && <div className="p-8 text-center text-sm text-gray-400">Starting a private browser session…</div>}
        {session && <ChatKit control={control} className="block h-[min(72vh,820px)] min-h-[520px] w-full" />}
        {session && !chatReady && <p className="px-4 pb-3 text-center text-xs text-gray-500">Loading ChatKit…</p>}
      </section>}

      <section className="mt-5">
        <h2 className="mb-3 text-sm font-semibold text-gray-300">Suggested research questions</h2>
        <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
          {SUGGESTED_PROMPTS.map((prompt) => (
            <button key={prompt} type="button" disabled={!session || session.status !== "ready"} onClick={() => void sendPrompt(prompt)} className="rounded-xl border border-gray-800 bg-card p-3 text-left text-sm text-gray-200 hover:border-cyan-800 hover:bg-slate-900 disabled:cursor-not-allowed disabled:opacity-50">{prompt}</button>
          ))}
        </div>
      </section>
      <p className="mt-5 text-xs text-gray-500">Research is informational. Financial statements and analyst estimates are not available from the current connected providers unless specifically cited in an answer.</p>
    </main>
  );
}
