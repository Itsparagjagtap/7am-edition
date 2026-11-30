"use client";

import { useEffect, useRef, useState } from "react";
import { prepare, runSearch, type PreparedIndex, type SearchResult } from "./search-core";
import type { SearchIndex } from "./types";

export { matchesAll, norm, terms } from "./search-core";
export type { ArticleOut, PaperOut, SearchResult } from "./search-core";

export type SearchStatus = "idle" | "loading" | "ready" | "missing";

/**
 * Searches every article of the day. Asks the server (/api/search returns only the top results, so it is
 * light on slow phones); if there is no server (pure static hosting) it downloads the day's index once and
 * searches in the browser with the same code.
 */
export function useDaySearch(date: string | null, query: string, paper: string | null, limit: number,
                             city: string | null = null) {
  const [result, setResult] = useState<SearchResult | null>(null);
  const [status, setStatus] = useState<SearchStatus>("idle");
  const mode = useRef<"api" | "static">("api");
  const local = useRef<{ date: string; ix: PreparedIndex } | null>(null);
  const active = !!date && (query.trim() !== "" || paper !== null || city !== null);

  useEffect(() => {
    if (!active || !date) {
      setResult(null);
      setStatus("idle");
      return;
    }
    const ctrl = new AbortController();
    const runStatic = async () => {
      if (!local.current || local.current.date !== date) {
        const r = await fetch(`/editions/${date}.search.json`, { signal: ctrl.signal });
        if (!r.ok) throw new Error(String(r.status));
        local.current = { date, ix: prepare((await r.json()) as SearchIndex) };
      }
      return runSearch(local.current.ix, query, paper, limit, city);
    };
    const runApi = async () => {
      const qs = new URLSearchParams({ date, q: query, limit: String(limit) });
      if (paper) qs.set("paper", paper);
      if (city) qs.set("city", city);
      const r = await fetch(`/api/search?${qs}`, { signal: ctrl.signal });
      if (!r.ok) throw new Error(String(r.status));
      return (await r.json()) as SearchResult;
    };
    setStatus((s) => (s === "ready" ? "ready" : "loading"));
    const timer = window.setTimeout(async () => {
      try {
        let res: SearchResult;
        if (mode.current === "api") {
          try {
            res = await runApi();
          } catch {
            if (ctrl.signal.aborted) return;
            mode.current = "static"; // no API (static hosting) → search in the browser
            res = await runStatic();
          }
        } else {
          res = await runStatic();
        }
        if (!ctrl.signal.aborted) {
          setResult(res);
          setStatus("ready");
        }
      } catch {
        if (!ctrl.signal.aborted) setStatus("missing");
      }
    }, 160);
    return () => {
      ctrl.abort();
      window.clearTimeout(timer);
    };
  }, [active, date, query, paper, limit, city]);

  return { result, status };
}
