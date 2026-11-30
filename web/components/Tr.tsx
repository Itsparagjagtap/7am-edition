import type { Tri } from "@/lib/i18n";
import { LANGS } from "@/lib/types";

/**
 * Renders all three languages; CSS on <html data-lang> shows the active one.
 * This avoids any flash or hydration mismatch when a reader's saved language isn't English.
 */
export function Tr({ t, className }: { t: Tri; className?: string }) {
  return (
    <>
      {LANGS.map((l) => (
        <span key={l} data-l={l} lang={l === "en" ? "en" : l} className={className}>
          {t[l]}
        </span>
      ))}
    </>
  );
}
