import { NextResponse } from "next/server";

export const dynamic = "force-dynamic"; // 프록시는 캐시 금지

// 제출 잡은 즉시 202 반환(엔큐만) → 멈춘 백엔드가 함수를 무한정 묶지 않게 상한.
const UPSTREAM_TIMEOUT_MS = 15_000;

function base(): string {
  const b = process.env.S1_BASE_URL;
  if (!b) throw new Error("S1_BASE_URL not configured");
  return b.replace(/\/$/, "");
}

export async function POST(req: Request) {
  let body: unknown;
  try {
    body = await req.json();
  } catch {
    return NextResponse.json({ detail: "invalid JSON body" }, { status: 400 });
  }

  let upstream: Response;
  try {
    upstream = await fetch(`${base()}/jobs`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(body),
      signal: AbortSignal.timeout(UPSTREAM_TIMEOUT_MS),
    });
  } catch (e) {
    // 미설정(base throw)·네트워크 다운·타임아웃 모두 여기. 원인은 서버 로그로만(클라 누출 금지).
    console.error("[proxy] POST /jobs upstream failed:", e);
    return NextResponse.json({ detail: "backend unreachable" }, { status: 502 });
  }

  const text = await upstream.text();
  return new NextResponse(text, {
    status: upstream.status,
    headers: { "content-type": upstream.headers.get("content-type") ?? "application/json" },
  });
}
