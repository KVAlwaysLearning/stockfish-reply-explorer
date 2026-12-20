"""Optional AI narration: a free language-model API rewrites the coach's story so it reads
like a human coach talking. It only restyles: every fact and every move marker comes from
the engine-based story, and the result is rejected unless it keeps all the markers and adds
no chess moves of its own. With no key, or when the free quota runs out, the built-in story
is used unchanged.

Environment variables (set them only in Render, never in the notebook):
  GROQ_API_KEY    free key from console.groq.com (no card needed)
  GEMINI_API_KEY  free key from aistudio.google.com (used if there is no Groq key)
  AI_MODEL        optional model name override
  AI_DAILY_LIMIT  most AI rewrites per day (default 400)
"""
import asyncio
import datetime as _dt
import json
import os
import re
import time
import urllib.error
import urllib.request

import story

GROQ_KEY = os.environ.get("GROQ_API_KEY", "").strip()
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
MODEL = os.environ.get("AI_MODEL", "").strip()
DAILY = int(os.environ.get("AI_DAILY_LIMIT", "400") or 400)
STATE = {"day": None, "used": 0, "pause_until": 0.0, "last_error": None, "ok": 0}

SYSTEM = (
    "You are a warm, encouraging chess coach talking to a learner during a game. "
    "Rewrite the coach's note so it sounds like a friendly human storyteller: vivid, natural, "
    "with short sentences that are easy to listen to. Rules: keep every marker written like "
    "[[...]] exactly as it is, character for character, each one exactly once, and keep them in "
    "a sentence that still makes sense around their words. Do not add any chess move, square "
    "or piece fact that is not already in the note, and never write chess notation outside the "
    "markers. Keep any quotation and who said it. Use at most 4 to 6 sentences and about 110 words. "
    "Reply with the rewritten note only, no title, no lists, no markdown."
)
SAN_OUTSIDE = re.compile(r"(?<![\w\[|])(?:[KQRBN][a-h]?[1-8]?x?[a-h][1-8]|O-O(?:-O)?|[a-h]x[a-h][1-8])(?![\w\]])")


def enabled():
    return bool(GROQ_KEY or GEMINI_KEY)


def status():
    return {"enabled": enabled(), "provider": "groq" if GROQ_KEY else "gemini" if GEMINI_KEY else None,
            "used_today": STATE["used"], "limit": DAILY, "ok": STATE["ok"], "last_error": STATE["last_error"]}


def _post(url, body, headers, timeout=6):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json", **headers})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode())


def _groq(text):
    model = MODEL or "openai/gpt-oss-20b"
    body = {"model": model, "temperature": 0.8, "max_completion_tokens": 900,
            "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": text}]}
    if "gpt-oss" in model:
        body["reasoning_effort"] = "low"
        body["include_reasoning"] = False
    out = _post("https://api.groq.com/openai/v1/chat/completions", body, {"Authorization": f"Bearer {GROQ_KEY}"})
    return out["choices"][0]["message"]["content"]


def _gemini(text):
    model = MODEL or "gemini-2.5-flash-lite"
    body = {"systemInstruction": {"parts": [{"text": SYSTEM}]},
            "contents": [{"role": "user", "parts": [{"text": text}]}],
            "generationConfig": {"temperature": 0.8, "maxOutputTokens": 600}}
    out = _post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent", body,
                {"x-goog-api-key": GEMINI_KEY})
    return "".join(p.get("text", "") for p in out["candidates"][0]["content"]["parts"])


def valid(original, new):
    """The rewrite must keep exactly the same markers and add no notation of its own."""
    if not new or len(new) > 1200:
        return False
    if sorted(story.marks_in(original)) != sorted(story.marks_in(new)):
        return False
    bare = story.MARK_RE.sub(" ", new)
    if "[[" in bare or "]]" in bare or SAN_OUTSIDE.search(bare):
        return False
    return True


def tidy(text):
    t = text.replace("**", "").replace("__", "").strip().strip('"').strip()
    t = re.sub(r"^\s*(?:Coach(?: \w+)?|Here(?:'s| is) (?:the|a|your) rewrit\w* \w+)\s*:\s*", "", t, flags=re.I)
    return re.sub(r"\s+", " ", t).strip()


def rewrite(text):
    """Blocking call; returns the AI version or None."""
    today = _dt.date.today().isoformat()
    if STATE["day"] != today:
        STATE.update(day=today, used=0)
    if not enabled() or STATE["used"] >= DAILY or time.time() < STATE["pause_until"]:
        return None
    if not story.marks_in(text) and len(text) < 40:
        return None
    STATE["used"] += 1
    try:
        out = _groq(text) if GROQ_KEY else _gemini(text)
    except urllib.error.HTTPError as e:
        STATE["last_error"] = f"HTTP {e.code}"
        if e.code in (429, 503):
            STATE["pause_until"] = time.time() + 600     # quota or busy: rest for 10 minutes
        elif e.code in (400, 401, 403, 404):
            STATE["pause_until"] = time.time() + 3600    # bad key or model: don't hammer it
        return None
    except Exception as e:  # noqa: BLE001
        STATE["last_error"] = type(e).__name__
        return None
    out = tidy(out or "")
    if not valid(text, out):
        STATE["last_error"] = "rewrite rejected (changed the moves)"
        return None
    STATE["ok"] += 1
    STATE["last_error"] = None
    return out


async def polish(r):
    """Replace r's story with the AI version when that works. Returns True if it changed."""
    text = r.get("story")
    if not text or not enabled():
        return False
    try:
        new = await asyncio.wait_for(asyncio.to_thread(rewrite, text), timeout=float(os.environ.get("AI_TIMEOUT", "6")))
    except (asyncio.TimeoutError, Exception):  # noqa: BLE001
        return False
    if not new or new == text:
        return False
    r["plain_story"] = text
    story.finish(r, new)
    r["ai"] = True
    return True
