FROM caddy:2 AS proxy
FROM python:3.12-slim
COPY --from=proxy /usr/bin/caddy /usr/local/bin/caddy
RUN pip install --no-cache-dir 'pywebpush>=2,<3' tzdata
WORKDIR /app
COPY server.py index.html ./
COPY mobile/push.py mobile/sw.js mobile/icon.png mobile/manifest.webmanifest ./mobile/
COPY mobile/render/start.py mobile/render/Caddyfile ./mobile/render/
CMD ["python", "mobile/render/start.py"]
