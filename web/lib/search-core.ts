/** Search logic shared by the /api/search route (server) and the static fallback (browser). */
import { detectCity } from "./cities";
import type { Lang, SearchIndex, SearchPaper } from "./types";

/**
 * Search-friendly form of a string: lower-case, Latin accents dropped, and Devanagari spelling
 * variants folded (nukta, ZWJ/ZWNJ, chandrabindu → anusvara) so "खबर" finds "ख़बर".
 */
export function norm(s: string): string {
  return s
    .normalize("NFD")
    .replace(/[̀-़ͯ‌‍]/g, "")
    .replace(/ँ/g, "ं")
    .normalize("NFC")
    .toLowerCase();
}

export function terms(query: string): string[] {
  return norm(query.trim()).split(/\s+/).filter(Boolean);
}

export function matchesAll(hay: string, ts: string[]): boolean {
  return ts.every((t) => hay.includes(t));
}

/** What the UI needs about a paper. */
export interface PaperOut {
  name: string;
  native: string | null;
  domain: string;
  lang: Lang;
  icon: string | null;
  count: number;
  ok: boolean;
  note: string;
}

export interface ArticleOut {
  t: string;
  u: string;
  p: string | null;
  c: string | null;
  city?: string | null;
  paper: PaperOut;
}

/** city value meaning "no city filter: every article from every paper" */
export const ALL_NEWS = "all";

export interface SearchResult {
  papers: PaperOut[]; // newspapers whose name matches the query
  picked: PaperOut | null; // the newspaper being browsed (?paper=)
  total: number; // all matching articles
  articles: ArticleOut[]; // first `limit` of them, best first
  papersWithNews: number;
}

interface PreparedArticle extends ArticleOut {
  hay: string;
  titleHay: string;
  city: string | null;
}

export interface PreparedIndex {
  papers: (PaperOut & { hay: string })[];
  articles: PreparedArticle[];
}

function safeDecode(s: string): string {
  try {
    return decodeURIComponent(s);
  } catch {
    return s;
  }
}

function paperOut(p: SearchPaper): PaperOut {
  return { name: p.name, native: p.native, domain: p.domain, lang: p.lang, icon: p.icon, count: p.count, ok: p.ok, note: p.note };
}

export function prepare(ix: SearchIndex): PreparedIndex {
  const papers = ix.papers.map((p) => ({
    ...paperOut(p),
    hay: norm([p.name, p.native ?? "", p.domain, p.domain.split(/[./]/)[0]].join(" ")),
  }));
  const articles: PreparedArticle[] = [];
  for (const [t, s, rawUrl, ts, c] of ix.articles) {
    const paper = papers[s];
    if (!paper) continue;
    const u = rawUrl.startsWith("/") ? ix.papers[s].o + rawUrl : rawUrl;
    const titleHay = norm(t);
    // URL slugs are often English even on Hindi/Marathi sites ("…/delimitation-bill-…"): search them too
    const slug = norm(safeDecode(u.replace(/^https?:\/\/[^/]+/, "")).replace(/[-_/.?=&]+/g, " "));
    articles.push({
      t, u, c: c ?? null, p: ts ? new Date(ts * 1000).toISOString() : null,
      paper, titleHay, hay: `${titleHay} ${slug} ${paper.hay}`, city: detectCity(u, t),
    });
  }
  return { papers, articles };
}

const strip = ({ hay: _h, titleHay: _t, ...a }: PreparedArticle): ArticleOut =>
  ({ ...a, paper: stripPaper(a.paper) });
const stripPaper = (p: PaperOut & { hay?: string }): PaperOut => paperOut(p as SearchPaper);

/** How many local stories each city has today. */
export function cityCounts(ix: PreparedIndex): Record<string, number> {
  const out: Record<string, number> = { [ALL_NEWS]: ix.articles.length };
  for (const a of ix.articles) if (a.city) out[a.city] = (out[a.city] ?? 0) + 1;
  return out;
}

export function runSearch(ix: PreparedIndex, query: string, paper: string | null, limit: number,
                          city: string | null = null): SearchResult {
  const ts = terms(query);
  const papersWithNews = ix.papers.filter((p) => p.ok).length;
  const picked = paper ? ix.papers.find((p) => p.name === paper) ?? null : null;
  let hits: PreparedArticle[];
  if (city) {
    // newest first (the index is already sorted by time), optionally narrowed by search words
    const wanted = new Set(city.split(","));  // one or more places: "pune,satara"
    hits = ix.articles.filter((a) => (city === ALL_NEWS || (a.city !== null && wanted.has(a.city)))
      && (!ts.length || matchesAll(a.hay, ts)));
  } else if (paper) {
    hits = ix.articles.filter((a) => a.paper.name === paper);
  } else if (ts.length) {
    const all = ix.articles.filter((a) => matchesAll(a.hay, ts));
    const inTitle = all.filter((a) => matchesAll(a.titleHay, ts));
    hits = inTitle.length === all.length ? all : [...inTitle, ...all.filter((a) => !matchesAll(a.titleHay, ts))];
  } else {
    hits = [];
  }
  const papers = !paper && !city && ts.length
    ? ix.papers.filter((p) => matchesAll(p.hay, ts)).slice(0, 12).map(stripPaper) : [];
  return {
    papers,
    picked: picked ? stripPaper(picked) : null,
    total: hits.length,
    articles: hits.slice(0, limit).map(strip),
    papersWithNews,
  };
}
