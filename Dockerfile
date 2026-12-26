FROM ubuntu:24.04 AS builder

ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update \
    && apt-get install -y --no-install-recommends cmake g++ make ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /src
COPY . .
RUN cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DMASIE_BUILD_TESTS=OFF \
    && cmake --build build --config Release --parallel

FROM ubuntu:24.04 AS runtime

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 libstdc++6 ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --system --uid 10001 --home-dir /home/masie --create-home masie \
    && mkdir -p /data \
    && chown -R masie:masie /data

WORKDIR /app
COPY --from=builder /src/build/masie /usr/local/bin/masie
COPY app.py main.py ./
COPY masie_app ./masie_app
COPY tools ./tools
COPY web ./web

USER 10001:10001
EXPOSE 8765
VOLUME ["/data"]
HEALTHCHECK --interval=30s --timeout=4s --start-period=10s --retries=3 \
    CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8765/api/health', timeout=3).read()" || exit 1

CMD ["python3", "app.py", "--binary", "/usr/local/bin/masie", "--host", "0.0.0.0", "--port", "8765", "--data-dir", "/data"]
