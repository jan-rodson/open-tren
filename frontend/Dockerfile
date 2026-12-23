# Imagen de la web: se construye con Node y se sirve con nginx, que también da paso a la API.
FROM node:26-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build

FROM nginx:1.31-alpine
# La plantilla necesita la dirección del DNS de la red de contenedores.
ENV NGINX_ENTRYPOINT_LOCAL_RESOLVERS=1
# Nombres de los servicios en compose.yaml. En Railway son <servicio>.railway.internal.
ENV REST_HOST=rest MCP_HOST=mcp
COPY nginx.conf /etc/nginx/templates/default.conf.template
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
