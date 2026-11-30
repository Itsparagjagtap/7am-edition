import type { Metadata } from "next";
import { ExamView } from "@/components/ExamView";
import { NoEdition, PageIntro } from "@/components/PageIntro";
import { Tr } from "@/components/Tr";
import { examStories, getLatestEdition } from "@/lib/edition";
import { SUBJECT_ORDER, UI } from "@/lib/i18n";
import { formatEditionDate } from "@/lib/time";
import type { Story } from "@/lib/types";

export const revalidate = 60;
export const metadata: Metadata = { title: "Exam — UPSC & MPSC current affairs" };

export default async function ExamPage() {
  const edition = await getLatestEdition();
  if (!edition) return <NoEdition />;
  return (
    <>
      <PageIntro
        eyebrow={{
          en: formatEditionDate(edition.date, "en"),
          hi: formatEditionDate(edition.date, "hi"),
          mr: formatEditionDate(edition.date, "mr"),
        }}
        title={UI.examTitle}
      >
        <p className="text-[14.5px] text-muted"><Tr t={UI.examIntro} /></p>
      </PageIntro>
      <ExamView initial={firstSlice(examStories(edition))} total={examStories(edition).length}
        src={`/api/edition?date=${edition.date}`} subjectCounts={subjectCounts(examStories(edition))} />
    </>
  );
}

function subjectCounts(stories: Story[]): Record<string, number> {
  const out: Record<string, number> = {};
  for (const s of stories) out[s.exam.subject ?? "Social Issues"] = (out[s.exam.subject ?? "Social Issues"] ?? 0) + 1;
  return out;
}

/** Server-render the first dozen exam stories (in subject order); the rest load from the cached edition JSON. */
function firstSlice(stories: Story[], n = 12): Story[] {
  const rank = (s: Story) => SUBJECT_ORDER.indexOf(s.exam.subject ?? "Social Issues");
  return [...stories].sort((a, b) => rank(a) - rank(b)).slice(0, n);
}
