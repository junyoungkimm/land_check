"use client";

import { useAuth } from "@/lib/auth";
import { AccountView, SAMPLE_JOBS } from "@/components/auth/AccountView";

export default function AccountPage() {
  const { user, ready } = useAuth();
  if (!ready) return null; // localStorage 복원 전 깜빡임 방지
  return (
    <main className="mx-auto w-full max-w-2xl px-4 py-10">
      <h1 className="mb-6 text-xl font-bold text-ink">내 계정</h1>
      <AccountView user={user} jobs={user ? SAMPLE_JOBS : []} />
    </main>
  );
}
