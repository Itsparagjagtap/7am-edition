"use client";

import { useEffect, useState } from "react";
import { Tr } from "./Tr";
import { liveNow } from "@/lib/i18n";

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

/**
 * How many people have the site open right now (see app/api/live/route.ts); null = don't show anything.
 * Call it once per page (the Header does) and pass the number to LiveBadge / LiveLine.
 */
export function useLiveCount(): number | null {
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

  return live;
}

function Dot() {
  return (
    <span aria-hidden="true" className="relative flex h-2 w-2 shrink-0">
      <span className="absolute inline-flex h-full w-full rounded-full bg-emerald-500 opacity-60 motion-safe:animate-ping" />
      <span className="relative inline-flex h-2 w-2 rounded-full bg-emerald-500" />
    </span>
  );
}

/** Larger screens: a pill in the header's top-right corner. */
export function LiveBadge({ live }: { live: number | null }) {
  if (live === null) return null;
  return (
    <span className="hidden items-center gap-1.5 whitespace-nowrap rounded-full border border-line bg-card px-2.5 py-1 text-[12.5px] font-semibold tabular-nums text-muted shadow-sm sm:inline-flex">
      <Dot />
      <Tr t={liveNow(live)} />
    </span>
  );
}

/** Phones: a small line under the site name; the top row has no room for the pill. */
export function LiveLine({ live }: { live: number | null }) {
  if (live === null) return null;
  return (
    <span className="mt-1 flex items-center gap-1.5 whitespace-nowrap text-[11.5px] font-semibold leading-none tabular-nums text-muted sm:hidden">
      <Dot />
      <Tr t={liveNow(live)} />
    </span>
  );
}
