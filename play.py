"""Player site: accounts, admin, games against Stockfish and live games between two players.

Accounts: username + password (PBKDF2), session cookie "sid". The admin account comes from the
ADMIN_USERNAME / ADMIN_PASSWORD environment variables and is (re)created at every start.

Games run on the server. Every move goes over a WebSocket (/ws/games/{id}); the server checks it,
runs the clocks, plays Stockfish's replies, ends the game and saves everything to the database.
"""
import asyncio
import hashlib
import hmac
import json
import os
import random
import re
import secrets
import time

import chess
import chess.engine
import chess.pgn
from fastapi import APIRouter, HTTPException, Request, Response, WebSocket, WebSocketDisconnect
from starlette.concurrency import run_in_threadpool

import coach
import narrator
import story
import db
from db import now_ms

router = APIRouter()
ENGINE = {"engine": None, "lock": None}       # filled in by app.py
SESSION_DAYS = 30
START_RATING = 1200
MAX_MIN = 180                                 # longest clock per side, minutes
LEVELS = {  # level: (Stockfish "Skill Level", depth limit, seconds limit)
    1: (0, 1, 0.05), 2: (2, 2, 0.1), 3: (5, 4, 0.2), 4: (8, 6, 0.3),
    5: (11, 8, 0.4), 6: (14, 10, 0.5), 7: (17, 14, 0.7), 8: (20, None, 1.0)}


# ---------------------------------------------------------------- passwords, sessions
def hash_pw(pw: str) -> str:
    salt = secrets.token_hex(16)
    h = hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), 120_000).hex()
    return f"pbkdf2$120000${salt}${h}"


def check_pw(pw: str, stored: str) -> bool:
    try:
        _, n, salt, h = stored.split("$")
        got = hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), int(n)).hex()
        return hmac.compare_digest(got, h)
    except (ValueError, AttributeError):
        return False


def new_id(n=8):
    return secrets.token_urlsafe(n).replace("-", "x").replace("_", "y")


def user_from_token(token):
    if not token:
        return None
    s = db.one("SELECT user_id, expires FROM sessions WHERE token = ?", (token,))
    if not s or s["expires"] < now_ms():
        return None
    u = db.one("SELECT * FROM users WHERE id = ?", (s["user_id"],))
    if not u or u["disabled"]:
        return None
    if not u["last_seen"] or now_ms() - u["last_seen"] > 60_000:
        db.x("UPDATE users SET last_seen = ? WHERE id = ?", (now_ms(), u["id"]))
    return u


async def current_user(request: Request):
    return await run_in_threadpool(user_from_token, request.cookies.get("sid"))


async def need_user(request: Request):
    u = await current_user(request)
    if not u:
        raise HTTPException(401, "Please log in")
    return u


async def need_admin(request: Request):
    u = await need_user(request)
    if u["role"] != "admin":
        raise HTTPException(403, "Admins only")
    return u


def public(u):
    return {"id": u["id"], "username": u["username"], "role": u["role"], "rating": u["rating"],
            "display_name": u.get("display_name"), "avatar_id": u.get("avatar_id"), "country": u.get("country")}


def set_cookie(request: Request, response: Response, token: str):
    https = request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https"
    response.set_cookie("sid", token, max_age=SESSION_DAYS * 86400, httponly=True, samesite="lax", secure=https)


def start_session(user_id):
    token = secrets.token_urlsafe(32)
    db.x("INSERT INTO sessions (token, user_id, created, expires) VALUES (?, ?, ?, ?)",
         (token, user_id, now_ms(), now_ms() + SESSION_DAYS * 86400_000))
    return token


def ensure_admin():
    name, pw = (os.environ.get("ADMIN_USERNAME") or "").strip(), os.environ.get("ADMIN_PASSWORD") or ""
    if not name or not pw:
        print("No ADMIN_USERNAME / ADMIN_PASSWORD set: there is no admin account.", flush=True)
        return
    u = db.one("SELECT id, pw FROM users WHERE uname_lc = ?", (name.lower(),))
    if u:
        new_pw = u["pw"] if check_pw(pw, u["pw"]) else hash_pw(pw)
        db.x("UPDATE users SET role = 'admin', disabled = 0, pw = ? WHERE id = ?", (new_pw, u["id"]))
    else:
        db.x("INSERT INTO users (id, username, uname_lc, pw, role, rating, created) VALUES (?, ?, ?, ?, 'admin', ?, ?)",
             (new_id(), name, name.lower(), hash_pw(pw), START_RATING, now_ms()))
    print(f"Admin account ready: {name}", flush=True)


# simple brute-force guard: 10 failed logins per IP per 10 minutes
FAILS: dict = {}


def too_many(ip):
    t = time.time()
    FAILS[ip] = [f for f in FAILS.get(ip, []) if t - f < 600]
    return len(FAILS[ip]) >= 10


NAME_RE = re.compile(r"^[A-Za-z0-9_-]{3,20}$")


@router.post("/api/auth/register")
async def register(request: Request, response: Response):
    body = await request.json()
    name, pw = str(body.get("username", "")).strip(), str(body.get("password", ""))
    if not NAME_RE.match(name):
        raise HTTPException(400, "Username: 3–20 letters, numbers, _ or -")
    if len(pw) < 6:
        raise HTTPException(400, "Password: at least 6 characters")

    def make():
        if db.one("SELECT 1 AS x FROM users WHERE uname_lc = ?", (name.lower(),)):
            return None
        uid = new_id()
        db.x("INSERT INTO users (id, username, uname_lc, pw, role, rating, created, last_seen) "
             "VALUES (?, ?, ?, ?, 'user', ?, ?, ?)", (uid, name, name.lower(), hash_pw(pw), START_RATING, now_ms(), now_ms()))
        return uid
    uid = await run_in_threadpool(make)
    if not uid:
        raise HTTPException(409, "That username is taken")
    set_cookie(request, response, await run_in_threadpool(start_session, uid))
    return {"user": public(await run_in_threadpool(db.one, "SELECT * FROM users WHERE id = ?", (uid,)))}


@router.post("/api/auth/login")
async def login(request: Request, response: Response):
    ip = request.headers.get("x-forwarded-for", request.client.host if request.client else "?").split(",")[0]
    if too_many(ip):
        raise HTTPException(429, "Too many tries. Wait 10 minutes.")
    body = await request.json()
    name, pw = str(body.get("username", "")).strip(), str(body.get("password", ""))
    u = await run_in_threadpool(db.one, "SELECT * FROM users WHERE uname_lc = ?", (name.lower(),))
    ok = u is not None and await run_in_threadpool(check_pw, pw, u["pw"])
    if not ok:
        FAILS[ip].append(time.time())
        raise HTTPException(401, "Wrong username or password")
    if u["disabled"]:
        raise HTTPException(403, "This account is disabled")
    set_cookie(request, response, await run_in_threadpool(start_session, u["id"]))
    return {"user": public(u)}


@router.post("/api/auth/logout")
async def logout(request: Request, response: Response):
    tok = request.cookies.get("sid")
    if tok:
        await run_in_threadpool(db.x, "DELETE FROM sessions WHERE token = ?", (tok,))
    response.delete_cookie("sid")
    return {"ok": True}


@router.get("/api/me")
async def me(request: Request):
    u = await current_user(request)
    return {"user": public(u) if u else None}


# ---------------------------------------------------------------- games: data
def tc_text(g):
    if not g["timed"]:
        return "Untimed"
    w = f"{g['w_ms'] / 60000:g}+{g['w_inc'] // 1000}"
    b = f"{g['b_ms'] / 60000:g}+{g['b_inc'] // 1000}"
    return w if w == b else f"White {w} · Black {b}"


def names_for(ids):
    ids = [i for i in set(ids) if i]
    if not ids:
        return {}
    marks = ",".join("?" * len(ids))
    return {r["id"]: r for r in db.q(f"SELECT id, username, rating, display_name, avatar_id, country FROM users "
                                     f"WHERE id IN ({marks})", tuple(ids))}


def player(g, color, names):
    uid = g[f"{color}_id"]
    if g["mode"] == "engine" and not uid:
        return {"id": None, "name": f"Stockfish level {g['engine_level']}", "engine": True}
    if not uid:
        return None
    u = names.get(uid)
    return {"id": uid, "name": u["username"] if u else "(deleted user)", "rating": u["rating"] if u else None,
            "display_name": u["display_name"] if u else None, "avatar_id": u["avatar_id"] if u else None,
            "country": u["country"] if u else None,
            "rating_before": g[f"{color[0]}_rating"], "delta": g[f"{color[0]}_delta"]}


def board_of(g):
    b = chess.Board(g.get("start_fen") or chess.STARTING_FEN)
    for m in (g["moves"] or "").split():
        b.push_uci(m)
    return b


def view(g, names=None):
    names = names if names is not None else names_for([g["white_id"], g["black_id"]])
    b = board_of(g)
    sans, tmp = [], chess.Board(g.get("start_fen") or chess.STARTING_FEN)
    for m in b.move_stack:
        sans.append(tmp.san(m))
        tmp.push(m)
    return {
        "id": g["id"], "mode": g["mode"], "status": g["status"], "result": g["result"], "reason": g["reason"],
        "white": player(g, "white", names), "black": player(g, "black", names), "creator_id": g["creator_id"],
        "creator_color": g["creator_color"], "level": g["engine_level"], "learn": bool(g["learn"]),
        "timed": bool(g["timed"]), "tc": tc_text(g), "w_ms": g["w_ms"], "b_ms": g["b_ms"], "w_inc": g["w_inc"],
        "b_inc": g["b_inc"], "w_left": g["w_left"], "b_left": g["b_left"], "turn_at": g["turn_at"],
        "moves": (g["moves"] or "").split(), "san": sans, "fen": b.fen(), "takebacks": g["takebacks"],
        "created": g["created"], "started": g["started"], "ended": g["ended"], "server_now": now_ms(),
        "coach": json.loads(g.get("coach") or "{}"), "start_fen": g.get("start_fen"), "edited": bool(g.get("edited")), "opening": (lambda o: {"eco": o[0], "name": o[1]} if o else None)(coach.opening_of(b)),
    }


SAVE_COLS = ["status", "result", "reason", "white_id", "black_id", "learn", "w_left", "b_left", "turn_at",
             "moves", "w_rating", "b_rating", "w_delta", "b_delta", "takebacks", "started", "ended", "coach",
             "start_fen", "edited"]


def save(g):
    db.x("UPDATE games SET " + ", ".join(f"{c} = ?" for c in SAVE_COLS) + " WHERE id = ?",
         tuple(g[c] for c in SAVE_COLS) + (g["id"],))


def apply_ratings(g):
    """Elo update for finished games between two people."""
    if g["mode"] != "friend" or g["result"] not in ("1-0", "0-1", "1/2-1/2"):
        return
    w = db.one("SELECT id, rating FROM users WHERE id = ?", (g["white_id"],))
    b = db.one("SELECT id, rating FROM users WHERE id = ?", (g["black_id"],))
    if not w or not b:
        return
    sw = {"1-0": 1.0, "0-1": 0.0}.get(g["result"], 0.5)
    ew = 1 / (1 + 10 ** ((b["rating"] - w["rating"]) / 400))
    dw = round(32 * (sw - ew))
    g.update(w_rating=w["rating"], b_rating=b["rating"], w_delta=dw, b_delta=-dw)
    db.x("UPDATE users SET rating = rating + ? WHERE id = ?", (dw, w["id"]))
    db.x("UPDATE users SET rating = rating + ? WHERE id = ?", (-dw, b["id"]))


# ---------------------------------------------------------------- games: live state on the server
class Live:
    def __init__(self, g):
        self.g = g
        self.lock = asyncio.Lock()
        self.socks: dict = {}          # websocket -> user id
        self.timer: asyncio.Task | None = None
        self.engine_task: asyncio.Task | None = None
        self.draw_offer: str | None = None   # "white" / "black"
        self.roles: dict = {}          # websocket -> role
        self.tasks: set = set()        # coach reviews in flight
        self.cache: dict = {}          # fen -> Stockfish MultiPV analysis (shared by coach, engine notes, suggestions)
        self.away: dict = {}           # colour -> time (ms) when that player's 1-minute disconnect timer ends
        self.away_tasks: dict = {}     # colour -> task that ends the game when the timer runs out
        self.coach_off = False         # a learner switched coach notes off: don't build them

    def board(self):
        return board_of(self.g)

    def color_of(self, uid):
        if uid and uid == self.g["white_id"]:
            return "white"
        if uid and uid == self.g["black_id"]:
            return "black"
        return None


LIVE: dict = {}


async def live_game(gid) -> Live | None:
    if gid in LIVE:
        return LIVE[gid]
    g = await run_in_threadpool(db.one, "SELECT * FROM games WHERE id = ?", (gid,))
    if not g:
        return None
    lv = LIVE.setdefault(gid, Live(g))
    if g["status"] == "active":
        arm_timer(lv)
        maybe_engine(lv)
    return lv


def clock_running(g):
    return g["timed"] and g["status"] == "active" and len((g["moves"] or "").split()) >= 2


def side_to_move(g):
    first = "black" if (g.get("start_fen") or "").split(" ")[1:2] == ["b"] else "white"
    if len((g["moves"] or "").split()) % 2 == 0:
        return first
    return "black" if first == "white" else "white"


async def broadcast(lv: Live, extra=None):
    names = await run_in_threadpool(names_for, [lv.g["white_id"], lv.g["black_id"]])
    state = view(lv.g, names)
    state["draw_offer"] = lv.draw_offer
    state["online"] = sorted({c for c in (lv.color_of(u) for u in lv.socks.values()) if c})
    state["away"] = dict(lv.away)
    msg = {"t": "state", "game": state}
    if extra:
        msg.update(extra)
    for ws in list(lv.socks):
        try:
            await ws.send_json(msg)
        except Exception:   # noqa: BLE001
            lv.socks.pop(ws, None)


async def finish(lv: Live, result, reason):
    g = lv.g
    if g["status"] != "active" and reason not in ("aborted", "closed"):
        return
    g.update(status="aborted" if reason in ("aborted", "closed") else "finished", result=result, reason=reason, ended=now_ms())
    lv.draw_offer = None
    if lv.timer and lv.timer is not asyncio.current_task():
        lv.timer.cancel()
    if lv.engine_task and lv.engine_task is not asyncio.current_task():
        lv.engine_task.cancel()
    for c, task in list(lv.away_tasks.items()):
        if task is not asyncio.current_task():
            task.cancel()
    lv.away_tasks.clear()
    lv.away.clear()
    await run_in_threadpool(apply_ratings, g)
    await run_in_threadpool(save, g)
    await broadcast(lv)


AWAY_MS = int(float(os.environ.get("DISCONNECT_SECONDS", "60")) * 1000)


def both_moved(g):
    """Both players have made their first move (from then on an abort counts as a loss)."""
    return len((g["moves"] or "").split()) >= 2


async def close_game(lv: Live, color, why="aborted"):
    """A player closes or aborts the game (caller holds lv.lock).
    Engine games: closed at any time, never counted in statistics.
    Games between people: before both players have moved it's a plain abort (no statistics, no rating);
    after that it counts as a loss for the player who aborted, with the usual rating change."""
    g = lv.g
    if g["status"] not in ("active", "waiting"):
        return False
    if g["mode"] == "engine":
        g["status"] = "active"
        await finish(lv, None, "closed")
    elif g["status"] == "waiting" or not both_moved(g):
        g["status"] = "active"
        await finish(lv, None, "aborted")
    else:
        await finish(lv, "0-1" if color == "white" else "1-0", f"{color} {why}")
    return True


def connected_colors(lv: Live):
    return {c for c in (lv.color_of(u) for u in lv.socks.values()) if c}


def check_presence(lv: Live):
    """Start a 1-minute timer for each player of a live game between people who has no open connection;
    stop it when they come back. When it runs out, that player has aborted the game."""
    g = lv.g
    if g["mode"] != "friend" or g["status"] != "active":
        return False
    here, changed = connected_colors(lv), False
    for color in ("white", "black"):
        if color in here and color in lv.away:
            lv.away.pop(color, None)
            t = lv.away_tasks.pop(color, None)
            if t:
                t.cancel()
            changed = True
        elif color not in here and color not in lv.away:
            deadline = now_ms() + AWAY_MS
            lv.away[color] = deadline

            async def expire(color=color, deadline=deadline):
                await asyncio.sleep(AWAY_MS / 1000 + 0.05)
                async with lv.lock:
                    if lv.away.get(color) == deadline and lv.g["status"] == "active":
                        lv.away_tasks.pop(color, None)
                        await close_game(lv, color, "left the game")
            lv.away_tasks[color] = asyncio.create_task(expire())
            changed = True
    return changed


def flag_result(g, loser):
    """Time ran out: a loss, unless the other side can't possibly mate (then a draw)."""
    b = board_of(g)
    winner = chess.WHITE if loser == "black" else chess.BLACK
    if b.has_insufficient_material(winner):
        return "1/2-1/2", "timeout vs insufficient material"
    return ("1-0" if loser == "black" else "0-1"), "timeout"


def arm_timer(lv: Live):
    if lv.timer:
        lv.timer.cancel()
        lv.timer = None
    g = lv.g
    if not clock_running(g):
        return
    side = side_to_move(g)
    left = g[f"{side[0]}_left"] - (now_ms() - g["turn_at"])

    async def wait():
        await asyncio.sleep(max(0, left) / 1000 + 0.05)
        async with lv.lock:
            if lv.g["status"] == "active" and side_to_move(lv.g) == side and clock_running(lv.g):
                if lv.g[f"{side[0]}_left"] - (now_ms() - lv.g["turn_at"]) <= 0:
                    lv.g[f"{side[0]}_left"] = 0
                    await finish(lv, *flag_result(lv.g, side))
    lv.timer = asyncio.create_task(wait())


async def push_move(lv: Live, move: chess.Move):
    """Play a legal move: run the clock, end the game if it's over. Caller holds lv.lock."""
    g = lv.g
    side = side_to_move(g)
    t = now_ms()
    if clock_running(g):
        left = g[f"{side[0]}_left"] - (t - g["turn_at"])
        if left <= 0:
            g[f"{side[0]}_left"] = 0
            await finish(lv, *flag_result(g, side))
            return False
        g[f"{side[0]}_left"] = left + g[f"{side[0]}_inc"]
    g["moves"] = ((g["moves"] or "") + " " + move.uci()).strip()
    g["turn_at"] = t
    lv.draw_offer = None if lv.draw_offer == ("black" if side == "white" else "white") else lv.draw_offer
    b = lv.board()
    out = b.outcome(claim_draw=True)
    if out:
        reason = {chess.Termination.CHECKMATE: "checkmate", chess.Termination.STALEMATE: "stalemate",
                  chess.Termination.INSUFFICIENT_MATERIAL: "insufficient material",
                  chess.Termination.FIFTY_MOVES: "50-move rule", chess.Termination.SEVENTYFIVE_MOVES: "75-move rule",
                  chess.Termination.THREEFOLD_REPETITION: "threefold repetition",
                  chess.Termination.FIVEFOLD_REPETITION: "fivefold repetition"}.get(out.termination, "game over")
        await finish(lv, out.result(), reason)
        return True
    await run_in_threadpool(save, g)
    arm_timer(lv)
    return True


async def engine_move(board: chess.Board, level: int, max_s: float | None = None) -> chess.Move | None:
    eng = ENGINE["engine"]
    if eng is None:
        legal = list(board.legal_moves)
        return random.choice(legal) if legal else None
    skill, depth, secs = LEVELS.get(level, LEVELS[4])
    if max_s:
        secs = max(0.03, min(secs, max_s))
    async with ENGINE["lock"]:
        await eng.configure({"Skill Level": skill})
        try:
            r = await eng.play(board, chess.engine.Limit(depth=depth, time=secs))
        finally:
            await eng.configure({"Skill Level": 20})
    return r.move


COACH_SECS = float(os.environ.get("COACH_SECS", "0.5"))


async def engine_analyse(board: chess.Board, lines: int, secs: float):
    eng = ENGINE["engine"]
    if eng is None:
        return None
    async with ENGINE["lock"]:
        await eng.configure({"Skill Level": 20})
        return await eng.analyse(board, chess.engine.Limit(time=secs, depth=22), multipv=lines)


EVALS: dict = {}          # fen -> (centipawns for White, mate in N for White or None)


async def quick_eval(board: chess.Board):
    """A fast evaluation for the win-chance bar, from White's side."""
    key = board.fen()
    if key in EVALS:
        return EVALS[key]
    if board.is_checkmate():
        r = (-100000 if board.turn == chess.WHITE else 100000, 0)
    elif board.is_game_over(claim_draw=True):
        r = (0, None)
    else:
        eng = ENGINE["engine"]
        if eng is None:
            return None
        async with ENGINE["lock"]:
            await eng.configure({"Skill Level": 20})
            info = await eng.analyse(board, chess.engine.Limit(time=0.12, depth=14))
        sc = info["score"].white()
        r = (sc.score(mate_score=100000), sc.mate())
    if len(EVALS) > 5000:
        EVALS.clear()
    EVALS[key] = r
    return r


async def send_evals(lv: Live, ws, uid, plies):
    g = lv.g
    if g["mode"] == "friend" and g["status"] == "active" and lv.color_of(uid):
        return await ws.send_json({"t": "evals", "hidden": True})
    moves = (g["moves"] or "").split()
    out = []
    for p in plies[:6]:
        if not isinstance(p, int) or p < 0 or p > len(moves):
            continue
        b = chess.Board(g.get("start_fen") or chess.STARTING_FEN)
        for m in moves[:p]:
            b.push_uci(m)
        try:
            r = await quick_eval(b)
        except Exception as e:  # noqa: BLE001
            print("Eval failed:", repr(e), flush=True)
            r = None
        if r:
            out.append([p, b.fen(), r[0], r[1], moves[p - 1] if p else ""])
    await ws.send_json({"t": "evals", "list": out})


async def analysis3(lv: Live, board: chess.Board, secs=None):
    key = board.fen()
    if key in lv.cache:
        return lv.cache[key]
    infos = await engine_analyse(board, 3, secs or COACH_SECS)
    if infos:
        if len(lv.cache) > 40:
            lv.cache.clear()
        lv.cache[key] = infos
    return infos


def tell(fn, r, *args):
    """Add the story version of the coach's notes; keep the plain notes if anything goes wrong."""
    try:
        fn(r, *args)
    except Exception as e:  # noqa: BLE001
        print("Story failed:", repr(e), flush=True)


async def store_coach(lv: Live, ply: int, prefix, r):
    async with lv.lock:
        if (lv.g["moves"] or "").split()[:ply] != prefix:
            return False               # taken back or position edited meanwhile
        c = json.loads(lv.g.get("coach") or "{}")
        c[str(ply)] = r
        lv.g["coach"] = json.dumps(c)
        await run_in_threadpool(save, lv.g)
    await broadcast(lv)
    return True


def start_engine_note(lv: Live, before: chess.Board, move: chess.Move):
    """Explain Stockfish's move to the learner: its purpose, threats and plan."""
    ply = len(before.move_stack) + 1
    prefix = [m.uci() for m in before.move_stack] + [move.uci()]

    async def go():
        try:
            after = before.copy()
            after.push(move)
            if after.is_game_over():
                return
            infos = await analysis3(lv, after)
            nb = coach.flipped(after) if not after.is_check() else None
            threat = (await engine_analyse(nb, 1, COACH_SECS * 0.6))[0] if nb is not None and ENGINE["engine"] else None
            r = await run_in_threadpool(coach.explain_engine, before, move, infos, threat)
            await run_in_threadpool(tell, story.engine_story, r, before, move, after, infos, threat)
        except asyncio.CancelledError:
            raise
        except Exception as e:  # noqa: BLE001
            print("Engine note failed:", repr(e), flush=True)
            return
        await narrator.polish(r)          # AI wording when a free key is set (a few seconds at most)
        await store_coach(lv, ply, prefix, r)
    t = asyncio.create_task(go())
    lv.tasks.add(t)
    t.add_done_callback(lv.tasks.discard)


def start_review(lv: Live, before: chess.Board, move: chess.Move):
    """Coach a learner's move in the background; the result goes to the page and into the game record."""
    ply = len(before.move_stack) + 1
    prefix = [m.uci() for m in before.move_stack] + [move.uci()]

    async def go():
        try:
            after = before.copy()
            after.push(move)
            ib = ia = None
            if not after.is_checkmate():
                ib = await analysis3(lv, before)
                if not ib:
                    return
                ia = {} if after.is_game_over() else (await engine_analyse(after, 1, COACH_SECS * 0.7))[0]
                if not ia:
                    ia = {"score": chess.engine.PovScore(chess.engine.Cp(0), chess.WHITE), "pv": []}
            r = await run_in_threadpool(coach.review_move, before, move, ib, ia)
            await run_in_threadpool(tell, story.review_story, r, before, move, after, ib, ia)
        except asyncio.CancelledError:
            raise
        except Exception as e:  # noqa: BLE001
            print("Coach failed:", repr(e), flush=True)
            return
        await narrator.polish(r)          # AI wording when a free key is set (a few seconds at most)
        await store_coach(lv, ply, prefix, r)
    t = asyncio.create_task(go())
    lv.tasks.add(t)
    t.add_done_callback(lv.tasks.discard)


def maybe_engine(lv: Live):
    """If it's Stockfish's turn in an engine game, start its move."""
    g = lv.g
    if g["mode"] != "engine" or g["status"] != "active":
        return
    side = side_to_move(g)
    if g[f"{side}_id"]:                       # the person's turn
        return
    if lv.engine_task and not lv.engine_task.done():
        return

    async def go():
        await asyncio.sleep(0.25)             # a short pause feels more natural
        plies = len((lv.g["moves"] or "").split())
        b = lv.board()
        max_s = None
        if clock_running(lv.g):
            max_s = lv.g[f"{side[0]}_left"] / 1000 / 30
        try:
            mv = await engine_move(b, lv.g["engine_level"] or 4, max_s)
        except asyncio.CancelledError:
            raise
        except Exception as e:  # noqa: BLE001  - engine trouble: never leave the game stuck
            print("Engine move failed:", e, flush=True)
            legal = list(b.legal_moves)
            mv = random.choice(legal) if legal else None
        async with lv.lock:
            # the person may have taken back or resigned meanwhile
            if lv.g["status"] != "active" or len((lv.g["moves"] or "").split()) != plies or not mv:
                return
            await push_move(lv, mv)
        await broadcast(lv)
        if lv.g["learn"] and lv.g["status"] == "active" and not lv.coach_off:
            start_engine_note(lv, b, mv)
    lv.engine_task = asyncio.create_task(go())


# ---------------------------------------------------------------- games: HTTP
def parse_tc(body):
    timed = bool(body.get("timed"))
    if not timed:
        return 0, None, None, None, None

    def mins(k, d):
        try:
            v = float(body.get(k, d))
        except (TypeError, ValueError):
            v = d
        return v
    w_min, b_min = mins("w_min", 5), mins("b_min", mins("w_min", 5))
    w_inc, b_inc = mins("w_inc", 0), mins("b_inc", mins("w_inc", 0))
    if not (0.25 <= w_min <= MAX_MIN and 0.25 <= b_min <= MAX_MIN):
        raise HTTPException(400, f"Clock: between 0.25 and {MAX_MIN} minutes per side")
    if not (0 <= w_inc <= 180 and 0 <= b_inc <= 180):
        raise HTTPException(400, "Increment: 0 to 180 seconds")
    return 1, int(w_min * 60000), int(b_min * 60000), int(w_inc * 1000), int(b_inc * 1000)


@router.post("/api/games")
async def create_game(request: Request):
    u = await need_user(request)
    body = await request.json()
    mode = body.get("mode")
    if mode not in ("engine", "friend"):
        raise HTTPException(400, "mode must be engine or friend")
    color = body.get("color", "random")
    if color not in ("white", "black"):
        color = random.choice(["white", "black"])
    timed, w_ms, b_ms, w_inc, b_inc = parse_tc(body)
    level = max(1, min(8, int(body.get("level") or 3)))
    g = {"id": new_id(), "mode": mode, "creator_id": u["id"], "creator_color": color,
         "white_id": u["id"] if color == "white" else None, "black_id": u["id"] if color == "black" else None,
         "engine_level": level if mode == "engine" else None, "learn": 1 if (mode == "engine" and body.get("learn")) else 0,
         "timed": timed, "w_ms": w_ms, "b_ms": b_ms, "w_inc": w_inc, "b_inc": b_inc, "w_left": w_ms, "b_left": b_ms,
         "turn_at": now_ms(), "moves": "", "status": "active" if mode == "engine" else "waiting",
         "created": now_ms(), "started": now_ms() if mode == "engine" else None, "coach": None,
         "start_fen": None, "edited": 0}
    cols = list(g)
    await run_in_threadpool(db.x, f"INSERT INTO games ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
                            tuple(g[c] for c in cols))
    return {"id": g["id"]}


async def game_row(gid):
    if gid in LIVE:
        return LIVE[gid].g
    return await run_in_threadpool(db.one, "SELECT * FROM games WHERE id = ?", (gid,))


@router.get("/api/games/{gid}")
async def get_game(gid: str, request: Request):
    await need_user(request)
    g = await game_row(gid)
    if not g:
        raise HTTPException(404, "No such game")
    v = await run_in_threadpool(view, g)
    v["draw_offer"] = LIVE[gid].draw_offer if gid in LIVE else None
    return v


@router.post("/api/games/{gid}/join")
async def join_game(gid: str, request: Request):
    u = await need_user(request)
    lv = await live_game(gid)
    if not lv:
        raise HTTPException(404, "No such game")
    async with lv.lock:
        g = lv.g
        if lv.color_of(u["id"]):
            return {"ok": True}
        if g["status"] != "waiting" or g["mode"] != "friend":
            raise HTTPException(409, "This game already has two players")
        g["white_id" if not g["white_id"] else "black_id"] = u["id"]
        g.update(status="active", started=now_ms(), turn_at=now_ms())
        await run_in_threadpool(save, g)
        check_presence(lv)
    await broadcast(lv)
    return {"ok": True}


@router.post("/api/games/{gid}/close")
async def close_game_api(gid: str, request: Request):
    """Close a game from the games list (same rules as the Abort / Close button in the game)."""
    u = await need_user(request)
    lv = await live_game(gid)
    if not lv:
        raise HTTPException(404, "No such game")
    color = lv.color_of(u["id"]) or ("white" if lv.g["creator_id"] == u["id"] and lv.g["status"] == "waiting" else None)
    if not color:
        raise HTTPException(403, "Not your game")
    async with lv.lock:
        ok = await close_game(lv, color)
    return {"ok": ok, "status": lv.g["status"], "reason": lv.g["reason"]}


@router.post("/api/my/close-engine-games")
async def close_engine_games(request: Request):
    """Close every unfinished game against the computer (never affects statistics)."""
    u = await need_user(request)
    rows = await run_in_threadpool(db.q, "SELECT id FROM games WHERE mode = 'engine' AND status = 'active' AND (white_id = ? OR black_id = ?)",
                                   (u["id"], u["id"]))
    n = 0
    for r in rows:
        lv = await live_game(r["id"])
        if lv:
            async with lv.lock:
                n += 1 if await close_game(lv, lv.color_of(u["id"])) else 0
    return {"closed": n}


IDLE_DAYS = float(os.environ.get("IDLE_DAYS", "7"))


async def close_idle_games():
    """Close games nobody has moved in for IDLE_DAYS: engine games are closed, games still waiting for a
    friend are aborted, and in games between people the player whose turn it is has left the game."""
    cutoff = now_ms() - int(IDLE_DAYS * 86400000)
    rows = await run_in_threadpool(db.q, "SELECT id FROM games WHERE status IN ('active', 'waiting') AND COALESCE(turn_at, created) < ?",
                                   (cutoff,))
    n = 0
    for r in rows:
        lv = await live_game(r["id"])
        if not lv:
            continue
        async with lv.lock:
            g = lv.g
            if (g["turn_at"] or g["created"]) >= cutoff or connected_colors(lv):
                continue
            n += 1 if await close_game(lv, side_to_move(g), "left the game") else 0
        LIVE.pop(r["id"], None)
    return n


async def idle_loop():
    while True:
        try:
            n = await close_idle_games()
            if n:
                print(f"Closed {n} idle game(s)", flush=True)
        except Exception as e:  # noqa: BLE001
            print("Idle clean-up failed:", repr(e), flush=True)
        await asyncio.sleep(3600)


@router.get("/api/games/{gid}/pgn")
async def game_pgn(gid: str, request: Request):
    await need_user(request)
    g = await game_row(gid)
    if not g:
        raise HTTPException(404, "No such game")
    v = await run_in_threadpool(view, g)
    game = chess.pgn.Game.from_board(board_of(g))
    game.headers.update({"Event": "Stockfish engine game" if g["mode"] == "engine" else "Friendly game",
                         "Site": str(request.base_url).rstrip("/") + "/g/" + gid,
                         "Date": time.strftime("%Y.%m.%d", time.gmtime(g["created"] / 1000)),
                         "White": (v["white"] or {}).get("name", "?"), "Black": (v["black"] or {}).get("name", "?"),
                         "Result": g["result"] or "*", "TimeControl": v["tc"]})
    if g["reason"]:
        game.headers["Termination"] = g["reason"]
    return Response(str(game) + "\n", media_type="application/x-chess-pgn",
                    headers={"Content-Disposition": f'attachment; filename="game-{gid}.pgn"'})


# ---------------------------------------------------------------- games: live socket
@router.websocket("/ws/games/{gid}")
async def game_socket(ws: WebSocket, gid: str):
    u = await run_in_threadpool(user_from_token, ws.cookies.get("sid"))
    await ws.accept()
    if not u:
        await ws.send_json({"t": "error", "msg": "Please log in"})
        await ws.close()
        return
    lv = await live_game(gid)
    if not lv:
        await ws.send_json({"t": "error", "msg": "No such game"})
        await ws.close()
        return
    lv.socks[ws] = u["id"]
    lv.roles[ws] = u["role"]
    if lv.color_of(u["id"]):
        check_presence(lv)
    if lv.g["mode"] == "friend" and (lv.color_of(u["id"]) or u["role"] == "admin"):
        await ws.send_json({"t": "chat_history", "msgs": await run_in_threadpool(chat_history, lv.g["id"])})
    await broadcast(lv)
    try:
        while True:
            msg = await ws.receive_json()
            await handle(lv, ws, u, msg)
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        lv.socks.pop(ws, None)
        lv.roles.pop(ws, None)
        if lv.color_of(u["id"]):
            check_presence(lv)
        if lv.socks:
            await broadcast(lv)


async def handle(lv: Live, ws: WebSocket, u, msg):
    t = msg.get("t")
    me_color = lv.color_of(u["id"])
    say = lambda text: ws.send_json({"t": "error", "msg": text})   # noqa: E731
    if t == "ping":
        await ws.send_json({"t": "pong", "server_now": now_ms()})
        return
    if t == "eval":
        plies = msg.get("plies")
        if isinstance(plies, list):
            await send_evals(lv, ws, u["id"], plies)
        return
    if t == "coach":                     # coach notes on/off (a learner's choice; watchers are ignored)
        if me_color:
            lv.coach_off = not msg.get("on", True)
            if lv.coach_off:
                for tk in list(lv.tasks):
                    tk.cancel()
        return
    if not me_color:
        await say("You are watching this game")
        return
    g = lv.g
    if t in ("chat", "rtc"):
        if g["mode"] != "friend":
            return await say("Chat is for games between two players")
        if t == "rtc":
            data = msg.get("data")
            if not isinstance(data, dict) or len(json.dumps(data)) > 40_000:
                return
            for w, uid in list(lv.socks.items()):
                if uid != u["id"] and lv.color_of(uid):
                    try:
                        await w.send_json({"t": "rtc", "from": me_color, "data": data})
                    except Exception:  # noqa: BLE001
                        pass
            return
        err = await post_chat(lv, u, msg)
        if err:
            await say(err)
        return
    other = "black" if me_color == "white" else "white"
    if t == "hint":
        if g["mode"] != "engine" or not g["learn"] or g["status"] != "active" or side_to_move(g) != me_color:
            await say("Hints are for learn mode, on your turn")
            return
        b = lv.board()
        mv = await engine_move(b, 8, 0.4)
        if mv:
            await ws.send_json({"t": "hint", "uci": mv.uci(), "san": b.san(mv), "ply": len(b.move_stack)})
        return
    if t == "suggest":
        if g["mode"] != "engine" or not g["learn"] or g["status"] != "active" or side_to_move(g) != me_color:
            return await say("Ask the coach in learn mode, on your turn")
        b = lv.board()
        infos = await analysis3(lv, b, COACH_SECS * 1.4)
        if not infos:
            return await say("The engine isn't available right now")
        r = await run_in_threadpool(coach.suggest, b, infos)
        await run_in_threadpool(tell, story.suggest_story, r, b, infos)
        await narrator.polish(r)
        await ws.send_json({"t": "suggest", "data": r})
        return
    async with lv.lock:
        if t == "setup":
            if g["mode"] != "engine" or g["status"] != "active":
                return await say("You can edit the board in games against the computer")
            try:
                nb = chess.Board(str(msg.get("fen", "")))
            except ValueError:
                return await say("That position can't be read")
            nb.clean_castling_rights()
            if not nb.is_valid():
                st = nb.status()
                S = chess.Status
                why = ("each side needs exactly one king" if st & (S.MISSING_KING | S.TOO_MANY_KINGS | S.EMPTY_BOARD)
                       else "pawns can't stand on the first or last rank" if st & S.PAWNS_ON_BACKRANK
                       else "the side that is not to move can't be in check" if st & S.OPPOSITE_CHECK
                       else "that check is impossible" if st & S.IMPOSSIBLE_CHECK
                       else "too many pieces" if st & S.TOO_MUCH_MATERIAL
                       else "the position is not legal")
                return await say(f"Can't use that position: {why}")
            if nb.is_game_over():
                return await say("That position is already finished (checkmate or stalemate)")
            if lv.engine_task and not lv.engine_task.done():
                lv.engine_task.cancel()
            for tk in list(lv.tasks):
                tk.cancel()
            g.update(start_fen=nb.fen(), moves="", coach=None, edited=1, w_left=g["w_ms"], b_left=g["b_ms"], turn_at=now_ms())
            lv.draw_offer = None
            lv.cache.clear()
            await run_in_threadpool(save, g)
            arm_timer(lv)
        elif t == "move":
            if g["status"] != "active":
                return await say("The game is not running")
            if side_to_move(g) != me_color:
                return await say("Not your turn")
            try:
                mv = chess.Move.from_uci(str(msg.get("uci", "")))
            except ValueError:
                return await say("Bad move")
            b = lv.board()
            if mv not in b.legal_moves:
                return await say("Illegal move")
            await push_move(lv, mv)
            if g["mode"] == "engine" and g["learn"] and not lv.coach_off:
                start_review(lv, b, mv)
        elif t == "resign":
            if g["status"] != "active":
                return
            await finish(lv, "0-1" if me_color == "white" else "1-0", f"{me_color} resigned")
            return
        elif t == "abort":
            await close_game(lv, me_color)
            return
        elif t == "draw_offer":
            if g["status"] != "active" or g["mode"] != "friend":
                return
            if lv.draw_offer == other:
                await finish(lv, "1/2-1/2", "draw agreed")
                return
            lv.draw_offer = me_color
        elif t == "draw_accept":
            if g["status"] == "active" and lv.draw_offer == other:
                await finish(lv, "1/2-1/2", "draw agreed")
                return
        elif t == "draw_decline":
            if lv.draw_offer == other:
                lv.draw_offer = None
        elif t == "learn":
            if g["mode"] == "engine":
                g["learn"] = 1 if msg.get("on") else 0
                await run_in_threadpool(save, g)
        elif t == "takeback":
            if g["mode"] != "engine" or not g["learn"] or g["status"] != "active":
                return await say("Take back works in learn mode")
            moves = (g["moves"] or "").split()
            n = 1 if side_to_move(g) != me_color else 2      # engine still thinking: undo just yours
            if len(moves) < n or (n == 2 and len(moves) < 2):
                return await say("Nothing to take back")
            if lv.engine_task and not lv.engine_task.done():
                lv.engine_task.cancel()
            g["moves"] = " ".join(moves[:-n])
            c = json.loads(g.get("coach") or "{}")
            g["coach"] = json.dumps({k: v for k, v in c.items() if int(k) <= len(moves) - n})
            g["takebacks"] = (g["takebacks"] or 0) + 1
            g["turn_at"] = now_ms()
            await run_in_threadpool(save, g)
            arm_timer(lv)
        else:
            return
    await broadcast(lv)
    maybe_engine(lv)


# ---------------------------------------------------------------- profiles, history, stats
def result_for(g, uid):
    if g["status"] == "aborted":
        return "aborted"
    if g["status"] != "finished":
        return "playing" if g["status"] == "active" else "waiting"
    if g["result"] == "1/2-1/2":
        return "draw"
    won_white = g["result"] == "1-0"
    return "win" if (won_white and g["white_id"] == uid) or (not won_white and g["black_id"] == uid) else "loss"


def history_rows(uid, limit=50, offset=0):
    rows = db.q("SELECT * FROM games WHERE (white_id = ? OR black_id = ?) ORDER BY created DESC LIMIT ? OFFSET ?",
                (uid, uid, limit, offset))
    names = names_for([r["white_id"] for r in rows] + [r["black_id"] for r in rows])
    out = []
    for g in rows:
        color = "white" if g["white_id"] == uid else "black"
        opp = player(g, "black" if color == "white" else "white", names)
        out.append({"id": g["id"], "mode": g["mode"], "color": color, "opponent": opp["name"] if opp else "(waiting)",
                    "outcome": result_for(g, uid), "result": g["result"], "reason": g["reason"], "tc": tc_text(g),
                    "plies": len((g["moves"] or "").split()), "learn": bool(g["learn"]), "level": g["engine_level"],
                    "delta": g[f"{color[0]}_delta"], "created": g["created"], "ended": g["ended"], "status": g["status"],
                    "edited": bool(g.get("edited"))})
    return out


def stats_for(uid):
    # only games between people count: games against the computer never affect statistics
    rows = db.q("SELECT * FROM games WHERE (white_id = ? OR black_id = ?) AND status = 'finished' AND mode = 'friend' ORDER BY ended",
                (uid, uid))
    blank = lambda: {"games": 0, "win": 0, "loss": 0, "draw": 0}   # noqa: E731
    s = {"all": blank(), "engine": blank(), "friend": blank(), "white": blank(), "black": blank(), "levels": {},
         "reasons": {}, "rating_history": [], "streak": 0, "best_streak": 0, "avg_moves": 0, "learn_games": 0}
    total_plies = 0
    run = 0
    for g in rows:
        r = result_for(g, uid)
        color = "white" if g["white_id"] == uid else "black"
        for k in ("all", g["mode"], color):
            s[k]["games"] += 1
            s[k][r] += 1
        if g["mode"] == "engine":
            lv = s["levels"].setdefault(str(g["engine_level"]), blank())
            lv["games"] += 1
            lv[r] += 1
            s["learn_games"] += 1 if g["learn"] else 0
        key = f"{r} by {g['reason']}"
        s["reasons"][key] = s["reasons"].get(key, 0) + 1
        if g["mode"] == "friend" and g[f"{color[0]}_rating"] is not None:
            s["rating_history"].append({"t": g["ended"], "rating": g[f"{color[0]}_rating"] + (g[f"{color[0]}_delta"] or 0)})
        run = run + 1 if r == "win" else 0
        s["best_streak"] = max(s["best_streak"], run)
        total_plies += len((g["moves"] or "").split())
    s["streak"] = run
    s["avg_moves"] = round(total_plies / 2 / len(rows), 1) if rows else 0
    return s


async def profile_user(name, viewer):
    u = await run_in_threadpool(db.one, "SELECT * FROM users WHERE uname_lc = ?", (name.lower(),))
    if not u:
        raise HTTPException(404, "No such player")
    info = public(u) | {"created": u["created"], "bio": u.get("bio"), "fav_opening": u.get("fav_opening"),
                        "fav_player": u.get("fav_player")}
    if viewer["role"] == "admin" or viewer["id"] == u["id"]:
        info |= {"last_seen": u["last_seen"], "disabled": bool(u["disabled"])}
    return u, info


@router.get("/api/users/{name}")
async def user_profile(name: str, request: Request):
    viewer = await need_user(request)
    u, info = await profile_user(name, viewer)
    return {"user": info, "stats": await run_in_threadpool(stats_for, u["id"])}


@router.get("/api/users/{name}/games")
async def user_games(name: str, request: Request, limit: int = 30, offset: int = 0):
    viewer = await need_user(request)
    u, _ = await profile_user(name, viewer)
    rows = await run_in_threadpool(history_rows, u["id"], max(1, min(limit, 100)), max(0, offset))
    return {"games": rows}


@router.get("/api/my/active")
async def my_active(request: Request):
    u = await need_user(request)
    rows = await run_in_threadpool(lambda: [r for r in history_rows(u["id"], 40) if r["status"] in ("active", "waiting")])
    return {"games": rows}


# ---------------------------------------------------------------- admin
@router.get("/api/admin/users")
async def admin_users(request: Request):
    await need_admin(request)

    def build():
        users = db.q("SELECT id, username, role, rating, disabled, created, last_seen, display_name, avatar_id, country "
                     "FROM users ORDER BY created")
        media = {r["owner_id"]: int(r["n"]) for r in db.q("SELECT owner_id, SUM(size) AS n FROM media GROUP BY owner_id")}
        games = db.q("SELECT white_id, black_id, result, status, mode FROM games")
        per = {u["id"]: {"games": 0, "win": 0, "loss": 0, "draw": 0, "engine": 0, "friend": 0, "playing": 0}
               for u in users}
        for g in games:
            for uid in (g["white_id"], g["black_id"]):
                if uid in per:
                    r = result_for(g, uid)
                    if g["status"] == "finished":
                        per[uid]["games"] += 1
                        per[uid][r] += 1
                        per[uid][g["mode"]] += 1
                    elif g["status"] == "active":
                        per[uid]["playing"] += 1
        sess = {r["user_id"]: r["n"] for r in db.q(
            "SELECT user_id, COUNT(*) AS n FROM sessions WHERE expires > ? GROUP BY user_id", (now_ms(),))}
        totals = {"users": len(users), "games": sum(1 for g in games if g["status"] == "finished"),
                  "active": sum(1 for g in games if g["status"] == "active"),
                  "engine": sum(1 for g in games if g["status"] == "finished" and g["mode"] == "engine"),
                  "friend": sum(1 for g in games if g["status"] == "finished" and g["mode"] == "friend")}
        totals["media_mb"] = round(sum(media.values()) / 1e6, 1)
        totals["chats"] = int(db.one("SELECT COUNT(*) AS n FROM chat")["n"])
        return {"users": [u | {"disabled": bool(u["disabled"]), "stats": per[u["id"]], "sessions": sess.get(u["id"], 0),
                               "media_kb": round(media.get(u["id"], 0) / 1000)} for u in users], "totals": totals, "db": db.KIND}
    return await run_in_threadpool(build)


@router.get("/api/admin/games")
async def admin_games(request: Request, limit: int = 100):
    await need_admin(request)

    def build():
        rows = db.q("SELECT * FROM games ORDER BY created DESC LIMIT ?", (max(1, min(limit, 500)),))
        names = names_for([r["white_id"] for r in rows] + [r["black_id"] for r in rows])
        out = []
        for g in rows:
            w, b = player(g, "white", names), player(g, "black", names)
            out.append({"id": g["id"], "mode": g["mode"], "white": w["name"] if w else "(waiting)",
                        "black": b["name"] if b else "(waiting)", "status": g["status"], "result": g["result"],
                        "reason": g["reason"], "tc": tc_text(g), "plies": len((g["moves"] or "").split()),
                        "learn": bool(g["learn"]), "created": g["created"]})
        return out
    return {"games": await run_in_threadpool(build)}


async def target_user(uid, me):
    u = await run_in_threadpool(db.one, "SELECT * FROM users WHERE id = ?", (uid,))
    if not u:
        raise HTTPException(404, "No such user")
    if u["role"] == "admin":
        raise HTTPException(400, "The admin account is managed with the ADMIN_ environment variables")
    return u


@router.post("/api/admin/users/{uid}/disable")
async def admin_disable(uid: str, request: Request):
    me = await need_admin(request)
    u = await target_user(uid, me)
    on = bool((await request.json()).get("disabled"))
    await run_in_threadpool(db.x, "UPDATE users SET disabled = ? WHERE id = ?", (1 if on else 0, u["id"]))
    if on:
        await run_in_threadpool(db.x, "DELETE FROM sessions WHERE user_id = ?", (u["id"],))
    return {"ok": True}


@router.post("/api/admin/users/{uid}/password")
async def admin_password(uid: str, request: Request):
    me = await need_admin(request)
    u = await target_user(uid, me)
    pw = str((await request.json()).get("password", ""))
    if len(pw) < 6:
        raise HTTPException(400, "Password: at least 6 characters")
    await run_in_threadpool(db.x, "UPDATE users SET pw = ? WHERE id = ?", (hash_pw(pw), u["id"]))
    await run_in_threadpool(db.x, "DELETE FROM sessions WHERE user_id = ?", (u["id"],))
    return {"ok": True}


@router.delete("/api/admin/users/{uid}")
async def admin_delete(uid: str, request: Request):
    me = await need_admin(request)
    u = await target_user(uid, me)
    await run_in_threadpool(db.x, "DELETE FROM sessions WHERE user_id = ?", (u["id"],))
    await run_in_threadpool(db.x, "DELETE FROM media WHERE owner_id = ?", (u["id"],))
    await run_in_threadpool(db.x, "UPDATE chat SET kind = 'removed', media_id = NULL WHERE user_id = ? AND media_id IS NOT NULL", (u["id"],))
    await run_in_threadpool(db.x, "DELETE FROM users WHERE id = ?", (u["id"],))
    return {"ok": True}     # their games stay, shown with "(deleted user)"


# ---------------------------------------------------------------- chat
CHAT_RATE: dict = {}


def chat_row(r, names):
    u = names.get(r["user_id"])
    return {"id": r["id"], "user_id": r["user_id"], "name": u["username"] if u else "(deleted user)",
            "avatar_id": u["avatar_id"] if u else None, "kind": r["kind"], "text": r["text"],
            "media_id": r["media_id"], "created": r["created"]}


def chat_history(gid):
    rows = db.q("SELECT * FROM chat WHERE game_id = ? ORDER BY created LIMIT 500", (gid,))
    names = names_for([r["user_id"] for r in rows])
    return [chat_row(r, names) for r in rows]


async def post_chat(lv: Live, u, msg):
    out, err = await save_chat(lv.g["id"], u, msg)
    if not out:
        return err
    for w, uid in list(lv.socks.items()):
        if lv.color_of(uid) or lv.roles.get(w) == "admin":
            try:
                await w.send_json({"t": "chat", "msg": out})
            except Exception:  # noqa: BLE001
                pass
    return None


async def save_chat(room, u, msg):
    """Check and store one chat message for a game or a direct chat ("dm:<id>:<id>"). Returns (message, error)."""
    kind = msg.get("kind", "text")
    if kind not in ("text", "image", "voice"):
        return None, "Unknown message type"
    t = time.time()
    hist = [x for x in CHAT_RATE.get(u["id"], []) if t - x < 10]
    if len(hist) >= 12:
        return None, "Slow down a little"
    CHAT_RATE[u["id"]] = hist + [t]
    text = str(msg.get("text") or "").strip()[:1000 if room.startswith("dm:") else 500]
    media_id = None
    if kind == "text" and not text:
        return None, None
    if kind in ("image", "voice"):
        media_id = str(msg.get("media_id") or "")
        m = await run_in_threadpool(db.one, "SELECT owner_id, kind, game_id FROM media WHERE id = ?", (media_id,))
        home_room = room.rsplit(":t", 1)[0] if room.startswith("jk:") and room.count(":") == 2 else room   # team chat files live in the game's room
        if not m or m["owner_id"] != u["id"] or m["kind"] != kind or m["game_id"] != home_room:
            return None, "That file can't be sent here"
    row = {"id": new_id(), "game_id": room, "user_id": u["id"], "kind": kind, "text": text or None,
           "media_id": media_id, "created": now_ms()}
    await run_in_threadpool(db.x, "INSERT INTO chat (id, game_id, user_id, kind, text, media_id, created) VALUES (?, ?, ?, ?, ?, ?, ?)",
                            tuple(row.values()))
    return chat_row(row, {u["id"]: u}), None


@router.get("/api/rtc-config")
async def rtc_config(request: Request):
    """ICE servers for voice chat. STUN finds a direct route; a TURN relay (optional, from env) helps when
    networks block direct connections (common on mobile data)."""
    await need_user(request)
    servers = [{"urls": ["stun:stun.l.google.com:19302", "stun:stun1.l.google.com:19302"]}]
    turn = [x.strip() for x in (os.environ.get("TURN_URLS") or "").split(",") if x.strip()]
    if turn:
        servers.append({"urls": turn, "username": os.environ.get("TURN_USERNAME", ""),
                        "credential": os.environ.get("TURN_CREDENTIAL", "")})
    return {"iceServers": servers, "turn": bool(turn)}


# ---------------------------------------------------------------- media: profile pictures, chat images, voice notes
LIMITS = {"avatar": 300_000, "image": 900_000, "voice": 1_500_000}
USER_QUOTA = 40_000_000
MAGIC = [(b"\xff\xd8\xff", "image/jpeg"), (b"\x89PNG", "image/png"), (b"GIF8", "image/gif"),
         (b"\x1aE\xdf\xa3", "audio/webm"), (b"OggS", "audio/ogg")]


def sniff(data: bytes):
    for sig, mime in MAGIC:
        if data.startswith(sig):
            return mime
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data[4:8] == b"ftyp":
        return "audio/mp4"
    return None


@router.post("/api/media")
async def upload_media(request: Request, kind: str, game: str | None = None, dm: str | None = None, jk: str | None = None):
    u = await need_user(request)
    if kind not in LIMITS:
        raise HTTPException(400, "kind must be avatar, image or voice")
    data = await request.body()
    if not data:
        raise HTTPException(400, "Empty file")
    if len(data) > LIMITS[kind]:
        raise HTTPException(413, f"Too big: the limit is {LIMITS[kind] // 1000} KB")
    mime = sniff(data)
    if not mime or (kind in ("avatar", "image") and not mime.startswith("image/")) or (kind == "voice" and not mime.startswith("audio/")):
        raise HTTPException(415, "Unsupported file type")
    room = game
    if kind != "avatar" and jk:
        g = await run_in_threadpool(db.one, "SELECT seats FROM jk_games WHERE id = ?", (jk,))
        if not g or u["id"] not in json.loads(g["seats"]):
            raise HTTPException(403, "You can only send files in your own games")
        room = "jk:" + jk
    elif kind != "avatar" and dm:
        import social                     # direct chat: the file belongs to the chat between the two people
        room = await social.room_with(u, dm)
    elif kind != "avatar":
        g = await game_row(game or "")
        if not g or g["mode"] != "friend" or u["id"] not in (g["white_id"], g["black_id"]):
            raise HTTPException(403, "You can only send files in your own games")
    used = await run_in_threadpool(db.one, "SELECT COALESCE(SUM(size), 0) AS n FROM media WHERE owner_id = ?", (u["id"],))
    if int(used["n"]) + len(data) > USER_QUOTA:
        raise HTTPException(413, "Your storage is full: ask the admin to clear old files")
    mid = new_id(10)
    await run_in_threadpool(db.x, "INSERT INTO media (id, owner_id, kind, game_id, mime, size, data, created) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                            (mid, u["id"], kind, room if kind != "avatar" else None, mime, len(data), data, now_ms()))
    return {"id": mid, "mime": mime, "size": len(data)}


@router.get("/api/media/{mid}")
async def get_media(mid: str, request: Request):
    u = await need_user(request)
    m = await run_in_threadpool(db.one, "SELECT * FROM media WHERE id = ?", (mid,))
    if not m:
        raise HTTPException(404, "Not found")
    if m["kind"] != "avatar" and (m["game_id"] or "").startswith("jk:"):
        g = await run_in_threadpool(db.one, "SELECT seats FROM jk_games WHERE id = ?", (m["game_id"][3:],))
        if u["role"] != "admin" and (not g or u["id"] not in json.loads(g["seats"])):
            raise HTTPException(403, "Not your game")
    elif m["kind"] != "avatar" and (m["game_id"] or "").startswith("dm:"):
        if u["id"] not in m["game_id"].split(":")[1:]:      # direct chats are private, even from admins
            raise HTTPException(403, "Not your chat")
    elif m["kind"] != "avatar" and u["role"] != "admin":
        g = await game_row(m["game_id"] or "")
        if not g or u["id"] not in (g["white_id"], g["black_id"]):
            raise HTTPException(403, "Not your game")
    return Response(bytes(m["data"]), media_type=m["mime"],
                    headers={"Cache-Control": "private, max-age=86400", "X-Content-Type-Options": "nosniff",
                             "Content-Disposition": "inline"})


@router.delete("/api/media/{mid}")
async def delete_media(mid: str, request: Request):
    u = await need_user(request)
    m = await run_in_threadpool(db.one, "SELECT owner_id FROM media WHERE id = ?", (mid,))
    if not m:
        raise HTTPException(404, "Not found")
    if m["owner_id"] != u["id"] and u["role"] != "admin":
        raise HTTPException(403, "Not yours")
    await run_in_threadpool(db.x, "DELETE FROM media WHERE id = ?", (mid,))
    await run_in_threadpool(db.x, "UPDATE chat SET kind = 'removed', media_id = NULL, text = NULL WHERE media_id = ?", (mid,))
    await run_in_threadpool(db.x, "UPDATE users SET avatar_id = NULL WHERE avatar_id = ?", (mid,))
    return {"ok": True}


# ---------------------------------------------------------------- your own profile
COUNTRIES_MAX = 60
PROFILE_FIELDS = {"display_name": 40, "bio": 400, "country": COUNTRIES_MAX, "fav_opening": 80, "fav_player": 60}


@router.post("/api/me/profile")
async def save_profile(request: Request):
    u = await need_user(request)
    body = await request.json()
    vals = []
    for k, n in PROFILE_FIELDS.items():
        v = str(body.get(k) or "").strip()
        if len(v) > n:
            raise HTTPException(400, f"{k.replace('_', ' ').capitalize()}: at most {n} characters")
        vals.append(v or None)
    await run_in_threadpool(db.x, "UPDATE users SET " + ", ".join(f"{k} = ?" for k in PROFILE_FIELDS) + " WHERE id = ?",
                            tuple(vals) + (u["id"],))
    return {"user": public(await run_in_threadpool(db.one, "SELECT * FROM users WHERE id = ?", (u["id"],)))}


@router.post("/api/me/avatar")
async def set_avatar(request: Request):
    u = await need_user(request)
    mid = (await request.json()).get("media_id")
    if mid:
        m = await run_in_threadpool(db.one, "SELECT owner_id, kind FROM media WHERE id = ?", (mid,))
        if not m or m["owner_id"] != u["id"] or m["kind"] != "avatar":
            raise HTTPException(400, "Upload the picture first")
    old = u.get("avatar_id")
    await run_in_threadpool(db.x, "UPDATE users SET avatar_id = ? WHERE id = ?", (mid or None, u["id"]))
    if old and old != mid:
        await run_in_threadpool(db.x, "DELETE FROM media WHERE id = ?", (old,))
    return {"ok": True, "avatar_id": mid or None}


@router.post("/api/me/password")
async def change_password(request: Request):
    u = await need_user(request)
    body = await request.json()
    if not check_pw(str(body.get("old", "")), u["pw"]):
        raise HTTPException(400, "Your current password is not right")
    new = str(body.get("new", ""))
    if len(new) < 6:
        raise HTTPException(400, "New password: at least 6 characters")
    if u["role"] == "admin":
        raise HTTPException(400, "The admin password is set on Render (ADMIN_PASSWORD)")
    await run_in_threadpool(db.x, "UPDATE users SET pw = ? WHERE id = ?", (hash_pw(new), u["id"]))
    await run_in_threadpool(db.x, "DELETE FROM sessions WHERE user_id = ? AND token <> ?", (u["id"], request.cookies.get("sid", "")))
    return {"ok": True}


@router.post("/api/admin/users/{uid}/clear-avatar")
async def admin_clear_avatar(uid: str, request: Request):
    await need_admin(request)
    u = await run_in_threadpool(db.one, "SELECT avatar_id FROM users WHERE id = ?", (uid,))
    if not u:
        raise HTTPException(404, "No such user")
    if u["avatar_id"]:
        await run_in_threadpool(db.x, "DELETE FROM media WHERE id = ?", (u["avatar_id"],))
        await run_in_threadpool(db.x, "UPDATE users SET avatar_id = NULL WHERE id = ?", (uid,))
    return {"ok": True}
