import { promises as fs } from "fs";
import path from "path";
import { NextResponse, type NextRequest } from "next/server";
import { cityCounts, prepare, runSearch, type PreparedIndex } from "@/lib/search-core";
import type { SearchIndex } from "@/lib/types";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const DIR = path.join(process.cwd(), "public", "editions");
const DATE = /^\d{4}-\d{2}-\d{2}$/;
const cache = new Map<string, { mtime: number; ix: PreparedIndex }>();

async function latestDate(): Promise<string | null> {
  try {
    const raw = JSON.parse(await fs.readFile(path.join(DIR, "index.json"), "utf-8")) as { editions?: { date: string }[] };
    return raw.editions?.[0]?.date ?? null;
  } catch {
    return null;
  }
}

async function load(date: string): Promise<PreparedIndex | null> {
  const file = path.join(DIR, `${date}.search.json`);
  try {
    const { mtimeMs } = await fs.stat(file);
    const hit = cache.get(date);
    if (hit && hit.mtime === mtimeMs) return hit.ix;
    const ix = prepare(JSON.parse(await fs.readFile(file, "utf-8")) as SearchIndex);
    cache.set(date, { mtime: mtimeMs, ix });
    if (cache.size > 6) cache.delete(cache.keys().next().value as string); // keep memory bounded
    return ix;
  } catch {
    return null;
  }
}

/**
 * GET /api/search?q=delimitation&date=2026-11-29&paper=Loksatta&limit=30
 *     /api/search?city=pune&limit=40        a city's local news, newest first
 *     /api/search?cities=1                   how many local stories each city has
 */
export async function GET(req: NextRequest) {
  const sp = req.nextUrl.searchParams;
  const q = (sp.get("q") ?? "").slice(0, 120);
  const paper = sp.get("paper")?.slice(0, 80) || null;
  const city = sp.get("city")?.slice(0, 600) || null;
  const limit = Math.min(Math.max(Number(sp.get("limit")) || 30, 1), 100);
  let date = sp.get("date");
  if (!date || !DATE.test(date)) date = await latestDate();
  if (!date) return NextResponse.json({ error: "no edition" }, { status: 404 });

  const ix = await load(date);
  if (!ix) return NextResponse.json({ error: "no search index for this date" }, { status: 404 });
  if (sp.get("cities")) {
    return NextResponse.json({ date, cities: cityCounts(ix) }, { headers: { "Cache-Control": "public, max-age=60" } });
  }
  return NextResponse.json(
    { date, ...runSearch(ix, q, paper, limit, city) },
    { headers: { "Cache-Control": "public, max-age=60, s-maxage=300" } },
  );
}
