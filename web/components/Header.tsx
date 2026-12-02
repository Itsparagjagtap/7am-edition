"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { MoonIcon, SunIcon } from "./Icons";
import { LiveBadge, LiveLine, useLiveCount } from "./LiveCount";
import { usePrefs } from "./Providers";
import { Tr } from "./Tr";
import { LANG_LABEL, TOGGLE_LABEL, UI, type Tri } from "@/lib/i18n";
import { LANGS, type Lang } from "@/lib/types";

const NAV: { href: string; label: Tri; icon?: string }[] = [
  { href: "/", label: UI.navToday },
  { href: "/exam", label: UI.navExam, icon: "🎯" },
  { href: "/city", label: UI.navCity, icon: "📍" },
  { href: "/papers", label: UI.navPapers },
];

function LangToggle() {
  const { lang, setLang } = usePrefs();
  return (
    <div role="group" aria-label="Language / भाषा"
      className="inline-flex rounded-full border border-line bg-card p-0.5 text-[13px] shadow-sm">
      {LANGS.map((l: Lang) => (
        <button
          key={l}
          type="button"
          lang={l}
          onClick={() => setLang(l)}
          aria-pressed={lang === l}
          aria-label={TOGGLE_LABEL[l]}
          data-toggle={l}
          className="lang-btn rounded-full px-2 py-1 font-semibold text-muted transition-colors hover:text-ink focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-accent sm:px-3"
        >
          <span aria-hidden="true" className="sm:hidden">{LANG_LABEL[l].short}</span>
          <span aria-hidden="true" className="hidden sm:inline">{TOGGLE_LABEL[l]}</span>
        </button>
      ))}
    </div>
  );
}

export function Header() {
  const { theme, toggleTheme } = usePrefs();
  const pathname = usePathname();
  const live = useLiveCount();

  return (
    <header className="sticky top-0 z-30 border-b border-line bg-bg/85 backdrop-blur-md supports-[backdrop-filter]:bg-bg/75">
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-3 px-4 pt-3 sm:px-6">
        <div className="min-w-0">
          <Link href="/" className="group flex items-baseline gap-2 rounded-md focus-visible:outline-2 focus-visible:outline-accent">
            <span className="whitespace-nowrap font-serif text-[22px] font-bold leading-none tracking-tight text-ink sm:text-[30px]">
              <span className="text-amber-700 dark:text-amber-400">7AM</span> Edition
            </span>
            <span className="hidden text-[12.5px] font-medium text-faint md:inline">English · हिंदी · मराठी</span>
            <span className="sr-only">— home</span>
          </Link>
          <LiveLine live={live} />
        </div>
        <div className="flex items-center gap-2">
          <LiveBadge live={live} />
          <LangToggle />
          <button
            type="button"
            onClick={toggleTheme}
            aria-label={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
            className="rounded-full border border-line bg-card p-2 text-muted shadow-sm hover:text-ink focus-visible:outline-2 focus-visible:outline-accent"
          >
            <SunIcon className="hidden h-4 w-4 dark:block" />
            <MoonIcon className="h-4 w-4 dark:hidden" />
          </button>
        </div>
      </div>
      <nav aria-label="Main" className="mx-auto max-w-6xl px-2 sm:px-4">
        <ul className="no-scrollbar flex gap-1 overflow-x-auto">
          {NAV.map((item) => {
            const active = item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);
            return (
              <li key={item.href}>
                <Link
                  href={item.href}
                  aria-current={active ? "page" : undefined}
                  className={`relative inline-flex items-center gap-1.5 whitespace-nowrap px-3 py-2.5 text-[14px] font-semibold transition-colors focus-visible:outline-2 focus-visible:outline-accent ${
                    active ? "text-ink" : "text-faint hover:text-ink"
                  }`}
                >
                  {item.icon && <span aria-hidden="true">{item.icon}</span>}
                  <Tr t={item.label} />
                  {active && <span aria-hidden="true" className="absolute inset-x-3 -bottom-px h-[2.5px] rounded-full bg-ink" />}
                </Link>
              </li>
            );
          })}
        </ul>
      </nav>
    </header>
  );
}
