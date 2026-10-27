"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth";
import { SocialButtons } from "./SocialButtons";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

export function SignupForm() {
  const { signInMock } = useAuth();
  const router = useRouter();

  // stub: mock 세션. S5에서 실제 회원가입으로 교체.
  // (입력값·소셜 provider는 의도적으로 mock에 전달 안 함 — S5 실제 가입 때 배선.)
  const finish = () => {
    signInMock();
    router.push("/account");
  };

  return (
    <form
      className="flex flex-col gap-4"
      onSubmit={(e) => {
        e.preventDefault();
        finish();
      }}
    >
      <SocialButtons onProvider={() => finish()} />
      <div className="flex items-center gap-3 text-xs text-ink/60">
        <span className="h-px flex-1 bg-line" />
        또는 이메일로
        <span className="h-px flex-1 bg-line" />
      </div>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="name">이름</Label>
        <Input id="name" type="text" placeholder="홍길동" required autoComplete="name" />
      </div>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="email">이메일</Label>
        <Input id="email" type="email" placeholder="you@example.com" required autoComplete="email" />
      </div>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="password">비밀번호</Label>
        <Input id="password" type="password" required autoComplete="new-password" />
      </div>
      <Button type="submit" className="bg-accent text-white hover:bg-accent/90">
        가입하기
      </Button>
      <p className="text-center text-sm text-ink/70">
        이미 계정이 있으신가요? <Link href="/login" className="font-semibold text-accent">로그인</Link>
      </p>
      <p className="text-center text-xs text-ink/50">🔒 가입 정보는 안전하게 보관됩니다.</p>
    </form>
  );
}
