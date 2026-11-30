"use client";

import { memo } from "react";
import { Favicon } from "./Favicon";
import { PapersIcon } from "./Icons";
import { usePrefs } from "./Providers";
import { Tr } from "./Tr";
import { LEVEL_LABEL, SECTION_LABEL, SUBJECT_LABEL, TYPE_LABEL, TYPE_STYLE, UI, coveredBy, fallbackNote } from "@/lib/i18n";
import { timeAgo } from "@/lib/time";
import { LANGS, type Story } from "@/lib/types";

function StoryCardImpl({ story, showWhy = false }: { story: Story; showWhy?: boolean }) {
  const { openCoverage, now, lang } = usePrefs();
  const ex = story.exam;
  const headingId = `h-${story.id}`;

  return (
    <article
      aria-labelledby={headingId}
      className="group relative flex h-full flex-col rounded-2xl border border-line bg-card p-5 shadow-[0_1px_2px_rgba(16,24,40,0.04)] transition-[box-shadow,border-color,transform] duration-200 hover:-translate-y-0.5 hover:border-line-strong hover:shadow-[0_6px_24px_-8px_rgba(16,24,40,0.18)] has-[a.card-link:focus-visible]:ring-2 has-[a.card-link:focus-visible]:ring-accent motion-reduce:transition-none motion-reduce:hover:translate-y-0 sm:p-6"
    >
      {/* top row: paper · content-type pill on the right */}
      <div className="flex items-center justify-between gap-3">
        <div className="flex min-w-0 items-center gap-2">
          <Favicon src={story.primary.icon} name={story.primary.source} />
          <span className="truncate text-[13px] font-semibold tracking-[0.01em] text-muted">{story.primary.source}</span>
        </div>
        <span className={`shrink-0 rounded-full px-2.5 py-[3px] text-[11.5px] font-semibold uppercase tracking-[0.06em] ring-1 ring-inset ${TYPE_STYLE[story.content_type]}`}>
          <Tr t={TYPE_LABEL[story.content_type]} />
        </span>
      </div>

      {/* headline — the stretched link makes the whole card open the original article */}
      <h2 id={headingId} className="headline mt-3.5 text-[1.125rem] font-bold leading-[1.35] text-ink sm:text-[1.1875rem]">
        <a
          href={story.primary.url}
          target="_blank"
          rel="noopener noreferrer"
          className="card-link line-clamp-2 outline-none after:absolute after:inset-0 after:rounded-2xl after:content-['']"
        >
          {LANGS.map((l) => (
            <span key={l} data-l={l} lang={story.summary_lang[l]}>
              {story.headline[l]}
            </span>
          ))}
        </a>
      </h2>

      {/* ~50-word summary */}
      <p className="summary mt-2.5 text-[16px] leading-[1.6] text-ink/85 sm:text-[16.5px]">
        {LANGS.map((l) => (
          <span key={l} data-l={l} lang={story.summary_lang[l]}>
            {story.summary[l]}
          </span>
        ))}
      </p>
      {LANGS.map((l) =>
        story.summary_lang[l] !== l ? (
          <p key={l} data-l={l} className="mt-1.5 text-[12.5px] italic text-faint">
            {fallbackNote(story.summary_lang[l])[l]}
          </p>
        ) : null,
      )}

      {showWhy && ex.relevant && ex.why && (
        <p className="mt-3 rounded-lg border-l-[3px] border-exam bg-exam-soft px-3 py-2 text-[13.5px] leading-snug text-exam-ink">
          <span className="font-semibold"><Tr t={UI.why} />: </span>
          <span lang="en">{ex.why}</span>
        </p>
      )}

      {/* bottom row */}
      <div className="mt-auto flex flex-wrap items-center gap-x-2 gap-y-2 pt-4 text-[12.5px]">
        <span className="rounded-md bg-chip px-2 py-[3px] font-medium text-muted">
          <Tr t={SECTION_LABEL[story.section]} />
        </span>
        {ex.relevant && ex.subject && (
          <span className="rounded-md bg-exam-soft px-2 py-[3px] font-semibold text-exam-ink ring-1 ring-inset ring-exam/40"
            title={ex.exams.join(" · ")}>
            <span aria-hidden="true">🎯 </span>
            <Tr t={SUBJECT_LABEL[ex.subject]} />
            {ex.level && (
              <>
                {" · "}
                <Tr t={LEVEL_LABEL[ex.level]} />
              </>
            )}
          </span>
        )}
        {story.published_at && (
          <time dateTime={story.published_at} className="text-faint" suppressHydrationWarning>
            {timeAgo(story.published_at, now, lang)}
          </time>
        )}
        <button
          type="button"
          onClick={() => openCoverage(story)}
          className="relative z-10 ml-auto inline-flex items-center gap-1.5 rounded-md px-2 py-1 font-medium text-accent hover:bg-accent/10 focus-visible:outline-2 focus-visible:outline-accent"
          aria-haspopup="dialog"
        >
          <PapersIcon className="h-4 w-4" />
          <Tr t={coveredBy(story.coverage_count)} />
        </button>
      </div>
    </article>
  );
}

export const StoryCard = memo(StoryCardImpl);

export function CardSkeleton() {
  return (
    <div className="flex h-full flex-col rounded-2xl border border-line bg-card p-5 sm:p-6" aria-hidden="true">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <div className="h-5 w-5 animate-pulse rounded-[5px] bg-chip" />
          <div className="h-3 w-28 animate-pulse rounded bg-chip" />
        </div>
        <div className="h-5 w-16 animate-pulse rounded-full bg-chip" />
      </div>
      <div className="mt-4 h-5 w-11/12 animate-pulse rounded bg-chip" />
      <div className="mt-2 h-5 w-3/4 animate-pulse rounded bg-chip" />
      <div className="mt-4 space-y-2">
        <div className="h-3.5 w-full animate-pulse rounded bg-chip" />
        <div className="h-3.5 w-full animate-pulse rounded bg-chip" />
        <div className="h-3.5 w-5/6 animate-pulse rounded bg-chip" />
        <div className="h-3.5 w-2/3 animate-pulse rounded bg-chip" />
      </div>
      <div className="mt-auto flex gap-2 pt-5">
        <div className="h-5 w-16 animate-pulse rounded bg-chip" />
        <div className="h-5 w-24 animate-pulse rounded bg-chip" />
      </div>
    </div>
  );
}

export function SkeletonGrid({ count = 6 }: { count?: number }) {
  return (
    <div className="grid grid-cols-1 gap-5 md:grid-cols-2 xl:grid-cols-3" role="status" aria-label="Loading stories">
      {Array.from({ length: count }, (_, i) => (
        <CardSkeleton key={i} />
      ))}
    </div>
  );
}
