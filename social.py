"""People: search, follow, block, and direct chats with text, pictures, voice notes and voice/video calls.

A direct chat between two people is the room "dm:<id>:<id>" (the two user ids, sorted). Its messages are kept
in the same chat table as game chats and its files in the media table, so the chat code is shared.
Every logged-in page also keeps one small socket (/ws/me) open, so people hear about new messages and
incoming calls wherever they are on the site.
"""
import json
import time

from fastapi import APIRouter, HTTPException, Request, WebSocket, WebSocketDisconnect
from starlette.concurrency import run_in_threadpool

import db
from play import chat_history, need_user, now_ms, public, save_chat, user_from_token

router = APIRouter()

USER_SOCKS: dict = {}      # user id -> set of /ws/me sockets (notifications)
ROOMS: dict = {}           # room -> {"socks": {ws: user id}, "ring": {...} or None}
RING_MS = 45_000           # an unanswered call keeps ringing this long


def room_of(a, b):
    return "dm:" + ":".join(sorted([a, b]))


def user_by_name(name):
    return db.one("SELECT * FROM users WHERE uname_lc = ?", (str(name).lower(),))


def blocked_between(a, b):
    return bool(db.one("SELECT 1 AS x FROM blocks WHERE (blocker_id = ? AND blocked_id = ?) OR (blocker_id = ? AND blocked_id = ?)",
                       (a, b, b, a)))


def card(u, viewer_id, follows=None, followers=None):
    """What lists show about a person, from the viewer's side."""
    return public(u) | {"following": u["id"] in (follows or set()), "follows_you": u["id"] in (followers or set()),
                        "online": bool(USER_SOCKS.get(u["id"])), "me": u["id"] == viewer_id}


def relations(uid):
    follows = {r["followee_id"] for r in db.q("SELECT followee_id FROM follows WHERE follower_id = ?", (uid,))}
    followers = {r["follower_id"] for r in db.q("SELECT follower_id FROM follows WHERE followee_id = ?", (uid,))}
    return follows, followers


async def room_with(u, name):
    """The direct-chat room between u and the person called name (checks they exist and nobody blocked)."""
    other = await run_in_threadpool(user_by_name, name)
    if not other or other["disabled"]:
        raise HTTPException(404, "No such player")
    if other["id"] == u["id"]:
        raise HTTPException(400, "That's you")
    if await run_in_threadpool(blocked_between, u["id"], other["id"]):
        raise HTTPException(403, "You can't message this player")
    return room_of(u["id"], other["id"])


async def notify(uid, data):
    for w in list(USER_SOCKS.get(uid, ())):
        try:
            await w.send_json(data)
        except Exception:  # noqa: BLE001
            pass


def unread_for(uid):
    """Unread direct messages per room for one person."""
    rows = db.q("SELECT c.game_id AS room, COUNT(*) AS n FROM chat c LEFT JOIN dm_reads r ON r.user_id = ? AND r.room = c.game_id "
                "WHERE (c.game_id LIKE ? OR c.game_id LIKE ?) AND c.user_id <> ? AND c.created > COALESCE(r.last_read, 0) "
                "GROUP BY c.game_id", (uid, f"dm:{uid}:%", f"dm:%:{uid}", uid))
    return {r["room"]: int(r["n"]) for r in rows}


def mark_read(uid, room):
    db.x("INSERT INTO dm_reads (user_id, room, last_read) VALUES (?, ?, ?) ON CONFLICT (user_id, room) DO UPDATE SET last_read = excluded.last_read",
         (uid, room, now_ms()))


# ---------------------------------------------------------------- search, follow, block
@router.get("/api/people")
async def search_people(request: Request, q: str = ""):
    u = await need_user(request)
    q = q.strip().lower()[:40]

    def run():
        follows, followers = relations(u["id"])
        if q:
            like = f"%{q.replace('%', '').replace('_', '')}%"
            rows = db.q("SELECT * FROM users WHERE disabled = 0 AND (uname_lc LIKE ? OR LOWER(COALESCE(display_name, '')) LIKE ?) "
                        "ORDER BY (CASE WHEN uname_lc LIKE ? THEN 0 ELSE 1 END), rating DESC LIMIT 30", (like, like, q + "%"))
        else:   # no search yet: suggest people you follow back, then active players
            rows = db.q("SELECT * FROM users WHERE disabled = 0 AND id <> ? ORDER BY last_seen DESC LIMIT 20", (u["id"],))
        return [card(r, u["id"], follows, followers) for r in rows]
    return {"people": await run_in_threadpool(run)}


@router.post("/api/people/{name}/follow")
async def follow(name: str, request: Request):
    u = await need_user(request)
    other = await run_in_threadpool(user_by_name, name)
    if not other or other["disabled"]:
        raise HTTPException(404, "No such player")
    if other["id"] == u["id"]:
        raise HTTPException(400, "You can't follow yourself")
    if await run_in_threadpool(blocked_between, u["id"], other["id"]):
        raise HTTPException(403, "You can't follow this player")
    await run_in_threadpool(db.x, "INSERT INTO follows (follower_id, followee_id, created) VALUES (?, ?, ?) ON CONFLICT (follower_id, followee_id) DO NOTHING",
                            (u["id"], other["id"], now_ms()))
    await notify(other["id"], {"t": "follow", "from": u["username"]})
    return {"ok": True}


@router.delete("/api/people/{name}/follow")
async def unfollow(name: str, request: Request):
    u = await need_user(request)
    other = await run_in_threadpool(user_by_name, name)
    if other:
        await run_in_threadpool(db.x, "DELETE FROM follows WHERE follower_id = ? AND followee_id = ?", (u["id"], other["id"]))
    return {"ok": True}


@router.post("/api/people/{name}/block")
async def block(name: str, request: Request):
    """Block: no messages, calls or follows either way; existing follows between the two are removed."""
    u = await need_user(request)
    other = await run_in_threadpool(user_by_name, name)
    if not other or other["id"] == u["id"]:
        raise HTTPException(404, "No such player")
    await run_in_threadpool(db.x, "INSERT INTO blocks (blocker_id, blocked_id, created) VALUES (?, ?, ?) ON CONFLICT (blocker_id, blocked_id) DO NOTHING",
                            (u["id"], other["id"], now_ms()))
    await run_in_threadpool(db.x, "DELETE FROM follows WHERE (follower_id = ? AND followee_id = ?) OR (follower_id = ? AND followee_id = ?)",
                            (u["id"], other["id"], other["id"], u["id"]))
    room = ROOMS.get(room_of(u["id"], other["id"]))
    for w in list(room["socks"]) if room else []:
        try:
            await w.send_json({"t": "blocked"})
            await w.close()
        except Exception:  # noqa: BLE001
            pass
    return {"ok": True}


@router.delete("/api/people/{name}/block")
async def unblock(name: str, request: Request):
    u = await need_user(request)
    other = await run_in_threadpool(user_by_name, name)
    if other:
        await run_in_threadpool(db.x, "DELETE FROM blocks WHERE blocker_id = ? AND blocked_id = ?", (u["id"], other["id"]))
    return {"ok": True}


@router.get("/api/people/{name}/social")
async def social_info(name: str, request: Request):
    """Follower and following counts and lists for a profile, plus the viewer's relation to that person."""
    u = await need_user(request)

    def run():
        p = user_by_name(name)
        if not p:
            return None
        mine_f, mine_fr = relations(u["id"])
        ers = db.q("SELECT u.* FROM follows f JOIN users u ON u.id = f.follower_id WHERE f.followee_id = ? AND u.disabled = 0 ORDER BY f.created DESC LIMIT 300", (p["id"],))
        ing = db.q("SELECT u.* FROM follows f JOIN users u ON u.id = f.followee_id WHERE f.follower_id = ? AND u.disabled = 0 ORDER BY f.created DESC LIMIT 300", (p["id"],))
        blocked = db.one("SELECT 1 AS x FROM blocks WHERE blocker_id = ? AND blocked_id = ?", (u["id"], p["id"]))
        blocked_me = db.one("SELECT 1 AS x FROM blocks WHERE blocker_id = ? AND blocked_id = ?", (p["id"], u["id"]))
        return {"followers": [card(r, u["id"], mine_f, mine_fr) for r in ers], "following": [card(r, u["id"], mine_f, mine_fr) for r in ing],
                "followers_count": len(ers), "following_count": len(ing), "is_following": p["id"] in mine_f, "follows_you": p["id"] in mine_fr,
                "blocked": bool(blocked), "can_message": not blocked and not blocked_me and p["id"] != u["id"] and not p["disabled"],
                "online": bool(USER_SOCKS.get(p["id"]))}
    out = await run_in_threadpool(run)
    if out is None:
        raise HTTPException(404, "No such player")
    return out


# ---------------------------------------------------------------- inbox
@router.get("/api/dm")
async def inbox(request: Request):
    u = await need_user(request)

    def run():
        uid = u["id"]
        last = db.q("SELECT game_id AS room, MAX(created) AS t FROM chat WHERE game_id LIKE ? OR game_id LIKE ? GROUP BY game_id ORDER BY t DESC LIMIT 100",
                    (f"dm:{uid}:%", f"dm:%:{uid}"))
        unread = unread_for(uid)
        follows, followers = relations(uid)
        out = []
        for r in last:
            ids = r["room"].split(":")[1:]
            other_id = ids[0] if ids[1] == uid else ids[1]
            other = db.one("SELECT * FROM users WHERE id = ?", (other_id,))
            msg = db.one("SELECT user_id, kind, text FROM chat WHERE game_id = ? AND created = ?", (r["room"], r["t"]))
            if not other or not msg:
                continue
            preview = msg["text"] if msg["kind"] == "text" else {"image": "📷 Picture", "voice": "🎤 Voice message"}.get(msg["kind"], "removed")
            out.append({"user": card(other, uid, follows, followers), "last": r["t"], "unread": unread.get(r["room"], 0),
                        "preview": ("You: " if msg["user_id"] == uid else "") + (preview or "")[:80]})
        return out
    return {"chats": await run_in_threadpool(run)}


@router.get("/api/dm/unread")
async def unread_count(request: Request):
    u = await need_user(request)
    return {"unread": sum((await run_in_threadpool(unread_for, u["id"])).values())}


# ---------------------------------------------------------------- sockets
@router.websocket("/ws/me")
async def me_socket(ws: WebSocket):
    """Notifications for one person on any page: new direct messages, incoming calls, new followers."""
    u = await run_in_threadpool(user_from_token, ws.cookies.get("sid"))
    await ws.accept()
    if not u:
        await ws.close()
        return
    USER_SOCKS.setdefault(u["id"], set()).add(ws)
    try:
        await ws.send_json({"t": "unread", "n": sum((await run_in_threadpool(unread_for, u["id"])).values())})
        while True:
            await ws.receive_text()      # pings only
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        socks = USER_SOCKS.get(u["id"], set())
        socks.discard(ws)
        if not socks:
            USER_SOCKS.pop(u["id"], None)


@router.websocket("/ws/dm/{name}")
async def dm_socket(ws: WebSocket, name: str):
    u = await run_in_threadpool(user_from_token, ws.cookies.get("sid"))
    await ws.accept()
    if not u:
        await ws.send_json({"t": "error", "msg": "Please log in"})
        await ws.close()
        return
    try:
        rid = await room_with(u, name)
    except HTTPException as e:
        await ws.send_json({"t": "error", "msg": e.detail})
        await ws.close()
        return
    other = await run_in_threadpool(user_by_name, name)
    room = ROOMS.setdefault(rid, {"socks": {}, "ring": None})
    room["socks"][ws] = u["id"]

    async def presence():
        here = set(room["socks"].values())
        for w in list(room["socks"]):
            try:
                await w.send_json({"t": "presence", "here": other["id"] in here if room["socks"][w] == u["id"] else u["id"] in here})
            except Exception:  # noqa: BLE001
                pass
    await ws.send_json({"t": "chat_history", "msgs": await run_in_threadpool(chat_history, rid)})
    await run_in_threadpool(mark_read, u["id"], rid)
    await notify(u["id"], {"t": "unread", "n": sum((await run_in_threadpool(unread_for, u["id"])).values())})
    ring = room["ring"]
    if ring and ring["from"] != u["id"] and now_ms() - ring["at"] < RING_MS:   # a call is waiting for you
        await ws.send_json({"t": "rtc", "data": {"type": "ring", "video": ring["video"]}})
    await presence()
    rate = []
    try:
        while True:
            msg = await ws.receive_json()
            t = msg.get("t")
            if t == "ping":
                continue
            if t == "read":
                await run_in_threadpool(mark_read, u["id"], rid)
                continue
            if t == "rtc":
                data = msg.get("data")
                if not isinstance(data, dict) or len(json.dumps(data)) > 40_000:
                    continue
                now = time.time()
                rate = [x for x in rate if now - x < 10]
                if len(rate) > 200:
                    continue
                rate.append(now)
                kind = data.get("type")
                if kind == "ring":
                    room["ring"] = {"from": u["id"], "video": bool(data.get("video")), "at": now_ms()}
                    if other["id"] not in room["socks"].values():   # not in this chat: ring them wherever they are
                        await notify(other["id"], {"t": "call", "from": u["username"], "video": bool(data.get("video"))})
                elif kind in ("ready", "decline", "hangup"):
                    if kind == "hangup" and room["ring"] and other["id"] not in room["socks"].values():
                        await notify(other["id"], {"t": "call_end", "from": u["username"]})
                    room["ring"] = None
                for w, uid in list(room["socks"].items()):
                    if uid != u["id"]:
                        try:
                            await w.send_json({"t": "rtc", "data": data})
                        except Exception:  # noqa: BLE001
                            pass
                continue
            if t == "chat":
                if await run_in_threadpool(blocked_between, u["id"], other["id"]):
                    await ws.send_json({"t": "error", "msg": "You can't message this player"})
                    continue
                out, err = await save_chat(rid, u, msg)
                if err:
                    await ws.send_json({"t": "say", "msg": err})
                if not out:
                    continue
                for w in list(room["socks"]):
                    try:
                        await w.send_json({"t": "chat", "msg": out})
                    except Exception:  # noqa: BLE001
                        pass
                await run_in_threadpool(mark_read, u["id"], rid)
                if other["id"] in room["socks"].values():
                    await run_in_threadpool(mark_read, other["id"], rid)
                else:
                    preview = out["text"] if out["kind"] == "text" else {"image": "📷 Picture", "voice": "🎤 Voice message"}[out["kind"]]
                    n = sum((await run_in_threadpool(unread_for, other["id"])).values())
                    await notify(other["id"], {"t": "dm", "from": u["username"], "preview": (preview or "")[:80], "unread": n})
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        room["socks"].pop(ws, None)
        if room["ring"] and room["ring"]["from"] == u["id"]:        # the caller left: stop the ringing
            room["ring"] = None
            await notify(other["id"], {"t": "call_end", "from": u["username"]})
        if not room["socks"]:
            ROOMS.pop(rid, None)
        else:
            await presence()

