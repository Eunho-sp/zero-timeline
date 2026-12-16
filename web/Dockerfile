# 1) 정적 파일 빌드
FROM node:22-alpine AS build
WORKDIR /web
COPY package.json package-lock.json .npmrc ./
RUN npm ci
COPY . .
RUN npm run build

# 2) nginx 가 화면을 서비스하고 /api/ 를 API 컨테이너로 넘긴다
FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /web/out /usr/share/nginx/html
EXPOSE 80
