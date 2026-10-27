import type { Metadata } from "next";
import { LoginForm } from "@/components/auth/LoginForm";

export const metadata: Metadata = { title: "로그인" };

export default function LoginPage() {
  return (
    <main className="flex min-h-[70vh] items-center justify-center bg-paper px-4 py-12">
      <div className="w-full max-w-sm rounded-2xl border border-line bg-white p-6">
        <h1 className="mb-1 text-xl font-bold text-ink">로그인</h1>
        <p className="mb-5 text-sm text-ink/60">변환 내역을 저장하고 어디서나 이어서 작업하세요.</p>
        <LoginForm />
      </div>
    </main>
  );
}
