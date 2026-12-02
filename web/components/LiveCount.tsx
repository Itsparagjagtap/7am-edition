"use client";

import { useEffect, useState } from "react";
import { Tr } from "./Tr";
import { liveNow, num } from "@/lib/i18n";

const BEAT_MS = 60_000; // the server counts a tab as live for 150 s after its last heartbeat
const K_ID = "7am.live";

/** One id per browser tab (sessionStorage), so a refresh isn't counted as a second reader. */
function tabId(): string {
  const fresh = () =>
    typeof crypto !== "undefined" && "randomUUID" in crypto
      ? crypto.randomUUID()
      : Math.random().toString(36).slice(2) + Date.now().toString(36); // plain-http LAN access
  try {
    let id = sessionStorage.getItem(K_ID);
    if (!id) {
      id = fresh();
      sessionStorage.setItem(K_ID, id);
    }
    return id;
  } catch {
    return fresh();
  }
}

/** "● 12 reading now": people with the site open right now (see app/api/live/route.ts). */
export function LiveCount() {
  const [live, setLive] = useState<number | null>(null);

  useEffect(() => {
    const id = tabId();
    let timer: number | undefined;
    let off = false; // the site has no live-count storage: stop asking

    const beat = async () => {
      try {
        const res = await fetch("/api/live", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ id }),
          cache: "no-store",
        });
        const data = (await res.json()) as { live?: number | null };
        if (off) return;
        if (typeof data.live === "number") {
          setLive(data.live);
        } else {
          setLive(null);
          if (res.ok) {
            off = true;
            stop();
          }
        }
      } catch {
        /* offline for a moment: keep showing the last number */
      }
    };
    const start = () => {
      if (off || timer !== undefined) return;
      void beat();
      timer = window.setInterval(beat, BEAT_MS);
    };
    const stop = () => {
      if (timer !== undefined) window.clearInterval(timer);
      timer = undefined;
    };
    // a hidden tab (another app or tab in front) isn't reading: leave now, come back when visible
    const leave = () => {
      if (!off) navigator.sendBeacon?.("/api/live", JSON.stringify({ id, leave: true }));
    };
    const onVisibility = () => {
      if (document.visibilityState === "visible") {
        start();
      } else {
        stop();
        leave();
      }
    };

    if (document.visibilityState === "visible") start();
    document.addEventListener("visibilitychange", onVisibility);
    window.addEventListener("pagehide", leave);
    return () => {
      off = true;
      stop();
      document.removeEventListener("visibilitychange", onVisibility);
      window.removeEventListener("pagehide", leave);
    };
  }, []);

  if (live === null) return null;
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full border border-line bg-card px-2.5 py-1 text-[12.5px] font-semibold tabular-nums text-muted shadow-sm">
      <span aria-hidden="true" className="relative flex h-2 w-2">
        <span className="absolute inline-flex h-full w-full rounded-full bg-emerald-500 opacity-60 motion-safe:animate-ping" />
        <span className="relative inline-flex h-2 w-2 rounded-full bg-emerald-500" />
      </span>
      <span aria-hidden="true" className="sm:hidden">
        <Tr t={num(live)} />
      </span>
      <span className="sr-only sm:not-sr-only">
        <Tr t={liveNow(live)} />
      </span>
    </span>
  );
}
