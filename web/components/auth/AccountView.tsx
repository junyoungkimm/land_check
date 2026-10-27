"use client";

import Link from "next/link";
import type { User } from "@/lib/auth";

export type Job = { id: string; region: string; formats: string };

// 더미 데이터. S5에서 실제 사용자 잡 fetch로 교체할 자리.
export const SAMPLE_JOBS: Job[] = [
  { id: "1", region: "광주 계림동", formats: "obj, skp" },
  { id: "2", region: "서울 강남구", formats: "obj" },
];

export function AccountView({ user, jobs }: { user: User; jobs: Job[] }) {
  if (!user) {
    return (
      <div className="rounded-2xl border border-line bg-white p-8 text-center">
        <p className="mb-4 text-sm text-ink/70">로그인이 필요해요.</p>
        <Link href="/login" className="font-semibold text-accent">로그인하러 가기</Link>
      </div>
    );
  }
  return (
    <div className="flex flex-col gap-6">
      <div className="flex items-center gap-3 rounded-2xl border border-line bg-white p-4">
        <div className="flex h-10 w-10 items-center justify-center rounded-full bg-accent text-sm font-bold text-white">
          {user.name.slice(0, 1)}
        </div>
        <div>
          <p className="text-sm font-semibold text-ink">{user.name}</p>
          <p className="text-xs text-ink/60">{user.email}</p>
        </div>
      </div>
      <section>
        <h2 className="mb-3 text-base font-semibold text-ink">내 변환</h2>
        {jobs.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-line bg-white p-8 text-center text-sm text-ink/60">
            아직 변환 내역이 없어요. 변환을 시작해 보세요.
          </div>
        ) : (
          <ul className="flex flex-col gap-2">
            {jobs.map((j) => (
              <li
                key={j.id}
                className="flex items-center justify-between rounded-xl border border-line bg-white px-4 py-3 text-sm text-ink"
              >
                <span>{j.region} · {j.formats}</span>
                {/* TODO(S5): 실제 다운로드 연결 시 button/a(download)로 — 지금은 더미 표식 */}
                <span className="rounded-full bg-paper px-3 py-1 text-xs text-ink/60">다운로드</span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
