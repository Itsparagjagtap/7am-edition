"use client";

import { useMemo, useState } from "react";
import { SkeletonGrid, StoryCard } from "./StoryCard";
import { Tr } from "./Tr";
import { LEVEL_LABEL, SUBJECT_LABEL, SUBJECT_ORDER, UI, type Tri } from "@/lib/i18n";
import type { Story, Subject } from "@/lib/types";
import { useEditionStories } from "@/lib/useEdition";

type ExamFilter = "all" | "UPSC" | "MPSC";
type LevelFilter = "all" | "Prelims" | "Mains";

function Seg<T extends string>({ value, options, onChange, label }: {
  value: T; options: { v: T; t: Tri }[]; onChange: (v: T) => void; label: string;
}) {
  return (
    <div role="group" aria-label={label} className="inline-flex rounded-full border border-line bg-card p-0.5 text-[13px] shadow-sm">
      {options.map((o) => (
        <button key={o.v} type="button" onClick={() => onChange(o.v)} aria-pressed={value === o.v}
          className={`rounded-full px-3 py-1 font-semibold transition-colors focus-visible:outline-2 focus-visible:outline-accent ${value === o.v ? "bg-exam-soft text-exam-ink" : "text-muted hover:text-ink"}`}>
          <Tr t={o.t} />
        </button>
      ))}
    </div>
  );
}

export function ExamView({ initial, total, src, subjectCounts }: {
  initial: Story[]; total: number; src: string; subjectCounts: Record<string, number>;
}) {
  const [exam, setExam] = useState<ExamFilter>("all");
  const [level, setLevel] = useState<LevelFilter>("all");
  const { stories: all, complete } = useEditionStories(src, initial, initial.length >= total,
    exam !== "all" || level !== "all");
  const stories = useMemo(() => (complete ? all.filter((s) => s.exam.relevant) : all), [all, complete]);

  const groups = useMemo(() => {
    const filtered = stories.filter((s) => {
      if (exam !== "all" && !s.exam.exams.includes(exam)) return false;
      if (level === "Prelims" && s.exam.level === "Mains") return false;
      if (level === "Mains" && s.exam.level === "Prelims") return false;
      return true;
    });
    const by = new Map<Subject, Story[]>();
    for (const s of filtered) {
      const subj = s.exam.subject ?? "Social Issues";
      by.set(subj, [...(by.get(subj) ?? []), s]);
    }
    return SUBJECT_ORDER.filter((s) => by.has(s)).map((s) => ({ subject: s, items: by.get(s)! }));
  }, [stories, exam, level]);

  if (total === 0) {
    return (
      <div className="rounded-2xl border border-dashed border-line px-6 py-14 text-center text-[16px] font-semibold text-ink">
        <Tr t={UI.noExam} />
      </div>
    );
  }

  return (
    <div>
      <div className="flex flex-wrap items-center gap-2">
        <Seg label="Exam" value={exam} onChange={setExam} options={[
          { v: "all", t: UI.all }, { v: "UPSC", t: { en: "UPSC", hi: "UPSC", mr: "UPSC" } },
          { v: "MPSC", t: { en: "MPSC", hi: "MPSC", mr: "MPSC" } },
        ]} />
        <Seg label="Stage" value={level} onChange={setLevel} options={[
          { v: "all", t: UI.all }, { v: "Prelims", t: LEVEL_LABEL.Prelims }, { v: "Mains", t: LEVEL_LABEL.Mains },
        ]} />
      </div>

      <nav aria-label="Subjects" className="no-scrollbar -mx-4 mt-4 flex gap-2 overflow-x-auto px-4 sm:mx-0 sm:flex-wrap sm:px-0">
        {(complete ? groups.map((g) => [g.subject, g.items.length] as const)
          : SUBJECT_ORDER.filter((s) => subjectCounts[s]).map((s) => [s, subjectCounts[s]] as const)
        ).map(([subject, n]) => (
          <a key={subject} href={`#subj-${subject.replace(/\W+/g, "-")}`}
            className="shrink-0 rounded-full border border-line bg-card px-3 py-1 text-[13px] font-semibold text-muted hover:border-exam hover:text-exam-ink focus-visible:outline-2 focus-visible:outline-accent">
            <Tr t={SUBJECT_LABEL[subject]} /> <span className="font-medium text-faint">{n}</span>
          </a>
        ))}
      </nav>

      {groups.length === 0 && (
        <p className="mt-8 rounded-2xl border border-dashed border-line px-6 py-12 text-center font-semibold"><Tr t={UI.noMatch} /></p>
      )}

      <div className="mt-6 space-y-10">
        {groups.map((g) => (
          <section key={g.subject} id={`subj-${g.subject.replace(/\W+/g, "-")}`} aria-labelledby={`t-${g.subject.replace(/\W+/g, "-")}`} className="scroll-mt-28">
            <h2 id={`t-${g.subject.replace(/\W+/g, "-")}`} className="mb-4 flex items-baseline gap-2 border-b border-line pb-2">
              <span aria-hidden="true">🎯</span>
              <span className="font-serif text-[21px] font-bold text-ink"><Tr t={SUBJECT_LABEL[g.subject]} /></span>
              <span className="text-[13px] font-semibold text-faint">{complete ? g.items.length : subjectCounts[g.subject] ?? g.items.length}</span>
            </h2>
            <ul className="grid grid-cols-1 gap-5 md:grid-cols-2 xl:grid-cols-3">
              {g.items.map((s) => (
                <li key={s.id} className="cv-auto"><StoryCard story={s} showWhy /></li>
              ))}
            </ul>
          </section>
        ))}
        {!complete && <SkeletonGrid count={3} />}
      </div>
    </div>
  );
}
