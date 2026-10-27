"use client";

import Link from "next/link";
import Image from "next/image";
import { AuthNavSlot } from "@/components/auth/AuthNavSlot";

// /convert 전용 얇은 앱 헤더. 랜딩 Nav와 토큰은 공유하되 CTA가 달라 별도 컴포넌트.
// 로고·홈으로 랜딩 복귀 경로 제공 + 현재 페이지(변환) 표시.
export function ConvertHeader() {
  return (
    <header className="flex items-center justify-between border-b border-line px-6 py-3">
      <Link href="/" aria-label="dothe 홈">
        <Image
          src="/dothe-logo.png"
          alt="dothe"
          width={1536}
          height={1024}
          priority
          className="h-10 w-auto"
        />
      </Link>
      <nav className="flex items-center gap-4 text-sm">
        <Link href="/" className="text-ink/70 transition hover:text-ink">
          홈
        </Link>
        <Link href="/convert" aria-current="page" className="font-medium text-accent-strong">
          변환
        </Link>
        <AuthNavSlot />
      </nav>
    </header>
  );
}
