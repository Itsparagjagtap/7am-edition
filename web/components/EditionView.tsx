"use client";

import { useDeferredValue, useEffect, useMemo, useState } from "react";
import { SearchIcon } from "./Icons";
import { usePrefs } from "./Providers";
import { ArticleList, ArticleSkeleton, PaperBanner, PaperChips } from "./SearchResults";
import { SkeletonGrid, StoryCard } from "./StoryCard";
import { Tr } from "./Tr";
import { SECTION_LABEL, SECTION_ORDER, SUBJECT_LABEL, TYPE_LABEL, TYPE_ORDER, TYPE_STYLE, UI, noResults } from "@/lib/i18n";
import { matchesAll, norm, terms as toTerms, useDaySearch } from "@/lib/search";
import { LANGS, type ContentType, type Section, type Story } from "@/lib/types";
import { useEditionStories } from "@/lib/useEdition";

const PAGE = 24;
const SEARCH_CARDS = 6;
const ARTICLE_PAGE = 30;
type SectionFilter = "all" | "exam" | Section;

function haystack(s: Story): string {
  const refs = [s.primary, ...s.also_covered_by];
  const parts: string[] = [s.section, s.content_type, ...s.keywords];
  for (const r of refs) parts.push(r.source, r.domain, r.native ?? "");
  for (const l of LANGS) parts.push(s.headline[l], s.summary[l]);
  if (s.exam.subject) parts.push(s.exam.subject, ...Object.values(SUBJECT_LABEL[s.exam.subject]));
  parts.push(...Object.values(SECTION_LABEL[s.section]));
  return norm(parts.join(" \u0001 "));
}

function Chip({ active, onClick, children, count, tone = "default" }: {
  active: boolean; onClick: () => void; children: React.ReactNode; count?: number; tone?: "default" | "exam";
}) {
  const base = "inline-flex shrink-0 items-center gap-1.5 rounded-full border px-3.5 py-1.5 text-[13.5px] font-semibold transition-colors focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-accent";
  const on = tone === "exam" ? "border-exam bg-exam-soft text-exam-ink" : "border-ink bg-ink text-bg";
  const off = tone === "exam"
    ? "border-exam/50 bg-card text-exam-ink hover:bg-exam-soft"
    : "border-line bg-card text-muted hover:border-line-strong hover:text-ink";
  return (
    <button type="button" onClick={onClick} aria-pressed={active} className={`${base} ${active ? on : off}`}>
      {children}
      {count !== undefined && <span className={`text-[12px] font-medium ${active ? "opacity-80" : "text-faint"}`}>{count}</span>}
    </button>
  );
}

function SectionHeading({ id, t, count }: { id: string; t: typeof UI.inEdition; count?: number }) {
  return (
    <h2 id={id} className="mb-3 flex items-baseline gap-2 border-b border-line pb-2">
      <span className="font-serif text-[19px] font-bold text-ink"><Tr t={t} /></span>
      {count !== undefined && <span className="text-[13px] font-semibold text-faint">{count}</span>}
    </h2>
  );
}

export function EditionView({ initial, src, total, sectionCounts, examCount, typeCounts, searchLabel = UI.search }: {
  initial: Story[];
  src: string;
  total?: number;
  sectionCounts?: Partial<Record<Section, number>>;
  examCount?: number;
  typeCounts?: Record<string, number>;
  searchLabel?: typeof UI.search;
}) {
  const { lang } = usePrefs();
  const [section, setSection] = useState<SectionFilter>("all");
  const [ctype, setCtype] = useState<ContentType | "all">("all");
  const [query, setQuery] = useState("");
  const [paper, setPaper] = useState<string | null>(null);
  const [visible, setVisible] = useState(PAGE);
  const [cardLimit, setCardLimit] = useState(SEARCH_CARDS);
  const [articleLimit, setArticleLimit] = useState(ARTICLE_PAGE);
  const deferredQuery = useDeferredValue(query);
  const ts = useMemo(() => toTerms(deferredQuery), [deferredQuery]);
  const searching = ts.length > 0 || paper !== null;

  const wantAll = section !== "all" || ctype !== "all" || searching || visible > PAGE;
  const { stories, complete, error } = useEditionStories(
    src, initial, initial.length > 0 && total !== undefined && initial.length >= total, wantAll);
  // src is "/api/edition?date=2026-11-30" (or a static "/editions/2026-11-30.json")
  const date = src.match(/\d{4}-\d{2}-\d{2}/)?.[0] ?? null;
  const { result, status: sstatus } = useDaySearch(date, deferredQuery, paper, articleLimit);

  const hay = useMemo(() => new Map(stories.map((s) => [s.id, haystack(s)])), [stories]);

  const counts = useMemo(() => {
    if (!complete && sectionCounts) return { sections: sectionCounts, exam: examCount ?? 0, types: typeCounts ?? {} };
    const sections: Partial<Record<Section, number>> = {};
    const types: Record<string, number> = {};
    let exam = 0;
    for (const s of stories) {
      sections[s.section] = (sections[s.section] ?? 0) + 1;
      types[s.content_type] = (types[s.content_type] ?? 0) + 1;
      if (s.exam.relevant) exam++;
    }
    return { sections, exam, types };
  }, [stories, complete, sectionCounts, examCount, typeCounts]);

  const filtered = useMemo(() => stories.filter((s) => {
    if (section === "exam" && !s.exam.relevant) return false;
    if (section !== "all" && section !== "exam" && s.section !== section) return false;
    if (ctype !== "all" && s.content_type !== ctype) return false;
    if (paper) return s.primary.source === paper || s.also_covered_by.some((o) => o.source === paper);
    if (ts.length) return matchesAll(hay.get(s.id) ?? "", ts);
    return true;
  }), [stories, section, ctype, paper, ts, hay]);

  const paperMatches = result?.papers ?? [];
  const articleMatches = result?.articles ?? [];
  const articleTotal = result?.total ?? 0;
  const pickedPaper = paper ? result?.picked ?? null : null;
  const papersWithNews = result?.papersWithNews ?? 0;

  // shareable searches: /?q=delimitation  or  /?paper=Loksatta
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const q = params.get("q");
    const p = params.get("paper");
    if (q) setQuery(q);
    if (p) setPaper(p);
  }, []);
  useEffect(() => setVisible(PAGE), [section, ctype, deferredQuery]);
  useEffect(() => {
    setCardLimit(SEARCH_CARDS);
    setArticleLimit(ARTICLE_PAGE);
  }, [deferredQuery, paper]);

  const sectionsPresent = SECTION_ORDER.filter((s) => (counts.sections[s] ?? 0) > 0);
  const typesPresent = TYPE_ORDER.filter((t) => (counts.types[t] ?? 0) > 0);
  const filtersActive = section !== "all" || ctype !== "all" || query.trim() !== "";
  const shown = filtered.slice(0, visible);
  const waitingForMore = !complete && !error && wantAll;
  const clearSearch = () => { setQuery(""); setPaper(null); };

  return (
    <div>
      <div className="space-y-3">
        <label className="relative block max-w-xl">
          <span className="sr-only">{searchLabel[lang]}</span>
          <SearchIcon className="pointer-events-none absolute left-3.5 top-1/2 h-[18px] w-[18px] -translate-y-1/2 text-faint" />
          <input
            type="search"
            value={query}
            onChange={(e) => { setQuery(e.target.value); setPaper(null); }}
            placeholder={searchLabel[lang]}
            enterKeyHint="search"
            autoComplete="off"
            className="w-full rounded-xl border border-line bg-card py-2.5 pl-10 pr-3 text-[15px] text-ink shadow-sm placeholder:text-faint focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/25"
          />
        </label>

        <div role="toolbar" aria-label="Filter by section" className="no-scrollbar -mx-4 flex gap-2 overflow-x-auto px-4 pb-1 sm:mx-0 sm:flex-wrap sm:px-0">
          <Chip active={section === "all"} onClick={() => setSection("all")} count={complete ? stories.length : total}>
            <Tr t={UI.all} />
          </Chip>
          <Chip tone="exam" active={section === "exam"} onClick={() => setSection(section === "exam" ? "all" : "exam")} count={counts.exam}>
            <span aria-hidden="true">🎯</span> <Tr t={UI.examChip} />
          </Chip>
          {sectionsPresent.map((s) => (
            <Chip key={s} active={section === s} onClick={() => setSection(section === s ? "all" : s)} count={counts.sections[s]}>
              <Tr t={SECTION_LABEL[s]} />
            </Chip>
          ))}
        </div>

        {typesPresent.length > 1 && (
          <div role="toolbar" aria-label="Filter by content type" className="no-scrollbar -mx-4 flex items-center gap-1.5 overflow-x-auto px-4 sm:mx-0 sm:flex-wrap sm:px-0">
            <button type="button" onClick={() => setCtype("all")} aria-pressed={ctype === "all"}
              className={`shrink-0 rounded-full px-3 py-1 text-[12.5px] font-semibold focus-visible:outline-2 focus-visible:outline-accent ${ctype === "all" ? "bg-chip text-ink" : "text-faint hover:text-ink"}`}>
              <Tr t={UI.allTypes} />
            </button>
            {typesPresent.map((t) => (
              <button key={t} type="button" onClick={() => setCtype(ctype === t ? "all" : t)} aria-pressed={ctype === t}
                className={`shrink-0 rounded-full px-3 py-1 text-[12.5px] font-semibold ring-1 ring-inset transition-opacity focus-visible:outline-2 focus-visible:outline-accent ${TYPE_STYLE[t]} ${ctype === "all" || ctype === t ? "" : "opacity-55 hover:opacity-100"}`}>
                <Tr t={TYPE_LABEL[t]} /> <span className="font-medium opacity-75">{counts.types[t]}</span>
              </button>
            ))}
          </div>
        )}
      </div>

      <div id="stories" className="mt-6" aria-live="polite">
        {searching ? (
          /* ------------------------------------------------ search: cards + every article of the day */
          <div className="space-y-8">
            {pickedPaper && <PaperBanner paper={pickedPaper} onClear={clearSearch} />}
            {paperMatches.length > 0 && <PaperChips papers={paperMatches} onPick={setPaper} />}

            {(filtered.length > 0 || waitingForMore) && (
              <section aria-labelledby="cards-h">
                <SectionHeading id="cards-h" t={UI.inEdition} count={complete ? filtered.length : undefined} />
                {filtered.length > 0 && (
                  <ul className="grid grid-cols-1 gap-5 md:grid-cols-2 xl:grid-cols-3">
                    {filtered.slice(0, cardLimit).map((s) => (
                      <li key={s.id} className="cv-auto"><StoryCard story={s} /></li>
                    ))}
                  </ul>
                )}
                {waitingForMore && filtered.length === 0 && <SkeletonGrid count={3} />}
                {filtered.length > cardLimit && (
                  <div className="mt-5 flex justify-center">
                    <button type="button" onClick={() => setCardLimit((n) => n + PAGE)}
                      className="rounded-full border border-line bg-card px-5 py-2 text-[14px] font-semibold text-ink shadow-sm hover:border-line-strong focus-visible:outline-2 focus-visible:outline-accent">
                      <Tr t={UI.loadMore} />
                    </button>
                  </div>
                )}
              </section>
            )}

            {sstatus !== "missing" && !(pickedPaper && !pickedPaper.ok) && (
              <section aria-labelledby="articles-h">
                <SectionHeading id="articles-h" t={UI.allArticles} count={sstatus === "ready" ? articleTotal : undefined} />
                {sstatus !== "ready" ? (
                  <>
                    <p className="mb-3 text-[13.5px] text-faint"><Tr t={UI.searchingAll} /></p>
                    <ArticleSkeleton />
                  </>
                ) : articleMatches.length > 0 ? (
                  <>
                    <ArticleList articles={articleMatches} showPaper={!paper} />
                    {articleTotal > articleMatches.length && (
                      <div className="mt-5 flex justify-center">
                        <button type="button" onClick={() => setArticleLimit((n) => n + ARTICLE_PAGE)}
                          className="rounded-full border border-line bg-card px-5 py-2 text-[14px] font-semibold text-ink shadow-sm hover:border-line-strong focus-visible:outline-2 focus-visible:outline-accent">
                          <Tr t={UI.moreArticles} />
                        </button>
                      </div>
                    )}
                  </>
                ) : filtered.length === 0 && paperMatches.length === 0 && !pickedPaper ? (
                  <div className="rounded-2xl border border-dashed border-line px-6 py-10 text-center">
                    <p className="mx-auto max-w-xl text-[15px] text-muted"><Tr t={noResults(query.trim(), papersWithNews)} /></p>
                    <button type="button" onClick={clearSearch}
                      className="mt-4 rounded-full border border-line bg-card px-4 py-2 text-[14px] font-semibold text-ink hover:border-line-strong focus-visible:outline-2 focus-visible:outline-accent">
                      <Tr t={UI.reset} />
                    </button>
                  </div>
                ) : null}
              </section>
            )}

            {sstatus === "missing" && filtered.length === 0 && !waitingForMore && (
              <div className="rounded-2xl border border-dashed border-line px-6 py-10 text-center text-[15px] font-semibold text-ink">
                <Tr t={UI.noMatch} />
              </div>
            )}
          </div>
        ) : stories.length === 0 && !error ? (
          <SkeletonGrid />
        ) : shown.length === 0 && !waitingForMore ? (
          <div className="rounded-2xl border border-dashed border-line px-6 py-14 text-center">
            <p className="text-[16px] font-semibold text-ink">{error && stories.length === 0 ? <Tr t={UI.loadFailed} /> : <Tr t={UI.noMatch} />}</p>
            {filtersActive && (
              <button type="button" onClick={() => { setSection("all"); setCtype("all"); clearSearch(); }}
                className="mt-4 rounded-full border border-line bg-card px-4 py-2 text-[14px] font-semibold text-ink hover:border-line-strong focus-visible:outline-2 focus-visible:outline-accent">
                <Tr t={UI.reset} />
              </button>
            )}
          </div>
        ) : (
          <>
            <ul className="grid grid-cols-1 gap-5 md:grid-cols-2 xl:grid-cols-3">
              {shown.map((s) => (
                <li key={s.id} className="cv-auto">
                  <StoryCard story={s} />
                </li>
              ))}
            </ul>
            {waitingForMore && <div className="mt-5"><SkeletonGrid count={3} /></div>}
            {!waitingForMore && (filtered.length > shown.length || (!complete && !error && stories.length < (total ?? 0))) && (
              <div className="mt-8 flex justify-center">
                <button type="button" onClick={() => setVisible((v) => Math.max(v, shown.length) + PAGE)}
                  className="rounded-full border border-line bg-card px-5 py-2.5 text-[14.5px] font-semibold text-ink shadow-sm hover:border-line-strong focus-visible:outline-2 focus-visible:outline-accent">
                  <Tr t={UI.loadMore} />
                </button>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}
