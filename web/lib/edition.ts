import "server-only";
import { promises as fs } from "fs";
import path from "path";
import type { Edition, EditionIndexEntry, Section, Story } from "./types";

const DIR = path.join(process.cwd(), "public", "editions");

async function readJson<T>(file: string): Promise<T | null> {
  try {
    return JSON.parse(await fs.readFile(path.join(DIR, file), "utf-8")) as T;
  } catch {
    return null;
  }
}

export async function getLatestEdition(): Promise<Edition | null> {
  const ed = await readJson<Edition>("latest.json");
  return ed && Array.isArray(ed.stories) ? ed : null;
}

export async function getEditionIndex(): Promise<EditionIndexEntry[]> {
  const idx = await readJson<{ editions: EditionIndexEntry[] }>("index.json");
  return idx?.editions ?? [];
}

export interface EditionMeta {
  date: string;
  generatedAt: string;
  total: number;
  examCount: number;
  sectionCounts: Partial<Record<Section, number>>;
  typeCounts: Record<string, number>;
  papers: number;
}

export function editionMeta(ed: Edition): EditionMeta {
  const sectionCounts: Partial<Record<Section, number>> = {};
  const typeCounts: Record<string, number> = {};
  const papers = new Set<string>();
  for (const s of ed.stories) {
    sectionCounts[s.section] = (sectionCounts[s.section] ?? 0) + 1;
    typeCounts[s.content_type] = (typeCounts[s.content_type] ?? 0) + 1;
    papers.add(s.primary.source);
    s.also_covered_by.forEach((o) => papers.add(o.source));
  }
  return {
    date: ed.date,
    generatedAt: ed.generated_at,
    total: ed.stories.length,
    examCount: ed.stories.filter((s) => s.exam.relevant).length,
    sectionCounts,
    typeCounts,
    papers: papers.size,
  };
}

export function examStories(ed: Edition): Story[] {
  return ed.stories.filter((s) => s.exam.relevant);
}
