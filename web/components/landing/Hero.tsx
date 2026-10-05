import Link from "next/link";
import { Contours } from "./Contours";

export function Hero() {
  return (
    <section className="relative overflow-hidden px-6 py-24 text-center">
      <Contours />
      <div className="relative mx-auto max-w-2xl">
        <h1 className="text-4xl font-bold tracking-tight text-ink sm:text-5xl">
          한국 지형을 3D·CAD 모델로
        </h1>
        <p className="mt-4 text-lg text-ink/70">
          지도에서 영역을 그리면 국가 공인 데이터로 지형·건물·도로를 변환해 드립니다.
        </p>
        <Link
          href="/convert"
          className="mt-8 inline-block rounded-md bg-accent px-6 py-3 font-semibold text-white transition hover:bg-accent/90"
        >
          지금 시작하기
        </Link>
      </div>
    </section>
  );
}
