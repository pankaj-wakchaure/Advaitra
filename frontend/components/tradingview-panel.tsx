"use client";

import { useMemo } from "react";

type Props = {
  symbol: string;
};

export function TradingViewPanel({ symbol }: Props) {
  const tvSymbol = useMemo(() => {
    const safe = symbol.trim().toUpperCase().replace("NSE:", "").replace("BSE:", "");
    return `NSE:${safe}`;
  }, [symbol]);

  const src = useMemo(() => {
    const params = new URLSearchParams({
      symbol: tvSymbol,
      interval: "15",
      hidetoptoolbar: "0",
      symboledit: "1",
      saveimage: "1",
      toolbarbg: "#0f172a",
      studies: "RSI@tv-basicstudies,MACD@tv-basicstudies",
      theme: "dark",
      style: "1",
      timezone: "Asia/Kolkata",
      withdateranges: "1",
      hideideas: "1",
      studion: "1",
      widgetbar: "1",
      locale: "en",
      cache_bust_symbol: tvSymbol,
    });

    return `https://s.tradingview.com/widgetembed/?${params.toString()}`;
  }, [tvSymbol]);

  return (
    <div className="relative z-0 h-[540px] w-full overflow-hidden rounded-xl border border-gray-800 bg-slate-950">
      <div className="flex items-center justify-between border-b border-gray-800 px-3 py-2 text-xs text-gray-300">
        <span>Market: India (NSE)</span>
        <span>Chart Symbol: {tvSymbol}</span>
      </div>
      <iframe key={tvSymbol} title={`TradingView ${tvSymbol}`} src={src} className="h-[500px] w-full" frameBorder={0} />
    </div>
  );
}
