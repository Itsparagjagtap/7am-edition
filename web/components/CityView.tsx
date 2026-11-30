"use client";

import { useEffect, useMemo, useState } from "react";
import { SearchIcon } from "./Icons";
import { usePrefs } from "./Providers";
import { ArticleList, ArticleSkeleton } from "./SearchResults";
import { Tr } from "./Tr";
import { CITIES, type City } from "@/lib/cities";
import { UI } from "@/lib/i18n";
import { norm, useDaySearch } from "@/lib/search";
import { ALL_NEWS } from "@/lib/search-core";

const PAGE = 40;
const TOP = 12; // places shown per group before "show all"
const K_CITY = "7am.city";
const VALID = new Set(CITIES.map((c) => c.id));

function Chip({ active, onClick, children, count, dim = false }: {
  active: boolean; onClick: () => void; children: React.ReactNode; count?: number; dim?: boolean;
}) {
  return (
    <button type="button" onClick={onClick} aria-pressed={active}
      className={`inline-flex items-center gap-1.5 rounded-full border px-4 py-2 text-[15px] font-semibold transition-colors focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-accent ${
        active ? "border-ink bg-ink text-bg" : `border-line bg-card text-ink hover:border-line-strong ${dim ? "opacity-60" : ""}`
      }`}>
      {active && <span aria-hidden="true">✓</span>}
      {children}
      {count !== undefined && (
        <span className={`text-[12.5px] font-medium ${active ? "opacity-80" : "text-faint"}`}>{count.toLocaleString("en-IN")}</span>
      )}
    </button>
  );
}

export function CityView({ date }: { date: string }) {
  const { lang } = usePrefs();
  const [selected, setSelected] = useState<string[]>([]);
  const [counts, setCounts] = useState<Record<string, number>>({});
  const [limit, setLimit] = useState(PAGE);
  const [find, setFind] = useState("");
  const [expanded, setExpanded] = useState<Record<string, boolean>>({});
  const param = selected.length ? selected.join(",") : ALL_NEWS;
  const { result, status } = useDaySearch(date, "", null, limit, param);

  useEffect(() => {
    const fromUrl = new URLSearchParams(window.location.search).get("city");
    let saved: string | null = null;
    try {
      saved = localStorage.getItem(K_CITY);
    } catch {}
    const ids = (fromUrl ?? saved ?? "").split(",").filter((id) => VALID.has(id));
    setSelected(ids);
    fetch(`/api/search?cities=1&date=${date}`)
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => d?.cities && setCounts(d.cities))
      .catch(() => {});
  }, [date]);

  const apply = (ids: string[]) => {
    setSelected(ids);
    setLimit(PAGE);
    try {
      if (ids.length) localStorage.setItem(K_CITY, ids.join(","));
      else localStorage.removeItem(K_CITY);
    } catch {}
    history.replaceState(null, "", ids.length ? `?city=${ids.join(",")}` : window.location.pathname);
  };
  /** Tap to add a place, tap again to remove it. No places selected = all news. */
  const toggle = (id: string) => apply(selected.includes(id) ? selected.filter((x) => x !== id) : [...selected, id]);

  const matches = (city: City) => {
    const q = norm(find.trim());
    if (!q) return true;
    return [city.label.en, city.label.hi, city.label.mr, ...city.en, ...(city.sec ?? []), ...city.native]
      .some((s) => norm(s).includes(q));
  };
  const byCount = (a: City, b: City) => (counts[b.id] ?? 0) - (counts[a.id] ?? 0);
  const groups = useMemo(() => (["mh", "in"] as const).map((g) => ({
    g, list: CITIES.filter((city) => city.group === g && matches(city)).sort(byCount),
  })), [counts, find]); // matches/byCount only read counts + find

  const chosen = CITIES.filter((city) => selected.includes(city.id));
  const placeholder = { en: "Find your city or district…", hi: "अपना शहर या ज़िला खोजें…", mr: "तुमचे शहर किंवा जिल्हा शोधा…" }[lang];

  return (
    <div>
      <div className="mb-5 flex flex-wrap items-center gap-3">
        <Chip active={!selected.length} onClick={() => apply([])} count={counts[ALL_NEWS]}>
          <Tr t={UI.allNews} />
        </Chip>
        <label className="relative min-w-[220px] flex-1 sm:max-w-sm">
          <span className="sr-only">{placeholder}</span>
          <SearchIcon className="pointer-events-none absolute left-3.5 top-1/2 h-[18px] w-[18px] -translate-y-1/2 text-faint" />
          <input type="search" value={find} onChange={(e) => setFind(e.target.value)} placeholder={placeholder}
            className="w-full rounded-full border border-line bg-card py-2.5 pl-10 pr-3 text-[15px] text-ink shadow-sm placeholder:text-faint focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/25" />
        </label>
      </div>

      {groups.map(({ g, list }) => {
        if (!list.length) return null;
        const open = expanded[g] || find.trim() !== "";
        const shown = open ? list : list.filter((city, i) => i < TOP || selected.includes(city.id));
        return (
          <div key={g} className="mb-4">
            <p className="mb-2 text-[12.5px] font-semibold uppercase tracking-[0.1em] text-faint">
              <Tr t={g === "mh" ? UI.cityGroupMh : UI.cityGroupIn} />
            </p>
            <div className="flex flex-wrap gap-2">
              {shown.map((city) => (
                <Chip key={city.id} active={selected.includes(city.id)} onClick={() => toggle(city.id)}
                  count={counts[city.id] ?? (Object.keys(counts).length ? 0 : undefined)}
                  dim={Object.keys(counts).length > 0 && !counts[city.id]}>
                  <Tr t={city.label} />
                </Chip>
              ))}
              {!open && list.length > shown.length && (
                <button type="button" onClick={() => setExpanded((e) => ({ ...e, [g]: true }))}
                  className="rounded-full px-3 py-2 text-[14px] font-semibold text-accent hover:underline focus-visible:outline-2 focus-visible:outline-accent">
                  + <Tr t={{ en: `Show all ${list.length}`, hi: `सभी ${list.length} दिखाएँ`, mr: `सर्व ${list.length} दाखवा` }} />
                </button>
              )}
            </div>
          </div>
        );
      })}

      <section className="mt-8" aria-live="polite">
        <h2 className="mb-3 flex flex-wrap items-baseline gap-x-2 gap-y-1 border-b border-line pb-2">
          <span className="font-serif text-[22px] font-bold text-ink">
            {chosen.length ? chosen.map((city, i) => (
              <span key={city.id}>{i > 0 && " · "}<Tr t={city.label} /></span>
            )) : <Tr t={UI.allNews} />}
          </span>
          {status === "ready" && result && (
            <span className="text-[13px] font-semibold text-faint">{result.total.toLocaleString("en-IN")}</span>
          )}
          {chosen.length > 0 && (
            <button type="button" onClick={() => apply([])}
              className="ml-auto rounded-full border border-line px-3 py-1 text-[13px] font-semibold text-muted hover:text-ink focus-visible:outline-2 focus-visible:outline-accent">
              ✕ <Tr t={UI.showAllNews} />
            </button>
          )}
        </h2>
        {status !== "ready" || !result ? (
          <ArticleSkeleton rows={6} />
        ) : result.articles.length === 0 ? (
          <p className="rounded-2xl border border-dashed border-line px-6 py-10 text-center text-[15px] text-muted">
            <Tr t={UI.cityNone} />
          </p>
        ) : (
          <>
            <ArticleList articles={result.articles} showCity={chosen.length !== 1} />
            {result.total > result.articles.length && (
              <div className="mt-5 flex justify-center">
                <button type="button" onClick={() => setLimit((n) => n + PAGE)}
                  className="rounded-full border border-line bg-card px-5 py-2.5 text-[14.5px] font-semibold text-ink shadow-sm hover:border-line-strong focus-visible:outline-2 focus-visible:outline-accent">
                  <Tr t={UI.moreArticles} />
                </button>
              </div>
            )}
          </>
        )}
      </section>
    </div>
  );
}
