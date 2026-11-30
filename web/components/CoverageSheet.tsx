"use client";

import { useEffect, useRef } from "react";
import { Favicon } from "./Favicon";
import { CloseIcon, ExternalIcon } from "./Icons";
import { usePrefs } from "./Providers";
import { Tr } from "./Tr";
import { LANG_LABEL, UI, coveredBy } from "@/lib/i18n";
import { LANGS, type SourceRef } from "@/lib/types";

const KIND: Record<string, { en: string; hi: string; mr: string }> = {
  print: { en: "Newspaper", hi: "अख़बार", mr: "वृत्तपत्र" },
  tv: { en: "TV news", hi: "टीवी", mr: "टीव्ही" },
  digital: { en: "Digital", hi: "डिजिटल", mr: "डिजिटल" },
};

function Row({ s }: { s: SourceRef }) {
  return (
    <li>
      <a href={s.url} target="_blank" rel="noopener noreferrer"
        className="flex items-center gap-3 rounded-xl px-3 py-2.5 hover:bg-chip focus-visible:outline-2 focus-visible:outline-accent">
        <Favicon src={s.icon} name={s.source} size={22} />
        <span className="min-w-0 flex-1">
          <span className="block truncate text-[15px] font-semibold text-ink">{s.source}</span>
          <span className="block text-[12.5px] text-faint"><Tr t={KIND[s.kind ?? "digital"] ?? KIND.digital} /></span>
        </span>
        <span className="rounded-md bg-chip px-1.5 py-0.5 text-[11.5px] font-semibold text-muted" title={LANG_LABEL[s.lang].name.en}>
          {LANG_LABEL[s.lang].short}
        </span>
        <ExternalIcon className="h-4 w-4 shrink-0 text-faint" />
        <span className="sr-only">(opens in a new tab)</span>
      </a>
    </li>
  );
}

export function CoverageSheet() {
  const { coverage, closeCoverage } = usePrefs();
  const ref = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (coverage && !d.open) d.showModal();
    if (!coverage && d.open) d.close();
  }, [coverage]);

  const all = coverage ? [coverage.primary, ...coverage.also_covered_by] : [];

  return (
    <dialog
      ref={ref}
      onClose={closeCoverage}
      onClick={(e) => e.target === ref.current && closeCoverage()}
      aria-labelledby="coverage-title"
      className="m-0 mt-auto max-h-[80vh] w-full max-w-full rounded-t-3xl border border-line bg-card p-0 text-ink shadow-2xl backdrop:bg-black/45 backdrop:backdrop-blur-[2px] sm:m-auto sm:max-w-md sm:rounded-3xl"
    >
      {coverage && (
        <div className="flex max-h-[80vh] flex-col">
          <div className="flex items-start justify-between gap-4 border-b border-line px-5 pb-3 pt-5">
            <div className="min-w-0">
              <h2 id="coverage-title" className="text-[17px] font-bold"><Tr t={coveredBy(coverage.coverage_count)} /></h2>
              <p className="mt-1 line-clamp-2 text-[13.5px] text-muted">
                {LANGS.map((l) => (
                  <span key={l} data-l={l} lang={coverage.summary_lang[l]}>{coverage.headline[l]}</span>
                ))}
              </p>
            </div>
            <button type="button" onClick={closeCoverage} aria-label="Close"
              className="rounded-full p-2 text-muted hover:bg-chip focus-visible:outline-2 focus-visible:outline-accent">
              <CloseIcon className="h-4 w-4" />
            </button>
          </div>
          <ul className="overflow-y-auto overscroll-contain p-2">
            {all.map((s, i) => (
              <Row key={`${s.source}-${i}`} s={s} />
            ))}
          </ul>
          <p className="border-t border-line px-5 py-3 text-[12px] text-faint"><Tr t={UI.footer} /></p>
        </div>
      )}
    </dialog>
  );
}
