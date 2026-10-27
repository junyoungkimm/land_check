"use client";

import Link from "next/link";
import { AUTH_UI_ENABLED } from "@/lib/constants";
import { useAuth } from "@/lib/auth";
import { AccountMenu } from "./AccountMenu";

// authEnabled seam: 기본값은 상수. 테스트/프리뷰에서 prop으로 덮어씀.
export function AuthNavSlot({ authEnabled = AUTH_UI_ENABLED }: { authEnabled?: boolean }) {
  const { user } = useAuth(); // hook은 조건 없이 호출(Provider 항상 마운트)
  if (!authEnabled) return null;
  return user ? (
    <>
      <Link href="/account" className="text-sm text-ink/70 transition hover:text-ink">
        내 변환
      </Link>
      <AccountMenu />
    </>
  ) : (
    <Link href="/login" className="text-sm text-ink/70 transition hover:text-ink">
      로그인
    </Link>
  );
}
