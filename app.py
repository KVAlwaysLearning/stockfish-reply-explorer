"""Stockfish reply explorer - server.

Runs native Stockfish (full NNUE network) on the server and streams the
analysis to the page in static/index.html.

GET /api/analyse?fen=...&depth=16&lines=5&time=0.5   ->  Server-Sent Events
  (time = most seconds to think; 0 = until the depth is reached)
  hello  {name, threads, hash_mb}
  lines  {depth, lines:[{cp, mate, pv}, ...]}   after each finished depth;
         line 1 is the best move for the side to move, line 2 the second best...
  done   {}
  error  {msg}

One multi-line search (MultiPV) gives every line at once: pv[0] is a move for
the side to move, pv[1] the best answer to it. lines=1 is the fastest mode.
The newest request takes the engine, so moving on cancels the old search.
"""
import asyncio
import json
import math
import os
import shutil

import chess
import chess.engine
from fastapi import FastAPI, Query, Request
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

HERE = os.path.dirname(os.path.abspath(__file__))
STOCKFISH = os.environ.get("STOCKFISH_PATH") or shutil.which("stockfish") or "/usr/games/stockfish"
MAX_DEPTH = 30


def read(path):
    try:
        return open(path).read().strip()
    except OSError:
        return ""


def cpu_limit() -> int:
    """CPUs this container may really use (cgroup quota), not the host's count."""
    v2 = read("/sys/fs/cgroup/cpu.max").split()
    if len(v2) == 2 and v2[0] != "max":
        return max(1, math.ceil(int(v2[0]) / int(v2[1])))
    q, p = read("/sys/fs/cgroup/cpu/cpu.cfs_quota_us"), read("/sys/fs/cgroup/cpu/cpu.cfs_period_us")
    if q.lstrip("-").isdigit() and int(q) > 0 and p.isdigit():
        return max(1, math.ceil(int(q) / int(p)))
    try:
        return max(1, len(os.sched_getaffinity(0)))
    except AttributeError:
        return max(1, os.cpu_count() or 1)


def mem_limit_mb() -> int:
    for path in ("/sys/fs/cgroup/memory.max", "/sys/fs/cgroup/memory/memory.limit_in_bytes"):
        v = read(path)
        if v.isdigit() and int(v) < 1 << 50:
            return int(v) // (1024 * 1024)
    return 0


MEM_MB = mem_limit_mb()
THREADS = int(os.environ.get("THREADS") or min(cpu_limit(), 32))
HASH_MB = int(os.environ.get("HASH_MB") or 64)
if MEM_MB:   # leave room for the network (~120 MB) and Python (~150 MB)
    HASH_MB = max(16, min(HASH_MB, MEM_MB - 300))

app = FastAPI()
engine: chess.engine.UciProtocol | None = None
engine_name = "Stockfish"
engine_error = ""
lock = asyncio.Lock()
current: asyncio.Task | None = None


@app.on_event("startup")
async def start_engine():
    """Start Stockfish. If it won't start, keep the server up and say why."""
    global engine, engine_name, engine_error
    try:
        _, engine = await chess.engine.popen_uci(STOCKFISH)
        await engine.configure({"Threads": THREADS, "Hash": HASH_MB})
        engine_name = engine.id.get("name", engine_name)
    except Exception as e:  # noqa: BLE001
        engine, engine_error = None, f"Stockfish failed to start ({STOCKFISH}): {e}"
    print(engine_error or f"Started {engine_name} ({STOCKFISH}); threads={THREADS} hash={HASH_MB}MB mem={MEM_MB}MB",
          flush=True)


@app.on_event("shutdown")
async def stop_engine():
    if engine:
        await engine.quit()


def line_json(info):
    s = info.get("score")
    rel = s.relative if s else chess.engine.Cp(0)
    return {"cp": None if rel.is_mate() else rel.score(),
            "mate": rel.mate() if rel.is_mate() else None,
            "pv": [m.uci() for m in info.get("pv", [])]}


def sse(obj) -> str:
    return f"data: {json.dumps(obj)}\n\n"


@app.get("/api/analyse")
async def analyse(request: Request, fen: str = Query(...), depth: int = 16, lines: int = 1, time: float = 0):
    global current
    if engine is None:
        return StreamingResponse(iter([sse({"type": "error", "msg": engine_error or "No engine"})]),
                                 media_type="text/event-stream")
    try:
        board = chess.Board(fen)
    except ValueError:
        return StreamingResponse(iter([sse({"type": "error", "msg": "Invalid position"})]),
                                 media_type="text/event-stream")
    if not board.is_valid():
        return StreamingResponse(iter([sse({"type": "error", "msg": "This position is not legal"})]),
                                 media_type="text/event-stream")
    depth = max(1, min(depth, MAX_DEPTH))
    k = max(1, min(lines, board.legal_moves.count() or 1))
    # stop at the depth or the time limit, whichever comes first
    limit = chess.engine.Limit(depth=depth, time=min(time, 120) if time > 0 else None)

    out: asyncio.Queue = asyncio.Queue()

    async def run():
        async with lock:
            with await engine.analysis(board, limit, multipv=k) as an:
                last = 0
                async for info in an:
                    d = info.get("depth")
                    # a depth is finished when its last line arrives
                    if d and info.get("multipv", 1) == k and info.get("pv") and d > last:
                        last = d
                        out.put_nowait({"type": "lines", "depth": d,
                                        "lines": [line_json(i) for i in an.multipv if i.get("pv")]})
                out.put_nowait({"type": "lines", "depth": last or depth,
                                "lines": [line_json(i) for i in an.multipv if i.get("pv")], "final": True})
        out.put_nowait({"type": "done"})

    # the newest request wins: stop whatever the engine is doing
    if current and not current.done():
        current.cancel()
    task = asyncio.create_task(run())
    current = task

    async def events():
        yield sse({"type": "hello", "name": engine_name, "threads": THREADS, "hash_mb": HASH_MB})
        try:
            while True:
                if await request.is_disconnected():
                    break
                try:
                    msg = await asyncio.wait_for(out.get(), timeout=10)
                except asyncio.TimeoutError:
                    if task.done() and out.empty():
                        break
                    yield ": keep-alive\n\n"
                    continue
                yield sse(msg)
                if msg["type"] == "done":
                    break
        finally:
            task.cancel()

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.get("/api/health")
async def health():
    return {"ok": engine is not None, "engine": engine_name, "error": engine_error,
            "threads": THREADS, "cpu": cpu_limit(), "memory_mb": MEM_MB, "hash_mb": HASH_MB}


@app.get("/")
async def index():
    return FileResponse(os.path.join(HERE, "static", "index.html"))


app.mount("/static", StaticFiles(directory=os.path.join(HERE, "static")), name="static")
