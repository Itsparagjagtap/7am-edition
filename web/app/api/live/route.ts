import { NextResponse, type NextRequest } from "next/server";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

/**
 * How many people are reading right now.
 *
 * Every open tab sends a heartbeat every 60 s (components/LiveCount.tsx); a tab seen in the last 150 s
 * counts as live, and a tab that is closed or hidden is removed at once. Tabs are kept in a Redis sorted
 * set (member = random tab id, score = last heartbeat), so the count is shared by all of Vercel's
 * server instances.
 *
 * Storage: Upstash Redis, free plan (no credit card; 500K commands a month). Vercel → project → Storage →
 * Upstash for Redis → connect it to this project; Vercel adds the env vars below by itself. Without them
 * the route answers {"live": null} and the header shows nothing. If the free quota ever runs out, Upstash
 * refuses the commands and the badge hides until the next month; nothing is charged without a card.
 *
 * Cost: a heartbeat is 2 commands (ZADD + ZCOUNT); old tabs are swept on ~1 in 20 heartbeats; leaving is
 * 1 command. About 2 commands per reader-minute, so 500K covers ~230,000 reader-minutes a month.
 *
 * POST /api/live {"id": "<tab id>"}                 heartbeat → {"live": 12}
 * POST /api/live {"id": "<tab id>", "leave": true}  tab closed or hidden → removed at once
 */
const REST_URL = process.env.UPSTASH_REDIS_REST_URL ?? process.env.KV_REST_API_URL;
const REST_TOKEN = process.env.UPSTASH_REDIS_REST_TOKEN ?? process.env.KV_REST_API_TOKEN;
const KEY = "7am:live";
const WINDOW_MS = 150_000;
const SWEEP_CHANCE = 0.05;
const TAB_ID = /^[A-Za-z0-9-]{8,64}$/;
const NO_STORE = { "Cache-Control": "no-store" };

async function redis(commands: (string | number)[][]): Promise<unknown[]> {
  const res = await fetch(`${REST_URL}/pipeline`, {
    method: "POST",
    headers: { Authorization: `Bearer ${REST_TOKEN}`, "Content-Type": "application/json" },
    body: JSON.stringify(commands),
    cache: "no-store",
  });
  if (!res.ok) throw new Error(`Upstash HTTP ${res.status}: ${(await res.text()).slice(0, 200)}`);
  const out = (await res.json()) as { result?: unknown; error?: string }[];
  const failed = out.find((r) => r.error);
  if (failed) throw new Error(`Upstash: ${failed.error}`); // e.g. the monthly free quota is used up
  return out.map((r) => r.result);
}

export async function POST(req: NextRequest) {
  if (!REST_URL || !REST_TOKEN) return NextResponse.json({ live: null }, { headers: NO_STORE });

  // sendBeacon posts text/plain, so parse the body as text
  let body: { id?: unknown; leave?: unknown } = {};
  try {
    body = JSON.parse(await req.text());
  } catch {
    /* handled below */
  }
  const id = typeof body.id === "string" && TAB_ID.test(body.id) ? body.id : null;
  if (!id) return NextResponse.json({ error: "bad id" }, { status: 400, headers: NO_STORE });

  try {
    if (body.leave) {
      await redis([["ZREM", KEY, id]]);
      return new NextResponse(null, { status: 204, headers: NO_STORE });
    }
    const now = Date.now();
    const since = now - WINDOW_MS;
    const commands: (string | number)[][] = [
      ["ZADD", KEY, now, id],
      ["ZCOUNT", KEY, since, "+inf"], // counts only fresh tabs, so stale ones needn't be removed first
    ];
    if (Math.random() < SWEEP_CHANCE) commands.push(["ZREMRANGEBYSCORE", KEY, "-inf", `(${since}`]);
    const live = Number((await redis(commands))[1]);
    if (!Number.isFinite(live)) throw new Error("Upstash: no count returned");
    return NextResponse.json({ live: Math.max(live, 1) }, { headers: NO_STORE });
  } catch (e) {
    console.error("live count:", e);
    return NextResponse.json({ live: null }, { status: 503, headers: NO_STORE });
  }
}
