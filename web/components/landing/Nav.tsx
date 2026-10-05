import Link from "next/link";

export function Nav() {
  return (
    <nav className="flex items-center justify-between border-b border-line px-6 py-4">
      <Link href="/" className="font-semibold text-ink">
        land_check
      </Link>
      <Link
        href="/convert"
        className="rounded-md bg-accent px-4 py-2 text-sm font-medium text-white transition hover:bg-accent/90"
      >
        변환 시작
      </Link>
    </nav>
  );
}
