# ---- build stage ----
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json* ./
RUN npm ci || npm install
COPY . .
RUN npm run build

# ---- runtime stage ----
FROM nginx:1.27-alpine
# nginx's entrypoint runs envsubst on templates here at container start,
# rendering ${GATEWAY_UPSTREAM} into the active config.
COPY default.conf.template /etc/nginx/templates/default.conf.template
COPY --from=build /app/dist /usr/share/nginx/html
ENV GATEWAY_UPSTREAM=gateway:8080
EXPOSE 8080
