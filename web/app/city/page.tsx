import type { Metadata } from "next";
import { CityView } from "@/components/CityView";
import { NoEdition, PageIntro } from "@/components/PageIntro";
import { Tr } from "@/components/Tr";
import { getEditionIndex } from "@/lib/edition";
import { UI } from "@/lib/i18n";

export const revalidate = 60;
export const metadata: Metadata = { title: "My City" };

export default async function CityPage() {
  const date = (await getEditionIndex())[0]?.date;
  if (!date) return <NoEdition />;
  return (
    <>
      <PageIntro title={UI.cityTitle}>
        <p className="text-[14.5px] text-muted"><Tr t={UI.cityIntro} /></p>
      </PageIntro>
      <CityView date={date} />
    </>
  );
}
