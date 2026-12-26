import "@/styles/globals.css";
import type { Metadata } from "next";

import { Providers } from "@/components/providers";
import { AppNav } from "@/components/app-nav";
import Script from "next/script";

export const metadata: Metadata = {
  title: "Advaitra Stock Intelligence",
  description: "Stock market analytics, trading tools, and source-linked stock research",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <Script src="https://cdn.platform.openai.com/deployments/chatkit/chatkit.js" strategy="afterInteractive" />
        <Providers>
          <AppNav />
          {children}
        </Providers>
      </body>
    </html>
  );
}
