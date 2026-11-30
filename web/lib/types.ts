export type Lang = "en" | "hi" | "mr";
export const LANGS: Lang[] = ["en", "hi", "mr"];

export type ContentType = "News" | "Opinion" | "Editorial" | "Explainer" | "Interview" | "Analysis";
export type Section =
  | "Politics" | "Economy" | "Business" | "World" | "Sports" | "Science & Tech" | "Environment"
  | "Health" | "Education" | "Entertainment" | "Maharashtra" | "City/Local" | "Other";
export type Subject =
  | "Polity" | "Economy" | "Environment" | "Geography" | "History & Culture" | "Science & Tech"
  | "International Relations" | "Security" | "Social Issues" | "Government Schemes" | "Maharashtra GK";
export type Level = "Prelims" | "Mains" | "Both";

export type LangText = Record<Lang, string>;

export interface ExamTag {
  relevant: boolean;
  exams: ("UPSC" | "MPSC")[];
  subject: Subject | null;
  level: Level | null;
  why: string;
}

export interface SourceRef {
  source: string;
  domain: string;
  lang: Lang;
  url: string;
  kind?: string;
  icon?: string | null;
  native?: string | null;
}

export interface Story {
  id: string;
  headline: LangText;
  summary: LangText;
  summary_lang: Record<Lang, Lang>;
  content_type: ContentType;
  section: Section;
  exam: ExamTag;
  keywords: string[];
  published_at: string | null;
  primary: SourceRef;
  also_covered_by: SourceRef[];
  coverage_count: number;
  generated_by: string;
}

export interface Edition {
  date: string;
  generated_at: string;
  timezone: string;
  llm_provider: string;
  stats: Record<string, unknown>;
  stories: Story[];
}

/** editions/YYYY-MM-DD.search.json — every article collected that day, from every paper. */
export interface SearchPaper {
  name: string;
  native: string | null;
  domain: string;
  lang: Lang;
  kind: string;
  icon: string | null;
  o: string; // usual origin (https://www.example.com) — article paths are relative to it
  count: number;
  ok: boolean;
  note: string;
}

/** Compact row: [title, paper index, url or path, published epoch seconds, card id?] */
export type SearchRow = [string, number, string, number, string?];

export interface SearchIndex {
  date: string;
  papers: SearchPaper[];
  articles: SearchRow[];
}

export interface EditionIndexEntry {
  date: string;
  stories: number;
  exam_stories: number;
}
