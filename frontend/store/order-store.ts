import { create } from "zustand";

export type OrderStatusEvent = {
  orderId: number;
  status: string;
  at: string;
};

type OrderStore = {
  events: OrderStatusEvent[];
  push: (evt: OrderStatusEvent) => void;
};

export const useOrderStore = create<OrderStore>((set) => ({
  events: [],
  push: (evt) =>
    set((state) => ({
      events: [evt, ...state.events.filter((e) => e.orderId !== evt.orderId)].slice(0, 100),
    })),
}));
