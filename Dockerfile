FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Latest official Stockfish release (full NNUE network built in).
# Two CPU builds are fetched; start.sh picks the fastest one this server can run.
# If GitHub can't be reached, Debian's own stockfish package is used instead.
RUN set -e; mkdir -p /opt/sf; cd /opt/sf; \
    for a in avx2 sse41-popcnt; do \
      if curl -fsSL -o sf.tar "https://github.com/official-stockfish/Stockfish/releases/latest/download/stockfish-ubuntu-x86-64-$a.tar"; then \
        tar xf sf.tar; f=$(find . -type f -name "stockfish-ubuntu-x86-64-$a" | head -n 1); \
        if [ -n "$f" ]; then mv "$f" "/opt/sf/sf-$a"; chmod +x "/opt/sf/sf-$a"; fi; \
        rm -rf sf.tar stockfish; \
      fi; \
    done; \
    if [ ! -e /opt/sf/sf-avx2 ] && [ ! -e /opt/sf/sf-sse41-popcnt ]; then \
      apt-get update && apt-get install -y --no-install-recommends stockfish && rm -rf /var/lib/apt/lists/*; \
      ln -s /usr/games/stockfish /opt/sf/sf-apt; \
    fi

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN chmod +x start.sh

CMD ["./start.sh"]
