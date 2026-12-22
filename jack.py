"""Jackaroo on the site: lobby and seats, live games over a socket, bots, learn mode, chat, history, statistics.

A game starts "waiting": the creator picks a seat, friends join empty seats from the link, and the creator can
put bots in empty seats. When every seat is filled the creator starts it. Hands are private: each socket only
ever receives its own seat's cards. Rules live in jackaroo.py.

Leaving: a player who closes the game ends it: once every player has played a card it counts as a loss for the
leaver's team (a win for the others); before that it is simply aborted. A player who loses connection goes on auto
play after 1 minute (DISCONNECT_SECONDS) and takes over again when they come back; if every person at the table has
gone, the game closes with no result. Anyone can switch auto play on to sit back and watch. Games with bots are
practice and never count in statistics.

Chat: "Everyone" messages go to the whole table (room jk:<id>); "Team" messages only to the sender's team
(room jk:<id>:t<team>). Each team can pick the tint its played cards turn on the table.
"""
import asyncio
import json
import os

from fastapi import APIRouter, HTTPException, Request, WebSocket, WebSocketDisconnect
from starlette.concurrency import run_in_threadpool

import db
import jackaroo as J
from play import chat_history, need_user, new_id, now_ms, save_chat, user_from_token

router = APIRouter()
AWAY_MS = int(float(os.environ.get("DISCONNECT_SECONDS", "60")) * 1000)
TURN_MS = int(float(os.environ.get("JK_TURN_SECONDS", "90")) * 1000)
BOT_DELAY = float(os.environ.get("JK_BOT_SECONDS", "1.8"))   # long enough to watch the marbles move
AUTO_DELAY = float(os.environ.get("JK_AUTO_SECONDS", "2.2"))
TINTS = ["#b3343a", "#2463b0", "#1f8a57", "#b8860b", "#7a3fb0", "#c4540f", "#0f7c8a", "#a8326e"]
LIVE: dict = {}
EMO_RATE: dict = {}


class Room:
    def __init__(self, g):
        self.g = g
        self.st = json.loads(g["state"]) if g["state"] else None
        self.socks: dict = {}         # ws -> user id
        self.lock = asyncio.Lock()
        self.away: dict = {}          # seat -> ms when their disconnect timer ends
        self.tasks: dict = {}         # name -> task
        self.turn_until = None
        self.call: dict = {}          # seat -> "audio" or "video" while that player is in the table call

    @property
    def seats(self):
        return self.g["seats_list"]

    def seat_of(self, uid):
        return self.seats.index(uid) if uid in self.seats else None


def load(gid):
    g = db.one("SELECT * FROM jk_games WHERE id = ?", (gid,))
    if g:
        g["seats_list"] = json.loads(g["seats"])
    return g


def save(room):
    g = room.g
    g["seats"] = json.dumps(g["seats_list"])
    g["state"] = json.dumps(room.st) if room.st else None
    g["updated"] = now_ms()
    db.x("UPDATE jk_games SET seats = ?, status = ?, winner = ?, reason = ?, state = ?, started = ?, ended = ?, updated = ? WHERE id = ?",
         (g["seats"], g["status"], g["winner"], g["reason"], g["state"], g["started"], g["ended"], g["updated"], g["id"]))


async def room_of(gid):
    if gid in LIVE:
        return LIVE[gid]
    g = await run_in_threadpool(load, gid)
    if not g:
        return None
    room = LIVE.setdefault(gid, Room(g))
    if room.g["status"] == "active":
        schedule(room)
    return room


def names(ids):
    ids = [i for i in set(ids) if i and i != "bot"]
    if not ids:
        return {}
    marks = ",".join("?" * len(ids))
    return {r["id"]: r for r in db.q(f"SELECT id, username, display_name, avatar_id, rating FROM users WHERE id IN ({marks})", tuple(ids))}


def has_bots(g):
    return "bot" in g["seats_list"]


def public_game(room, nm, viewer=None):
    g = room.g
    seats = []
    for i, uid in enumerate(g["seats_list"]):
        if uid == "bot":
            seats.append({"seat": i, "bot": True, "name": f"{J.COLOR_NAMES[i]} bot"})
        elif uid:
            u = nm.get(uid) or {}
            seats.append({"seat": i, "id": uid, "name": u.get("display_name") or u.get("username"), "username": u.get("username"),
                          "avatar_id": u.get("avatar_id"), "online": uid in room.socks.values(), "away": room.away.get(i)})
        else:
            seats.append({"seat": i, "empty": True})
    return {"id": g["id"], "layout": g["layout"], "mode": g["mode"], "quick": bool(g["quick"]), "learn": bool(g["learn"]),
            "creator_id": g["creator_id"], "status": g["status"], "winner": g["winner"], "reason": g["reason"],
            "seats": seats, "teams": J.LAYOUTS[g["layout"]], "colors": J.COLORS, "color_names": J.COLOR_NAMES,
            "practice": has_bots(g), "created": g["created"], "started": g["started"], "ended": g["ended"],
            "turn_until": room.turn_until, "call": {str(k): v for k, v in room.call.items()},
            "auto": auto_list(room), "tints": tints_of(room), "tint_choices": TINTS, "turn_ms": TURN_MS}


def auto_list(room):
    st = room.st or {}
    a = st.get("auto") or {}
    return [a.get(str(i)) for i in range(len(room.seats))]       # None, "on" (chosen) or "away" (dropped out)


def tints_of(room):
    teams = J.LAYOUTS[room.g["layout"]]
    st = room.st or {}
    chosen = st.get("tints") or {}
    return [chosen.get(str(t)) or TINTS[t % len(TINTS)] for t in range(len(teams))]


# ---------------------------------------------------------------- broadcasting
async def broadcast(room):
    nm = await run_in_threadpool(names, room.seats)
    for ws, uid in list(room.socks.items()):
        try:
            await ws.send_json(packet(room, uid, nm))
        except Exception:  # noqa: BLE001
            pass


def packet(room, uid, nm):
    seat = room.seat_of(uid)
    out = {"t": "state", "game": public_game(room, nm), "me": seat}
    st = room.st
    if st:
        over = room.g["status"] != "active"
        out["view"] = J.view(st, seat, reveal=over)
        if seat is not None and st["turn"] == seat and not over:
            out["options"] = J.options(st, seat)
            out["explain"] = {c: J.explain_card(st, c) for c in st["hands"][seat]}
        elif seat is not None and not over:
            out["explain"] = {c: J.explain_card(st, c) for c in st["hands"][seat]}
    return out


# ---------------------------------------------------------------- turns, bots and timers
def show_time(st):
    """Roughly how long the pages take to show the last move (card flight, hops, knock-outs), so bots wait for it."""
    last = st.get("last")
    if not last or BOT_DELAY < 0.5:
        return 0.0
    mv = last["move"]
    hops = abs(mv.get("steps") or 0) + abs(mv.get("steps2") or 0) + (2 if mv["kind"] in ("out", "swap", "skip", "discard") else 0)
    kills = len(mv.get("kill") or []) + len(mv.get("kill2") or [])
    return min(9.0, 1.4 + 0.48 * hops + 0.7 * kills + (0.0 if mv["kind"] == "burn" else 1.2))


def schedule(room):
    """Start the right timer for whoever's turn it is: a bot plays after a short pause; a person has TURN_MS."""
    t = room.tasks.pop("turn", None)
    if t and t is not asyncio.current_task():
        t.cancel()
    st = room.st
    if room.g["status"] != "active" or not st or st["turn"] is None:
        room.turn_until = None
        return
    seat = st["turn"]
    is_bot = room.seats[seat] == "bot"
    on_auto = not is_bot and bool((st.get("auto") or {}).get(str(seat)))
    delay = (BOT_DELAY if is_bot else AUTO_DELAY if on_auto else TURN_MS / 1000) + show_time(st)
    room.turn_until = None if (is_bot or on_auto) else now_ms() + TURN_MS
    plies = st["plies"]

    async def act():
        await asyncio.sleep(delay)
        async with room.lock:
            if room.g["status"] != "active" or room.st["plies"] != plies or room.st["turn"] != seat:
                return
            mv = J.best(room.st, seat)          # a bot's move, or the best move for a player who ran out of time
            if mv is None:
                return
            text = J.apply(room.st, seat, mv)
            if on_auto:
                room.st["log"][-1] = text + " (auto play)"
            elif not is_bot:
                room.st["log"][-1] = text + " (time ran out, so the best move was played)"
            await after_move(room)
    room.tasks["turn"] = asyncio.create_task(act())


async def after_move(room):
    st = room.st
    if st["winner"] is not None:
        await finish(room, st["winner"], "won")
        return
    await run_in_threadpool(save, room)
    schedule(room)
    await broadcast(room)


async def finish(room, winner, reason):
    g = room.g
    if g["status"] not in ("active", "waiting"):
        return
    g["status"] = "aborted" if winner is None else "finished"
    g["winner"] = winner
    g["reason"] = reason
    g["ended"] = now_ms()
    for k, t in list(room.tasks.items()):
        if t is not asyncio.current_task():
            t.cancel()
    room.tasks.clear()
    room.away.clear()
    room.turn_until = None
    await run_in_threadpool(save, room)
    await broadcast(room)


def everyone_played(room):
    st = room.st
    return bool(st) and all(st["played"][i] > 0 for i, uid in enumerate(room.seats) if uid != "bot")


async def leave(room, seat, why):
    """A player closes the game or doesn't come back: their team loses once everyone has played, else it's aborted."""
    if room.g["status"] == "waiting":
        room.g["seats_list"][seat] = None
        await run_in_threadpool(save, room)
        await broadcast(room)
        return
    if room.g["status"] != "active":
        return
    st = room.st
    if not everyone_played(room):
        await finish(room, None, "aborted")
        return
    team = J.team_of(st, seat)
    teams = J.LAYOUTS[room.g["layout"]]
    others = [t for t in range(len(teams)) if t != team]
    # two teams: the other team wins. Three teams: the leaver's team loses (stored as -1 - team), the rest win.
    await finish(room, others[0] if len(others) == 1 else -1 - team, f"{J.COLOR_NAMES[seat]} {why}")


def set_auto(room, seat, value):
    st = room.st
    if not st:
        return False
    a = st.setdefault("auto", {})
    old = a.get(str(seat))
    if value:
        a[str(seat)] = value
    else:
        a.pop(str(seat), None)
    return old != value


def check_presence(room):
    """Who is at the table. One minute after a player drops out they go on auto play; when they come back it stops.
    When every person has gone the game closes with no result."""
    if room.g["status"] != "active":
        return
    here = set(room.socks.values())
    for seat, uid in enumerate(room.seats):
        if not uid or uid == "bot":
            continue
        if uid in here and seat in room.away:
            room.away.pop(seat, None)
            t = room.tasks.pop(f"away{seat}", None)
            if t:
                t.cancel()
            if (room.st.get("auto") or {}).get(str(seat)) == "away":
                set_auto(room, seat, None)
                room.st["log"] = (room.st["log"] + [f"{J.COLOR_NAMES[seat]} is back"])[-40:]
                schedule(room)
        elif uid not in here and seat not in room.away:
            deadline = now_ms() + AWAY_MS
            room.away[seat] = deadline

            async def expire(seat=seat, deadline=deadline):
                await asyncio.sleep(AWAY_MS / 1000 + 0.05)
                async with room.lock:
                    if room.away.get(seat) != deadline or room.g["status"] != "active":
                        return
                    room.tasks.pop(f"away{seat}", None)
                    people = [i for i, x in enumerate(room.seats) if x and x != "bot"]
                    gone = [i for i in people if room.away.get(i) and room.away[i] <= now_ms() + 100]
                    if len(gone) == len(people):
                        await finish(room, None, "everyone left")
                        return
                    if (room.st.get("auto") or {}).get(str(seat)) != "on":
                        set_auto(room, seat, "away")
                    room.st["log"] = (room.st["log"] + [f"{J.COLOR_NAMES[seat]} lost connection: auto play until they're back"])[-40:]
                    await run_in_threadpool(save, room)
                    schedule(room)
                    await broadcast(room)
            room.tasks[f"away{seat}"] = asyncio.create_task(expire())


# ---------------------------------------------------------------- lobby
@router.post("/api/jk/games")
async def create(request: Request):
    u = await need_user(request)
    b = await request.json()
    layout = b.get("layout") if b.get("layout") in J.LAYOUTS else "2v2"
    mode = "complex" if b.get("mode") == "complex" else "basic"
    n = J.PLAYERS[layout]
    seat = int(b.get("seat") or 0) % n
    seats = [None] * n
    seats[seat] = u["id"]
    if b.get("bots"):                       # fill every other seat with bots straight away
        seats = [x or "bot" for x in seats]
    gid = new_id(10)
    await run_in_threadpool(db.x, "INSERT INTO jk_games (id, layout, mode, quick, learn, creator_id, seats, status, created, updated) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                            (gid, layout, mode, 1 if b.get("quick") else 0, 1 if b.get("learn", True) else 0, u["id"], json.dumps(seats), "waiting", now_ms(), now_ms()))
    await run_in_threadpool(db.x, "INSERT INTO jk_players (game_id, user_id) VALUES (?, ?)", (gid, u["id"]))
    room = await room_of(gid)
    if b.get("bots"):
        await start_game(room)
    return {"id": gid}


async def start_game(room):
    g = room.g
    if g["status"] != "waiting" or any(x is None for x in g["seats_list"]):
        raise HTTPException(400, "Fill every seat (with players or bots) first")
    room.st = J.new_game(g["layout"], g["mode"], bool(g["quick"]))
    g["status"] = "active"
    g["started"] = now_ms()
    await run_in_threadpool(save, room)
    check_presence(room)
    schedule(room)
    await broadcast(room)


@router.get("/api/jk/games/{gid}")
async def info(gid: str, request: Request):
    await need_user(request)
    room = await room_of(gid)
    if not room:
        raise HTTPException(404, "No such game")
    nm = await run_in_threadpool(names, room.seats)
    return public_game(room, nm)


@router.post("/api/jk/games/{gid}/seat")
async def take_seat(gid: str, request: Request):
    """Join a free seat (or move to another free seat) while the game is waiting."""
    u = await need_user(request)
    b = await request.json()
    room = await room_of(gid)
    if not room:
        raise HTTPException(404, "No such game")
    async with room.lock:
        g = room.g
        if g["status"] != "waiting":
            raise HTTPException(400, "This game has already started")
        s = int(b.get("seat", -1))
        if not 0 <= s < len(room.seats) or room.seats[s] not in (None,):
            raise HTTPException(400, "That seat is taken")
        old = room.seat_of(u["id"])
        if old is not None:
            g["seats_list"][old] = None
        g["seats_list"][s] = u["id"]
        await run_in_threadpool(save, room)
        await run_in_threadpool(db.x, "INSERT INTO jk_players (game_id, user_id) VALUES (?, ?) ON CONFLICT (game_id, user_id) DO NOTHING", (gid, u["id"]))
        await broadcast(room)
    return {"ok": True}


@router.post("/api/jk/games/{gid}/bot")
async def set_bot(gid: str, request: Request):
    """The creator puts a bot in an empty seat, or takes it out again."""
    u = await need_user(request)
    b = await request.json()
    room = await room_of(gid)
    if not room:
        raise HTTPException(404, "No such game")
    async with room.lock:
        if room.g["creator_id"] != u["id"] or room.g["status"] != "waiting":
            raise HTTPException(403, "Only the person who made the game can change bots before it starts")
        s = int(b.get("seat", -1))
        if not 0 <= s < len(room.seats) or room.seats[s] not in (None, "bot"):
            raise HTTPException(400, "That seat has a player")
        room.g["seats_list"][s] = "bot" if b.get("on") else None
        await run_in_threadpool(save, room)
        await broadcast(room)
    return {"ok": True}


@router.post("/api/jk/games/{gid}/start")
async def start(gid: str, request: Request):
    u = await need_user(request)
    room = await room_of(gid)
    if not room:
        raise HTTPException(404, "No such game")
    async with room.lock:
        if room.g["creator_id"] != u["id"]:
            raise HTTPException(403, "Only the person who made the game can start it")
        await start_game(room)
    return {"ok": True}


@router.post("/api/jk/games/{gid}/close")
async def close(gid: str, request: Request):
    """Leave a waiting game, or close a running one (practice games: no effect; others: the leaving rule)."""
    u = await need_user(request)
    room = await room_of(gid)
    if not room:
        raise HTTPException(404, "No such game")
    async with room.lock:
        seat = room.seat_of(u["id"])
        if seat is None:
            raise HTTPException(403, "Not your game")
        if room.g["status"] == "waiting" and room.g["creator_id"] == u["id"]:
            await finish(room, None, "cancelled")
        elif room.g["status"] == "active" and has_bots(room.g):
            await finish(room, None, "closed")
        else:
            await leave(room, seat, "aborted the game")
    return {"ok": True, "status": room.g["status"]}


@router.get("/api/jk/my")
async def my_games(request: Request):
    u = await need_user(request)

    def run():
        rows = db.q("SELECT g.* FROM jk_games g JOIN jk_players p ON p.game_id = g.id WHERE p.user_id = ? ORDER BY g.created DESC LIMIT 40", (u["id"],))
        out = []
        for g in rows:
            seats = json.loads(g["seats"])
            seat = seats.index(u["id"]) if u["id"] in seats else None
            out.append({"id": g["id"], "layout": g["layout"], "mode": g["mode"], "quick": bool(g["quick"]), "status": g["status"],
                        "practice": "bot" in seats, "seat": seat, "result": result_for(g, seat), "reason": g["reason"],
                        "created": g["created"], "ended": g["ended"], "humans": sum(1 for x in seats if x and x != "bot"),
                        "free": sum(1 for x in seats if x is None)})
        return out
    return {"games": await run_in_threadpool(run)}


def result_for(g, seat):
    if g["status"] != "finished" or seat is None:
        return None
    team = J.team_of({"layout": g["layout"]}, seat)
    w = g["winner"]
    if w is None:
        return None
    if w < 0:
        return "loss" if team == -1 - w else "win"
    return "win" if team == w else "loss"


@router.get("/api/jk/stats/{name}")
async def stats(name: str, request: Request):
    """Jackaroo results for a profile: games with only people (no bots) count."""
    await need_user(request)

    def run():
        u = db.one("SELECT id FROM users WHERE uname_lc = ?", (name.lower(),))
        if not u:
            return None
        rows = db.q("SELECT g.* FROM jk_games g JOIN jk_players p ON p.game_id = g.id WHERE p.user_id = ? AND g.status = 'finished'", (u["id"],))
        s = {"games": 0, "win": 0, "loss": 0, "practice": 0, "by_layout": {}}
        for g in rows:
            seats = json.loads(g["seats"])
            if "bot" in seats:
                s["practice"] += 1
                continue
            r = result_for(g, seats.index(u["id"]) if u["id"] in seats else None)
            if not r:
                continue
            s["games"] += 1
            s[r] += 1
            b = s["by_layout"].setdefault(g["layout"], {"games": 0, "win": 0, "loss": 0})
            b["games"] += 1
            b[r] += 1
        return s
    out = await run_in_threadpool(run)
    if out is None:
        raise HTTPException(404, "No such player")
    return out


# ---------------------------------------------------------------- the game socket
@router.websocket("/ws/jk/{gid}")
async def socket(ws: WebSocket, gid: str):
    u = await run_in_threadpool(user_from_token, ws.cookies.get("sid"))
    await ws.accept()
    if not u:
        await ws.send_json({"t": "error", "msg": "Please log in"})
        await ws.close()
        return
    room = await room_of(gid)
    if not room:
        await ws.send_json({"t": "error", "msg": "No such game"})
        await ws.close()
        return
    room.socks[ws] = u["id"]
    player = room.seat_of(u["id"]) is not None
    if player:
        check_presence(room)
        await ws.send_json({"t": "chat_history", "msgs": await run_in_threadpool(history_for, room, room.seat_of(u["id"]))})
    await broadcast(room)
    try:
        while True:
            msg = await ws.receive_json()
            await handle(room, ws, u, msg)
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        room.socks.pop(ws, None)
        s0 = room.seat_of(u["id"])
        if s0 is not None and s0 in room.call and u["id"] not in room.socks.values():
            room.call.pop(s0, None)           # dropped out of the table call
            for w, uid in list(room.socks.items()):
                try:
                    await w.send_json({"t": "rtc", "data": {"type": "leave", "from": s0}})
                except Exception:  # noqa: BLE001
                    pass
        check_presence(room)            # whoever is seated now, even if they sat down after connecting
        if room.socks:
            await broadcast(room)
        elif room.g["status"] != "active":
            LIVE.pop(gid, None)


def team_room(room, seat):
    return f"jk:{room.g['id']}:t{J.team_of({'layout': room.g['layout']}, seat)}"


def history_for(room, seat):
    allm = [m | {"scope": "all"} for m in chat_history("jk:" + room.g["id"])]
    team = [m | {"scope": "team"} for m in chat_history(team_room(room, seat))]
    return sorted(allm + team, key=lambda m: m.get("created") or 0)[-500:]


async def send_to(room, out, only=None):
    for w, uid in list(room.socks.items()):
        s2 = room.seat_of(uid)
        if s2 is None or (only is not None and s2 not in only):
            continue
        try:
            await w.send_json(out)
        except Exception:  # noqa: BLE001
            pass


async def handle(room, ws, u, msg):
    t = msg.get("t")
    seat = room.seat_of(u["id"])
    if t == "ping":
        return
    if t == "chat" and seat is not None:
        teams = J.LAYOUTS[room.g["layout"]]
        team = J.team_of({"layout": room.g["layout"]}, seat)
        scope = "team" if msg.get("scope") == "team" and len(teams[team]) > 1 else "all"
        out, err = await save_chat(team_room(room, seat) if scope == "team" else "jk:" + room.g["id"], u, msg)
        if err:
            await ws.send_json({"t": "say", "msg": err})
        if out:
            await send_to(room, {"t": "chat", "msg": out | {"scope": scope}}, teams[team] if scope == "team" else None)
        return
    if t == "emo" and seat is not None:          # emoji from the bar: a shower over everyone's board, not saved
        e = str(msg.get("e") or "")[:8]
        tnow = now_ms()
        if not e or tnow - EMO_RATE.get(u["id"], 0) < 1200:
            return
        EMO_RATE[u["id"]] = tnow
        await send_to(room, {"t": "emo", "e": e, "from": seat})
        return
    if t == "auto" and seat is not None:
        async with room.lock:
            if room.g["status"] != "active" or not room.st:
                return
            if set_auto(room, seat, "on" if msg.get("on") else None):
                room.st["log"] = (room.st["log"] + [f"{J.COLOR_NAMES[seat]} switched auto play {'on' if msg.get('on') else 'off'}"])[-40:]
                await run_in_threadpool(save, room)
                schedule(room)
                await broadcast(room)
        return
    if t == "tint" and seat is not None:
        async with room.lock:
            c = msg.get("color")
            if not room.st or c not in TINTS:
                return
            team = J.team_of(room.st, seat)
            room.st.setdefault("tints", {})[str(team)] = c
            await run_in_threadpool(save, room)
            await broadcast(room)
        return
    if t == "rtc" and seat is not None:        # table call: every pair of players in the call connects directly
        data = msg.get("data")
        if not isinstance(data, dict) or len(json.dumps(data)) > 40_000:
            return
        kind = data.get("type")
        if kind == "join":
            room.call[seat] = "video" if data.get("video") else "audio"
        elif kind == "leave":
            room.call.pop(seat, None)
        out = {"t": "rtc", "data": {**data, "from": seat}}
        to = data.get("to")
        for w, uid in list(room.socks.items()):
            s2 = room.seat_of(uid)
            if uid == u["id"] or s2 is None or (to is not None and s2 != to):
                continue
            try:
                await w.send_json(out)
            except Exception:  # noqa: BLE001
                pass
        if kind in ("join", "leave"):
            await broadcast(room)
        return
    if t == "advice" and seat is not None:     # learn mode: only in practice games (with bots)
        async with room.lock:
            st = room.st
            if not st or room.g["status"] != "active" or st["turn"] != seat:
                return
            if not (room.g["learn"] and has_bots(room.g)):
                await ws.send_json({"t": "say", "msg": "Hints are only for practice games with bots"})
                return
            adv = await run_in_threadpool(J.advice, st, seat)
        await ws.send_json({"t": "advice", "plies": st["plies"], "items": adv})
        return
    if t == "play" and seat is not None:
        async with room.lock:
            st = room.st
            if not st or room.g["status"] != "active" or st["turn"] != seat or msg.get("plies") != st["plies"]:
                await ws.send_json({"t": "say", "msg": "Not your turn"})
                return
            opts = J.options(st, seat)
            i = msg.get("i")
            if not isinstance(i, int) or not 0 <= i < len(opts):
                await ws.send_json({"t": "say", "msg": "That move isn't allowed"})
                return
            J.apply(st, seat, opts[i])
            await after_move(room)
        return


async def close_idle():
    """Close Jackaroo games nobody has touched for IDLE_DAYS (same rule as chess): waiting ones are cancelled,
    practice ones closed, and in games between people the player whose turn it was has left."""
    days = float(os.environ.get("IDLE_DAYS", "7"))
    cutoff = now_ms() - int(days * 86400000)
    rows = await run_in_threadpool(db.q, "SELECT id FROM jk_games WHERE status IN ('active', 'waiting') AND COALESCE(updated, created) < ?", (cutoff,))
    for r in rows:
        room = await room_of(r["id"])
        if not room or room.socks:
            continue
        async with room.lock:
            if room.g["status"] == "waiting":
                await finish(room, None, "cancelled")
            elif has_bots(room.g):
                await finish(room, None, "closed")
            elif room.st and room.st["turn"] is not None:
                await leave(room, room.st["turn"], "left the game")
        LIVE.pop(r["id"], None)


async def idle_loop():
    while True:
        try:
            await close_idle()
        except Exception as e:  # noqa: BLE001
            print("Jackaroo clean-up failed:", repr(e), flush=True)
        await asyncio.sleep(3600)
