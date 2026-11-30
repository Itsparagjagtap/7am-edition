import { EditionView } from "@/components/EditionView";
import { NoEdition, PageIntro } from "@/components/PageIntro";
import { Tr } from "@/components/Tr";
import { editionMeta, getLatestEdition } from "@/lib/edition";
import { UI, toMr } from "@/lib/i18n";
import { formatEditionDate } from "@/lib/time";

export const revalidate = 60; // pick up the new 7 AM edition within a minute, without a rebuild

const FIRST_PAGE = 12; // server-rendered; the rest loads from the cached edition JSON when the browser is idle

export default async function HomePage() {
  const edition = await getLatestEdition();
  if (!edition) return <NoEdition />;
  const meta = editionMeta(edition);

  return (
    <>
      <PageIntro
        eyebrow={{
          en: formatEditionDate(edition.date, "en"),
          hi: formatEditionDate(edition.date, "hi"),
          mr: formatEditionDate(edition.date, "mr"),
        }}
        title={UI.today}
      >
        <p className="text-[14.5px] text-muted">
          <Tr t={{
            en: `${meta.total} stories · ${meta.examCount} for exam prep · from ${meta.papers} papers`,
            hi: `${meta.total} ख़बरें · ${meta.examCount} परीक्षा के लिए · ${meta.papers} अख़बारों से`,
            mr: `${toMr(meta.total)} बातम्या · ${toMr(meta.examCount)} परीक्षेसाठी · ${toMr(meta.papers)} वृत्तपत्रांतून`,
          }} />
        </p>
      </PageIntro>
      <EditionView
        initial={edition.stories.slice(0, FIRST_PAGE)}
        src={`/api/edition?date=${edition.date}`}
        total={meta.total}
        sectionCounts={meta.sectionCounts}
        examCount={meta.examCount}
        typeCounts={meta.typeCounts}
      />
    </>
  );
}
