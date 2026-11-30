import { promises as fs } from "fs";
import path from "path";
import { NextResponse, type NextRequest } from "next/server";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const DIR = path.join(process.cwd(), "public", "editions");
const DATE = /^\d{4}-\d{2}-\d{2}$/;

/**
 * GET /api/edition?date=2026-11-30 (or date=latest)
 * Read from disk on every request, so a new day's edition shows up while the site keeps running
 * (files added to /public after `next build` are not served by `next start`).
 */
export async function GET(req: NextRequest) {
  const date = req.nextUrl.searchParams.get("date") ?? "latest";
  const file = date === "latest" ? "latest.json" : DATE.test(date) ? `${date}.json` : null;
  if (!file) return NextResponse.json({ error: "bad date" }, { status: 400 });
  try {
    const body = await fs.readFile(path.join(DIR, file), "utf-8");
    return new NextResponse(body, {
      headers: { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "public, max-age=60" },
    });
  } catch {
    return NextResponse.json({ error: "not found" }, { status: 404 });
  }
}
