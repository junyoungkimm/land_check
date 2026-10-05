// S1 백엔드로의 공용 프록시 fetch. 3개 route handler(POST /jobs, GET status, GET result)가 공유.
// base URL 해석 + 타임아웃 + 실패 로깅을 한 곳에. S1_BASE_URL은 서버 전용(클라 노출 금지).
export const UPSTREAM_TIMEOUT_MS = 15_000;

export function upstreamUrl(path: string): string {
  const b = process.env.S1_BASE_URL;
  if (!b) throw new Error("S1_BASE_URL not configured");
  return `${b.replace(/\/$/, "")}${path}`;
}

// 미설정·네트워크 다운·타임아웃을 모두 null로 수렴 → 호출측이 502로 매핑.
// 실패 원인은 서버 로그로만(클라 누출 금지).
export async function upstreamFetch(path: string, init?: RequestInit): Promise<Response | null> {
  try {
    return await fetch(upstreamUrl(path), {
      ...init,
      signal: AbortSignal.timeout(UPSTREAM_TIMEOUT_MS),
    });
  } catch (e) {
    console.error(`[proxy] upstream ${path} failed:`, e);
    return null;
  }
}
