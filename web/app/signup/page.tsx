import type { Metadata } from "next";
import { SignupForm } from "@/components/auth/SignupForm";

export const metadata: Metadata = { title: "회원가입" };

export default function SignupPage() {
  return (
    <main className="flex min-h-[70vh] items-center justify-center bg-paper px-4 py-12">
      <div className="w-full max-w-sm rounded-2xl border border-line bg-white p-6">
        <h1 className="mb-1 text-xl font-bold text-ink">회원가입</h1>
        <p className="mb-5 text-sm text-ink/60">무료로 시작하세요. 몇 초면 됩니다.</p>
        <SignupForm />
      </div>
    </main>
  );
}
