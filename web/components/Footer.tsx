import { Tr } from "./Tr";
import { UI } from "@/lib/i18n";

export function Footer() {
  return (
    <footer className="mt-16 border-t border-line">
      <div className="mx-auto max-w-6xl px-4 py-8 text-[13.5px] leading-relaxed text-muted sm:px-6">
        <p className="max-w-3xl"><Tr t={UI.footer} /></p>
        <p className="mt-2 text-faint">
          <span className="font-serif font-bold text-ink"><span className="text-amber-700 dark:text-amber-400">7AM</span> Edition</span> · <Tr t={UI.free} />
        </p>
      </div>
    </footer>
  );
}
