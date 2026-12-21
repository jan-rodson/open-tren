# Imagen del dashboard: se construye con Node y se sirve con nginx.
# No lleva variables VITE_*: la configuración se inyecta al arrancar
# (docker-entrypoint.d/40-envjs.sh), así que la misma imagen sirve en cualquier sitio.
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build

FROM nginx:1.30-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY docker-entrypoint.d/40-envjs.sh /docker-entrypoint.d/40-envjs.sh
RUN chmod +x /docker-entrypoint.d/40-envjs.sh
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
