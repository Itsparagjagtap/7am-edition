import { Tr } from "./Tr";
import { UI, type Tri } from "@/lib/i18n";

export function PageIntro({ eyebrow, title, children }: { eyebrow?: Tri; title: Tri; children?: React.ReactNode }) {
  return (
    <section className="mb-6 border-b border-line pb-6">
      {eyebrow && (
        <p className="text-[12.5px] font-semibold uppercase tracking-[0.12em] text-faint"><Tr t={eyebrow} /></p>
      )}
      <h1 className="mt-1.5 font-serif text-[28px] font-bold leading-tight tracking-tight text-ink sm:text-[36px]">
        <Tr t={title} />
      </h1>
      {children && <div className="mt-2">{children}</div>}
    </section>
  );
}

export function NoEdition() {
  return (
    <div className="mx-auto max-w-lg rounded-2xl border border-dashed border-line px-6 py-16 text-center">
      <p className="font-serif text-[22px] font-bold text-ink"><Tr t={UI.noEdition} /></p>
      <p className="mt-2 text-[15px] text-muted"><Tr t={UI.noEditionHint} /></p>
    </div>
  );
}
