"use client";

import { useState } from "react";

const TINTS = [
  "bg-rose-100 text-rose-800 dark:bg-rose-900/60 dark:text-rose-100",
  "bg-sky-100 text-sky-800 dark:bg-sky-900/60 dark:text-sky-100",
  "bg-amber-100 text-amber-900 dark:bg-amber-900/60 dark:text-amber-100",
  "bg-emerald-100 text-emerald-800 dark:bg-emerald-900/60 dark:text-emerald-100",
  "bg-violet-100 text-violet-800 dark:bg-violet-900/60 dark:text-violet-100",
  "bg-stone-200 text-stone-800 dark:bg-stone-700 dark:text-stone-100",
];

function tint(name: string) {
  let h = 0;
  for (const ch of name) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
  return TINTS[h % TINTS.length];
}

export function Favicon({ src, name, size = 20 }: { src?: string | null; name: string; size?: number }) {
  const [broken, setBroken] = useState(false);
  if (src && !broken) {
    return (
      <img src={src} alt="" width={size} height={size} loading="lazy" decoding="async" onError={() => setBroken(true)}
        className="shrink-0 rounded-[5px] bg-white ring-1 ring-black/5 dark:ring-white/10"
        style={{ width: size, height: size }} />
    );
  }
  return (
    <span aria-hidden="true" style={{ width: size, height: size, fontSize: size * 0.55 }}
      className={`inline-flex shrink-0 items-center justify-center rounded-[5px] font-semibold leading-none ${tint(name)}`}>
      {name.replace(/^The\s+/i, "").charAt(0).toUpperCase()}
    </span>
  );
}
