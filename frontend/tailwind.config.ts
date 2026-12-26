import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./features/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: "#090d14",
        card: "#111827",
        accent: "#10b981",
      },
    },
  },
  plugins: [],
};

export default config;
