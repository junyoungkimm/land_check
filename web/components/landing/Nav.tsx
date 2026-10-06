import Link from "next/link";
import { buttonVariants } from "@/components/ui/button";
import { cn } from "cn";

export function Nav() {
  return (
    <nav className="flex items-center justify-between border-b border-line px-6 py-4">
      <Link href="/" className="font-semibold text-ink">
        land_check
      </Link>
      <Link href="/convert" className={cn(buttonVariants({ size: "default" }), "px-4")}>
        변환 시작
      </Link>
    </nav>
  );
}
