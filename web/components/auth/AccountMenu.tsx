"use client";

import Link from "next/link";
import { useAuth } from "@/lib/auth";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";

export function AccountMenu() {
  const { user, signOut } = useAuth();
  if (!user) return null;
  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        aria-label="계정 메뉴"
        className="flex h-8 w-8 items-center justify-center rounded-full bg-accent text-sm font-bold text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent/50"
      >
        {user.name.slice(0, 1)}
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end">
        <DropdownMenuItem render={<Link href="/account" />}>내 변환</DropdownMenuItem>
        <DropdownMenuItem render={<Link href="/account" />}>계정</DropdownMenuItem>
        <DropdownMenuItem onClick={signOut}>로그아웃</DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
