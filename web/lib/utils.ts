// className 병합 유틸(shadcn 관례의 `cn`). shadcn 기본 템플릿은 clsx+tailwind-merge를
// 직접 조합하지만, 스캐폴드는 동작적으로 동일한 `cn` 패키지(내부에서 clsx+tailwind-merge
// 수행)를 채택했다 — 충돌 클래스 병합·조건부 클래스 모두 shadcn cn과 같은 결과(리뷰에서 확인).
export { cn } from "cn";
