#!/bin/sh
# Use the fastest Stockfish build that actually runs on this CPU.
for b in /opt/sf/sf-avx2 /opt/sf/sf-sse41-popcnt /opt/sf/sf-apt /usr/games/stockfish; do
  if [ -x "$b" ] && printf 'uci\nquit\n' | timeout 10 "$b" 2>/dev/null | grep -q uciok; then
    export STOCKFISH_PATH="$b"; break
  fi
done
echo "Using Stockfish: ${STOCKFISH_PATH:-not found}"
exec uvicorn app:app --host 0.0.0.0 --port "${PORT:-10000}"
