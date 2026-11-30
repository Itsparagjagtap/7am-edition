"use client";

import { useEffect, useState } from "react";
import type { Edition, Story } from "./types";

type IdleWindow = Window & {
  requestIdleCallback?: (cb: () => void, o?: { timeout: number }) => number;
  cancelIdleCallback?: (h: number) => void;
};

/**
 * Starts with server-rendered `initial` stories, then fetches the full edition JSON once the browser
 * is idle (or immediately when `eager`), so the first paint never waits on the big file.
 */
export function useEditionStories(src: string, initial: Story[], complete: boolean, eager = false) {
  const [stories, setStories] = useState<Story[]>(initial);
  const [done, setDone] = useState(complete);
  const [error, setError] = useState(false);

  useEffect(() => {
    if (done) return;
    let cancelled = false;
    const load = () =>
      fetch(src)
        .then((r) => (r.ok ? r.json() : Promise.reject(r.status)))
        .then((ed: Edition) => {
          if (!cancelled && Array.isArray(ed.stories)) {
            setStories(ed.stories);
            setDone(true);
          }
        })
        .catch(() => !cancelled && setError(true));
    const w = window as IdleWindow;
    let handle: number | undefined;
    if (eager || initial.length === 0) load();
    else if (w.requestIdleCallback) handle = w.requestIdleCallback(load, { timeout: 2500 });
    else handle = window.setTimeout(load, 1200);
    return () => {
      cancelled = true;
      if (handle !== undefined) {
        if (w.cancelIdleCallback) w.cancelIdleCallback(handle);
        window.clearTimeout(handle);
      }
    };
  }, [src, done, eager, initial.length]);

  return { stories, complete: done, error };
}
