import { create } from "zustand";

export type Signal = {
  id: number;
  symbol: string;
  side: "BUY" | "SELL";
  confidence: number;
  strategy: string;
};

type SignalStore = {
  live: Signal[];
  upsert: (signal: Signal) => void;
};

export const useSignalStore = create<SignalStore>((set) => ({
  live: [],
  upsert: (signal) =>
    set((state) => ({
      live: [signal, ...state.live.filter((s) => s.id !== signal.id)].slice(0, 50),
    })),
}));
