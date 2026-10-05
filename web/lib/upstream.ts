// S1 백엔드로의 공용 프록시 fetch. 3개 route handler(POST /jobs, GET status, GET result)가 공유.
// base URL 해석 + 타임아웃 + 실패 로깅을 한 곳에. S1_BASE_URL은 서버 전용(클라 노출 금지).
export const UPSTREAM_TIMEOUT_MS = 15_000;

export function upstreamUrl(path: string): string {
  const b = process.env.S1_BASE_URL;
  if (!b) throw new Error("S1_BASE_URL not configured");
  return `${b.replace(/\/$/, "")}${path}`;
}

// 미설정·네트워크 다운·연결 타임아웃을 모두 null로 수렴 → 호출측이 502로 매핑.
// 실패 원인은 서버 로그로만(클라 누출 금지).
//
// ★타임아웃은 '연결/응답헤더 수신'까지만 덮고 바디 전송은 덮지 않는다.
// fetch가 resolve하면(=헤더 도착) 즉시 타이머를 해제 → 큰 결과 zip 다운로드가
// 15s를 넘겨도 스트림이 중간에 abort되지 않음(잘린 zip 방지). 멈춘 백엔드 연결은 여전히 상한.
export async function upstreamFetch(path: string, init?: RequestInit): Promise<Response | null> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), UPSTREAM_TIMEOUT_MS);
  try {
    return await fetch(upstreamUrl(path), { ...init, signal: controller.signal });
  } catch (e) {
    console.error(`[proxy] upstream ${path} failed:`, e);
    return null;
  } finally {
    clearTimeout(timer); // 헤더 도착(또는 실패) 시점에 해제 — 바디 스트리밍은 타임아웃 밖.
  }
}
