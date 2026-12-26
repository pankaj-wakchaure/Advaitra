"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { Route } from "next";

const links = [
  { href: "/", label: "Market Command Center" },
  { href: "/stock-intelligence", label: "Stock Intelligence" },
  { href: "/ai-research", label: "AI Research Assistant" },
  { href: "/ai-research-lab", label: "AI Research Lab" },
] as const;

export function AppNav() {
  const pathname = usePathname();
  return (
    <nav aria-label="Main navigation" className="border-b border-gray-800 bg-slate-950/90 px-4 py-3">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-2">
        <span className="mr-3 text-sm font-bold tracking-wide text-cyan-200">ADVAITRA</span>
        {links.map((link) => {
          const active = pathname === link.href;
          return (
            <Link
              key={link.href}
              href={link.href as Route}
              aria-current={active ? "page" : undefined}
              className={`rounded-lg px-3 py-2 text-sm transition ${active ? "bg-cyan-950 text-cyan-200" : "text-gray-300 hover:bg-slate-900 hover:text-white"}`}
            >
              {link.label}
            </Link>
          );
        })}
      </div>
    </nav>
  );
}
