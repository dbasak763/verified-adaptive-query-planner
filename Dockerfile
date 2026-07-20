FROM python:3.12-slim

WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY src ./src
RUN python -m pip install --no-cache-dir '.[production]' \
    && useradd --create-home --uid 10001 vaqp \
    && mkdir -p /data \
    && chown vaqp:vaqp /data

EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "from urllib.request import urlopen; urlopen('http://127.0.0.1:8080/healthz', timeout=2)"
USER vaqp
CMD ["vaqp", "--data-dir", "/data", "serve", "--host", "0.0.0.0", "--port", "8080"]
