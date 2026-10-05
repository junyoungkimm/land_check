import { NextResponse } from "next/server";
import { upstreamFetch } from "@/lib/upstream";

export const dynamic = "force-dynamic";

export async function GET(_req: Request, ctx: { params: Promise<{ id: string }> }) {
  const { id } = await ctx.params;
  const up = await upstreamFetch(`/jobs/${encodeURIComponent(id)}/result`);
  if (!up) return NextResponse.json({ detail: "backend unreachable" }, { status: 502 });

  if (up.status !== 200) {
    // 409(미완)·404 등은 본문·상태·content-type 그대로 전파.
    const text = await up.text();
    return new NextResponse(text, {
      status: up.status,
      headers: { "content-type": up.headers.get("content-type") ?? "application/json" },
    });
  }

  // 200: zip 바디 스트리밍 + 브라우저 다운로드 트리거.
  return new NextResponse(up.body, {
    status: 200,
    headers: {
      "content-type": "application/zip",
      "content-disposition": 'attachment; filename="terrain.zip"',
    },
  });
}
