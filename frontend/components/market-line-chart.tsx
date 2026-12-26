"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import {
  ColorType,
  CrosshairMode,
  createChart,
  type IChartApi,
  type ISeriesApi,
  type Time,
} from "lightweight-charts";

import type { CandlePoint } from "@/lib/api/client";

type Props = {
  symbol: string;
  points: CandlePoint[];
};

type CandleDatum = {
  time: Time;
  open: number;
  high: number;
  low: number;
  close: number;
};

type VolDatum = {
  time: Time;
  value: number;
  color: string;
};

function toBusinessDay(ts: string): Time {
  const d = new Date(ts);
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}` as Time;
}

export function MarketLineChart({ symbol, points }: Props) {
  const wrapRef = useRef<HTMLDivElement | null>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const candleRef = useRef<ISeriesApi<"Candlestick"> | null>(null);
  const volRef = useRef<ISeriesApi<"Histogram"> | null>(null);

  const [hoverText, setHoverText] = useState("Hover chart for OHLC");

  const parsed = useMemo(() => {
    const candles: CandleDatum[] = [];
    const volumes: VolDatum[] = [];

    for (const p of points) {
      const time = toBusinessDay(p.ts);
      candles.push({
        time,
        open: p.open,
        high: p.high,
        low: p.low,
        close: p.close,
      });
      volumes.push({
        time,
        value: p.volume,
        color: p.close >= p.open ? "rgba(34, 197, 94, 0.45)" : "rgba(239, 68, 68, 0.45)",
      });
    }

    return { candles, volumes };
  }, [points]);

  useEffect(() => {
    if (!wrapRef.current || chartRef.current) return;

    const chart = createChart(wrapRef.current, {
      width: wrapRef.current.clientWidth,
      height: 460,
      layout: {
        background: { type: ColorType.Solid, color: "#020617" },
        textColor: "#94a3b8",
      },
      grid: {
        vertLines: { color: "#1f2937" },
        horzLines: { color: "#1f2937" },
      },
      crosshair: {
        mode: CrosshairMode.Normal,
        vertLine: { color: "#60a5fa", width: 1, style: 2 },
        horzLine: { color: "#60a5fa", width: 1, style: 2 },
      },
      rightPriceScale: {
        borderColor: "#334155",
      },
      timeScale: {
        borderColor: "#334155",
        timeVisible: false,
        secondsVisible: false,
      },
      localization: {
        priceFormatter: (price: number) => `INR ${price.toFixed(2)}`,
      },
    });

    const candleSeries = chart.addCandlestickSeries({
      upColor: "#22c55e",
      downColor: "#ef4444",
      borderDownColor: "#ef4444",
      borderUpColor: "#22c55e",
      wickDownColor: "#ef4444",
      wickUpColor: "#22c55e",
      priceLineVisible: true,
      priceLineColor: "#94a3b8",
    });

    const volumeSeries = chart.addHistogramSeries({
      priceFormat: { type: "volume" },
      priceScaleId: "",
    });

    volumeSeries.priceScale().applyOptions({
      scaleMargins: {
        top: 0.76,
        bottom: 0,
      },
    });

    chart.subscribeCrosshairMove((param) => {
      const c = param.seriesData.get(candleSeries) as { open: number; high: number; low: number; close: number } | undefined;
      if (!c) {
        setHoverText("Hover chart for OHLC");
        return;
      }
      setHoverText(`O ${c.open.toFixed(2)} H ${c.high.toFixed(2)} L ${c.low.toFixed(2)} C ${c.close.toFixed(2)}`);
    });

    const resizeObs = new ResizeObserver(() => {
      if (!wrapRef.current) return;
      chart.applyOptions({ width: wrapRef.current.clientWidth });
    });
    resizeObs.observe(wrapRef.current);

    chartRef.current = chart;
    candleRef.current = candleSeries;
    volRef.current = volumeSeries;

    return () => {
      resizeObs.disconnect();
      chart.remove();
      chartRef.current = null;
      candleRef.current = null;
      volRef.current = null;
    };
  }, []);

  useEffect(() => {
    if (!candleRef.current || !volRef.current || !chartRef.current) return;
    candleRef.current.setData(parsed.candles);
    volRef.current.setData(parsed.volumes);
    chartRef.current.timeScale().fitContent();
  }, [parsed]);

  const last = points.length ? points[points.length - 1].close : 0;
  const first = points.length ? points[0].close : 0;
  const pct = first ? ((last - first) / first) * 100 : 0;

  return (
    <div className="rounded-xl border border-gray-800 bg-slate-950 p-3">
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2 text-xs text-gray-300">
        <div className="flex gap-3">
          <span>{symbol}</span>
          <span>Last: INR {last.toFixed(2)}</span>
          <span className={pct >= 0 ? "text-green-400" : "text-red-400"}>{pct >= 0 ? "+" : ""}{pct.toFixed(2)}%</span>
        </div>
        <span className="text-gray-400">{hoverText}</span>
      </div>

      {points.length === 0 ? (
        <p className="py-24 text-center text-sm text-gray-500">No market data returned for symbol.</p>
      ) : (
        <div ref={wrapRef} className="h-[460px] w-full" />
      )}
    </div>
  );
}
