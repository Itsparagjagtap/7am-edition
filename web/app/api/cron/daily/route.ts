import { promises as fs } from "fs";
import path from "path";
import { NextResponse, type NextRequest } from "next/server";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

/**
 * Starts the daily GitHub Actions run (.github/workflows/daily.yml) from Vercel's cron (web/vercel.json).
 *
 * Why: GitHub's own `schedule` trigger often starts hours late or not at all, while a run started through
 * the API starts at once. Vercel's cron is reliable (Hobby plan: once a day, within the scheduled hour).
 *
 * It does nothing when the edition this deployment serves is already today's (India time), so the backup
 * slot is free when the first one worked. The run itself is started with only_if_needed=true, so it also
 * stops early if another run published today's edition in the meantime.
 *
 * Environment (Vercel → project → Settings → Environment Variables, Production):
 *   CRON_SECRET            any long random text; Vercel sends it as "Authorization: Bearer <CRON_SECRET>"
 *   GITHUB_DISPATCH_TOKEN  fine-grained GitHub token for this repository with Actions: Read and write
 *   GITHUB_REPO            optional, default below
 */
const REPO = process.env.GITHUB_REPO || "Itsparagjagtap/7am-edition";
const API = process.env.GITHUB_API_URL || "https://api.github.com";
const WORKFLOW = "daily.yml";
const BRANCH = "main";
const EDITIONS = path.join(process.cwd(), "public", "editions", "index.json");

function todayInIndia(): string {
  return new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Kolkata" }).format(new Date()); // YYYY-MM-DD
}

async function liveEdition(): Promise<string | null> {
  try {
    const raw = JSON.parse(await fs.readFile(EDITIONS, "utf-8")) as { editions?: { date: string }[] };
    return raw.editions?.[0]?.date ?? null;
  } catch {
    return null;
  }
}

export async function GET(req: NextRequest) {
  const secret = process.env.CRON_SECRET;
  if (!secret || req.headers.get("authorization") !== `Bearer ${secret}`) {
    return NextResponse.json({ error: "unauthorized" }, { status: 401 });
  }
  const token = process.env.GITHUB_DISPATCH_TOKEN;
  if (!token) {
    console.error("daily cron: GITHUB_DISPATCH_TOKEN is not set");
    return NextResponse.json({ error: "GITHUB_DISPATCH_TOKEN is not set" }, { status: 500 });
  }

  const today = todayInIndia();
  const live = await liveEdition();
  if (live === today) {
    console.log(`daily cron: ${today}'s edition is already live, nothing to do`);
    return NextResponse.json({ started: false, today, live });
  }

  const res = await fetch(`${API}/repos/${REPO}/actions/workflows/${WORKFLOW}/dispatches`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${token}`,
      Accept: "application/vnd.github+json",
      "X-GitHub-Api-Version": "2022-11-28",
      "Content-Type": "application/json",
      "User-Agent": "7am-edition-cron",
    },
    body: JSON.stringify({ ref: BRANCH, inputs: { only_if_needed: "true" } }),
    cache: "no-store",
  });
  if (res.status !== 204) {
    const detail = (await res.text()).slice(0, 300);
    console.error(`daily cron: GitHub refused to start the run: HTTP ${res.status} ${detail}`);
    return NextResponse.json({ started: false, error: `GitHub HTTP ${res.status}`, detail }, { status: 502 });
  }
  console.log(`daily cron: started the GitHub run for ${today} (site had ${live ?? "no edition"})`);
  return NextResponse.json({ started: true, today, live });
}
