"use client";

import { Favicon } from "./Favicon";
import { CloseIcon, ExternalIcon } from "./Icons";
import { usePrefs } from "./Providers";
import { Tr } from "./Tr";
import { LANG_LABEL, PAPER_NOTE, UI, articlesToday, fromPaper } from "@/lib/i18n";
import { CITIES } from "@/lib/cities";
import type { ArticleOut, PaperOut } from "@/lib/search";
import { timeAgo } from "@/lib/time";

const CITY_LABEL = Object.fromEntries(CITIES.map((c) => [c.id, c.label]));

function Note({ note }: { note: string }) {
  const t = PAPER_NOTE[note];
  return t ? <Tr t={t} /> : <>{note}</>;
}

export function PaperChips({ papers, onPick }: { papers: PaperOut[]; onPick: (name: string) => void }) {
  return (
    <section aria-labelledby="papers-h">
      <h2 id="papers-h" className="mb-2.5 text-[12.5px] font-semibold uppercase tracking-[0.1em] text-faint">
        <Tr t={UI.papersHeading} />
      </h2>
      <ul className="flex flex-wrap gap-2">
        {papers.map((p) => (
          <li key={p.name}>
            <button type="button" onClick={() => onPick(p.name)}
              className="flex items-center gap-2.5 rounded-xl border border-line bg-card px-3 py-2 text-left shadow-sm hover:border-line-strong focus-visible:outline-2 focus-visible:outline-accent">
              <Favicon src={p.icon} name={p.name} size={22} />
              <span className="min-w-0">
                <span className="block text-[14px] font-semibold text-ink">
                  {p.name}
                  {p.native && <span lang={p.lang} className="ml-1.5 font-medium text-muted">{p.native}</span>}
                </span>
                <span className={`block text-[12px] ${p.ok ? "text-faint" : "italic text-faint"}`}>
                  {p.ok ? <Tr t={articlesToday(p.count)} /> : <><Tr t={UI.noPaperToday} /> · <Note note={p.note} /></>}
                </span>
              </span>
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}

export function PaperBanner({ paper, onClear }: { paper: PaperOut; onClear: () => void }) {
  return (
    <div className="flex items-center gap-3 rounded-2xl border border-line bg-card px-4 py-3 shadow-sm">
      <Favicon src={paper.icon} name={paper.name} size={28} />
      <div className="min-w-0 flex-1">
        <p className="text-[15.5px] font-bold text-ink">
          {paper.name}
          {paper.native && <span lang={paper.lang} className="ml-2 font-semibold text-muted">{paper.native}</span>}
        </p>
        <p className="text-[13px] text-muted">
          {paper.ok ? <Tr t={fromPaper(paper.name, paper.native, paper.count)} />
            : <><Tr t={UI.noPaperToday} /> — <Note note={paper.note} /></>}
        </p>
      </div>
      <button type="button" onClick={onClear} aria-label="Clear newspaper filter"
        className="inline-flex items-center gap-1 rounded-full border border-line px-3 py-1.5 text-[13px] font-semibold text-muted hover:text-ink focus-visible:outline-2 focus-visible:outline-accent">
        <CloseIcon className="h-3.5 w-3.5" /> <Tr t={UI.clear} />
      </button>
    </div>
  );
}

export function ArticleList({ articles, showPaper = true, showCity = false }: {
  articles: ArticleOut[]; showPaper?: boolean; showCity?: boolean;
}) {
  const { now, lang } = usePrefs();
  return (
    <ul className="divide-y divide-line overflow-hidden rounded-2xl border border-line bg-card">
      {articles.map((a) => (
        <li key={a.u}>
          <a href={a.u} target="_blank" rel="noopener noreferrer"
            className="flex gap-3 px-4 py-3.5 hover:bg-chip/60 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-accent">
            <span className="pt-0.5"><Favicon src={a.paper.icon} name={a.paper.name} size={20} /></span>
            <span className="min-w-0 flex-1">
              <span className="flex flex-wrap items-center gap-x-2 text-[12.5px] text-faint">
                {showPaper && <span className="font-semibold text-muted">{a.paper.name}</span>}
                <span className="rounded bg-chip px-1 py-px text-[11px] font-semibold text-muted">{LANG_LABEL[a.paper.lang].short}</span>
                {a.p && <time dateTime={a.p}>{timeAgo(a.p, now, lang)}</time>}
                {showCity && a.city && CITY_LABEL[a.city] && (
                  <span className="rounded bg-exam-soft px-1.5 py-px text-[11px] font-semibold text-exam-ink">
                    📍 <Tr t={CITY_LABEL[a.city]} />
                  </span>
                )}
              </span>
              <span lang={a.paper.lang} className="mt-0.5 block text-[15.5px] font-semibold leading-snug text-ink">{a.t}</span>
            </span>
            <ExternalIcon className="mt-1 h-4 w-4 shrink-0 text-faint" />
            <span className="sr-only">(opens the newspaper's site in a new tab)</span>
          </a>
        </li>
      ))}
    </ul>
  );
}

export function ArticleSkeleton({ rows = 4 }: { rows?: number }) {
  return (
    <div className="divide-y divide-line rounded-2xl border border-line bg-card" role="status" aria-label="Searching">
      {Array.from({ length: rows }, (_, i) => (
        <div key={i} className="flex gap-3 px-4 py-4">
          <div className="h-5 w-5 animate-pulse rounded bg-chip" />
          <div className="flex-1 space-y-2">
            <div className="h-3 w-32 animate-pulse rounded bg-chip" />
            <div className="h-4 w-11/12 animate-pulse rounded bg-chip" />
          </div>
        </div>
      ))}
    </div>
  );
}
