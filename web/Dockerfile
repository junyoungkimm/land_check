# 화면 담당(Next 16) — output:"standalone" 멀티스테이지(이미지 축소).
FROM node:24-slim AS builder
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
# NEXT_PUBLIC_* 미설정 → 지도 OSM 폴백(데모). 상용 VWorld 타일은 build arg로.
RUN npm run build

FROM node:24-slim AS runner
WORKDIR /app
ENV NODE_ENV=production
ENV HOSTNAME=0.0.0.0
ENV PORT=3000
# standalone은 public/·static을 자동 복사하지 않음 → 수동 COPY 3줄 필수.
COPY --from=builder /app/public ./public
COPY --from=builder /app/.next/standalone ./
COPY --from=builder /app/.next/static ./.next/static
EXPOSE 3000
CMD ["node", "server.js"]
