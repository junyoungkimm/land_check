import Link from "next/link";
import Image from "next/image";
import { buttonVariants } from "@/components/ui/button";
import { cn } from "cn";

export function Nav() {
  return (
    <nav className="flex items-center justify-between border-b border-line px-6 py-3">
      <Link href="/" aria-label="dothe 홈">
        <Image
          src="/dothe-logo.png"
          alt="dothe"
          width={1536}
          height={1024}
          priority
          className="h-14 w-auto"
        />
      </Link>
      <Link href="/convert" className={cn(buttonVariants({ size: "default" }), "px-4")}>
        변환 시작
      </Link>
    </nav>
  );
}
