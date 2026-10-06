import Link from "next/link";
import { buttonVariants } from "@/components/ui/button";
import { Contours } from "./Contours";

export function Hero() {
  return (
    <section className="relative overflow-hidden px-6 py-24 text-center">
      <Contours />
      <div className="relative mx-auto max-w-2xl">
        <h1 className="text-[clamp(2rem,5vw,3.25rem)] font-bold tracking-tight text-ink">
          한국 지형을 3D·CAD 모델로
        </h1>
        <p className="mt-4 text-lg text-ink/70">
          지도에서 영역을 그리면 국가 공인 데이터로 지형·건물·도로를 변환해 드립니다.
        </p>
        <Link href="/convert" className={buttonVariants({ size: "cta" }) + " mt-8"}>
          지금 시작하기
        </Link>
      </div>
    </section>
  );
}
