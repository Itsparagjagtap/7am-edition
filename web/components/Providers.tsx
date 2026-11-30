"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import type { Lang, Story } from "@/lib/types";

type Theme = "light" | "dark";

/** UI state only (language, theme, which "covered by" sheet is open). The app is read-only. */
interface Prefs {
  lang: Lang;
  setLang: (l: Lang) => void;
  theme: Theme;
  toggleTheme: () => void;
  now: number;
  coverage: Story | null;
  openCoverage: (s: Story) => void;
  closeCoverage: () => void;
}

const Ctx = createContext<Prefs | null>(null);
const K_LANG = "7am.lang";
const K_THEME = "7am.theme";

export function Providers({ children, serverNow }: { children: React.ReactNode; serverNow: number }) {
  const [lang, setLangState] = useState<Lang>("en");
  const [theme, setTheme] = useState<Theme>("light");
  const [now, setNow] = useState<number>(serverNow);
  const [coverage, setCoverage] = useState<Story | null>(null);

  useEffect(() => {
    const root = document.documentElement;
    const l = root.dataset.lang as Lang | undefined;
    if (l === "en" || l === "hi" || l === "mr") setLangState(l);
    setTheme(root.classList.contains("dark") ? "dark" : "light");
    setNow(Date.now());
    const t = window.setInterval(() => setNow(Date.now()), 60_000);
    return () => window.clearInterval(t);
  }, []);

  const setLang = useCallback((l: Lang) => {
    setLangState(l);
    document.documentElement.dataset.lang = l;
    document.documentElement.lang = l === "en" ? "en-IN" : l;
    try {
      localStorage.setItem(K_LANG, l);
    } catch {}
  }, []);

  const toggleTheme = useCallback(() => {
    setTheme((prev) => {
      const next = prev === "dark" ? "light" : "dark";
      document.documentElement.classList.toggle("dark", next === "dark");
      document.documentElement.style.colorScheme = next;
      try {
        localStorage.setItem(K_THEME, next);
      } catch {}
      return next;
    });
  }, []);

  const value = useMemo<Prefs>(
    () => ({
      lang, setLang, theme, toggleTheme, now, coverage,
      openCoverage: (s: Story) => setCoverage(s),
      closeCoverage: () => setCoverage(null),
    }),
    [lang, setLang, theme, toggleTheme, now, coverage],
  );

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function usePrefs(): Prefs {
  const v = useContext(Ctx);
  if (!v) throw new Error("usePrefs must be used inside <Providers>");
  return v;
}
