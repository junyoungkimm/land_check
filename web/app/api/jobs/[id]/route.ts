import { NextResponse } from "next/server";
import { upstreamFetch } from "@/lib/upstream";

export const dynamic = "force-dynamic";

export async function GET(_req: Request, ctx: { params: Promise<{ id: string }> }) {
  const { id } = await ctx.params;
  const up = await upstreamFetch(`/jobs/${encodeURIComponent(id)}`);
  if (!up) return NextResponse.json({ detail: "backend unreachable" }, { status: 502 });
  const text = await up.text();
  return new NextResponse(text, {
    status: up.status,
    headers: { "content-type": up.headers.get("content-type") ?? "application/json" },
  });
}
