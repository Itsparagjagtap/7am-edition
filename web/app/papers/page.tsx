import { promises as fs } from "fs";
import path from "path";
import type { Metadata } from "next";
import Link from "next/link";
import { Favicon } from "@/components/Favicon";
import { NoEdition, PageIntro } from "@/components/PageIntro";
import { Tr } from "@/components/Tr";
import { getEditionIndex } from "@/lib/edition";
import { LANG_LABEL, PAPER_NOTE, UI, articlesToday, toMr } from "@/lib/i18n";
import type { Lang, SearchIndex, SearchPaper } from "@/lib/types";

export const revalidate = 60;
export const metadata: Metadata = { title: "All papers" };

async function loadPapers(): Promise<SearchPaper[] | null> {
  const date = (await getEditionIndex())[0]?.date;
  if (!date) return null;
  try {
    const raw = await fs.readFile(path.join(process.cwd(), "public", "editions", `${date}.search.json`), "utf-8");
    return (JSON.parse(raw) as SearchIndex).papers;
  } catch {
    return null;
  }
}

const GROUPS: { lang: Lang; title: { en: string; hi: string; mr: string } }[] = [
  { lang: "en", title: { en: "English", hi: "अंग्रेज़ी", mr: "इंग्रजी" } },
  { lang: "hi", title: { en: "Hindi · हिंदी", hi: "हिंदी", mr: "हिंदी" } },
  { lang: "mr", title: { en: "Marathi · मराठी", hi: "मराठी", mr: "मराठी" } },
];

export default async function PapersPage() {
  const papers = await loadPapers();
  if (!papers) return <NoEdition />;
  const total = papers.reduce((n, p) => n + p.count, 0);
  const working = papers.filter((p) => p.ok).length;

  return (
    <>
      <PageIntro title={UI.papersTitle}>
        <p className="text-[14.5px] text-muted">
          <Tr t={{
            en: `${total.toLocaleString("en-IN")} articles in the last 24 hours from ${working} of ${papers.length} papers. Tap a paper to see everything it published.`,
            hi: `पिछले 24 घंटों में ${papers.length} में से ${working} अख़बारों की ${total.toLocaleString("en-IN")} ख़बरें। किसी अख़बार पर टैप करें और उसकी सभी ख़बरें देखें।`,
            mr: `गेल्या २४ तासांत ${toMr(papers.length)} पैकी ${toMr(working)} वृत्तपत्रांतील ${toMr(total)} बातम्या. वृत्तपत्रावर टॅप करा आणि त्याच्या सर्व बातम्या पाहा.`,
          }} />
        </p>
      </PageIntro>
      <div className="space-y-10">
        {GROUPS.map((g) => {
          const list = papers.filter((p) => p.lang === g.lang).sort((a, b) => b.count - a.count || a.name.localeCompare(b.name));
          return (
            <section key={g.lang} aria-labelledby={`papers-${g.lang}`}>
              <h2 id={`papers-${g.lang}`} className="mb-4 flex items-baseline gap-2 border-b border-line pb-2">
                <span className="font-serif text-[21px] font-bold text-ink"><Tr t={g.title} /></span>
                <span className="text-[13px] font-semibold text-faint">{list.length}</span>
              </h2>
              <ul className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
                {list.map((p) => (
                  <li key={p.name}>
                    <Link href={`/?paper=${encodeURIComponent(p.name)}`}
                      className={`flex h-full items-center gap-3 rounded-2xl border border-line bg-card px-4 py-3 shadow-[0_1px_2px_rgba(16,24,40,0.04)] transition-colors hover:border-line-strong focus-visible:outline-2 focus-visible:outline-accent ${p.ok ? "" : "opacity-75"}`}>
                      <Favicon src={p.icon} name={p.name} size={28} />
                      <span className="min-w-0 flex-1">
                        <span className="block truncate text-[15px] font-semibold text-ink">{p.name}</span>
                        {p.native && <span lang={p.lang} className="block truncate text-[13px] text-muted">{p.native}</span>}
                        {!p.ok && (
                          <span className="block text-[12px] italic text-faint">
                            {PAPER_NOTE[p.note] ? <Tr t={PAPER_NOTE[p.note]} /> : p.note}
                          </span>
                        )}
                      </span>
                      <span className="shrink-0 text-right">
                        {p.ok ? (
                          <span className="block text-[15px] font-bold tabular-nums text-ink"><Tr t={articlesToday(p.count)} /></span>
                        ) : (
                          <span className="block text-[12.5px] font-semibold text-faint"><Tr t={UI.noPaperToday} /></span>
                        )}
                        <span className="block text-[11px] font-semibold text-faint">{LANG_LABEL[p.lang].short} · {p.kind}</span>
                      </span>
                    </Link>
                  </li>
                ))}
              </ul>
            </section>
          );
        })}
      </div>
    </>
  );
}
