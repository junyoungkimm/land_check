import { NextResponse } from "next/server";
import { upstreamFetch } from "@/lib/upstream";

export const dynamic = "force-dynamic"; // 프록시는 캐시 금지

export async function POST(req: Request) {
  let body: unknown;
  try {
    body = await req.json();
  } catch {
    return NextResponse.json({ detail: "invalid JSON body" }, { status: 400 });
  }
  const up = await upstreamFetch("/jobs", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!up) return NextResponse.json({ detail: "backend unreachable" }, { status: 502 });
  const text = await up.text();
  return new NextResponse(text, {
    status: up.status,
    headers: { "content-type": up.headers.get("content-type") ?? "application/json" },
  });
}
