import Link from "next/link";

export function ClosingCTA() {
  return (
    <section className="border-t border-line px-6 py-20 text-center">
      <h2 className="text-2xl font-bold text-ink">지금 바로 변환해 보세요</h2>
      <Link
        href="/convert"
        className="mt-6 inline-block rounded-md bg-accent px-6 py-3 font-semibold text-white transition hover:bg-accent/90"
      >
        변환 시작하기
      </Link>
    </section>
  );
}
