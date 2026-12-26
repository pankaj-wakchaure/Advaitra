"use client";

import { useEffect } from "react";

import { useOrderStore } from "@/store/order-store";
import { useSignalStore } from "@/store/signal-store";

export function useSignalSocket() {
  const upsertSignal = useSignalStore((s) => s.upsert);
  const pushOrderEvent = useOrderStore((s) => s.push);

  useEffect(() => {
    const url = process.env.NEXT_PUBLIC_WS_URL ?? "ws://localhost:8000/ws";
    const ws = new WebSocket(url);

    ws.onmessage = (evt) => {
      try {
        const parsed = JSON.parse(evt.data);

        if (parsed?.event_type === "signal.intraday.v1") {
          upsertSignal({
            id: Number(parsed.signal_id),
            symbol: String(parsed.symbol ?? ""),
            strategy: String(parsed.strategy ?? "momentum_v1"),
            side: parsed.side === "SELL" ? "SELL" : "BUY",
            confidence: Number(parsed.confidence ?? 0),
          });
        }

        if (parsed?.event_type === "order.status.v1") {
          pushOrderEvent({
            orderId: Number(parsed.order_id ?? 0),
            status: String(parsed.status ?? "UNKNOWN"),
            at: new Date().toISOString(),
          });
        }
      } catch {
        // Ignore malformed payloads.
      }
    };

    return () => ws.close();
  }, [pushOrderEvent, upsertSignal]);
}
