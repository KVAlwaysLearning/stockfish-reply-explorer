"""Jackaroo rules engine: board, cards, legal moves, bots and learn-mode advice.

Rules (agreed rule sheet, Dec 2026):
- 2, 4 or 6 players; equal teams: 1v1, 2v2 (partners opposite), 2v2v2 (partners opposite) or 3v3 (alternating).
- 19 holes per player on a shared ring; each player has 4 marbles waiting, a start hole where marbles come out,
  and a home column of 4 holes. The home entry is two holes before the start hole (entry, gap, start): a marble on
  the gap hole has passed its entry and must go round again. Going back 4 from the start hole is the shortcut home.
- Free-for-all: 4 or 6 players, everyone on their own.
- 4 cards each per deal, one card per turn; a player with no playable card burns one. 6 players use two decks.
- Basic: A out/1/11, K out, Q 12, J swap own marble with another ring marble, 7 (splittable), 4 back, rest forward.
- Complex: K out or 13 killing everything it passes, red Q 12, black Q next player discards one (picked face down),
  red J 11, black J swap, 10 move 10 or next player loses their turn (and one random card), 5 moves any marble.
- Landing on a marble sends it to its graveyard. A marble on its own base can't be passed, landed on, swapped or
  moved. You can't pass or land on your own marbles. Safe holes take exact counts with no jumping; a marble in the
  safe holes may only move further in (exact count), so an early marble never locks the others out.
- Normal game: first team with every marble safe wins. Quick: every team member needs 1 safe marble (Basic) or
  2 (Complex). When a player is done, they play their cards for their teammates' marbles.

Positions: -1 graveyard, 0..N-1 ring hole, 1000+k safe hole k (0 = first, 3 = deepest).
"""
import random

SEG = 19
SAFE0 = 1000                 # safe hole k is stored as SAFE0 + k
SAFE = 4
RANKS = ["A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"]
SUITS = ["S", "H", "D", "C"]          # spades, hearts, diamonds, clubs
RED = {"H", "D"}
LAYOUTS = {                          # teams by seat (seats go clockwise)
    "1v1": [[0], [1]],
    "2v2": [[0, 2], [1, 3]],
    "2v2v2": [[0, 3], [1, 4], [2, 5]],
    "3v3": [[0, 2, 4], [1, 3, 5]],
    "ffa4": [[0], [1], [2], [3]],
    "ffa6": [[0], [1], [2], [3], [4], [5]],
}
PLAYERS = {"1v1": 2, "2v2": 4, "2v2v2": 6, "3v3": 6, "ffa4": 4, "ffa6": 6}
COLORS = ["#e5484d", "#3e8ef7", "#30a46c", "#f5c518", "#8e4ec6", "#f76b15"]
COLOR_NAMES = ["Red", "Blue", "Green", "Yellow", "Purple", "Orange"]
VALUE = {"A": 1, "J": 11, "Q": 12, "K": 13}


def rank(c):
    return c.split("#")[0][:-1]


def suit(c):
    return c.split("#")[0][-1]


def red(c):
    return suit(c) in RED


def card_name(c):
    r, s = rank(c), suit(c)
    names = {"A": "Ace", "J": "Jack", "Q": "Queen", "K": "King"}
    return f"{names.get(r, r)} of {dict(S='spades', H='hearts', D='diamonds', C='clubs')[s]}"


def new_deck(n_decks, rng):
    d = [f"{r}{s}#{k}" for k in range(n_decks) for s in SUITS for r in RANKS]
    rng.shuffle(d)
    return d


# ---------------------------------------------------------------- state
def new_game(layout="2v2", mode="basic", quick=False, seed=None):
    rng = random.Random(seed)
    n = PLAYERS[layout]
    st = {
        "layout": layout, "mode": mode, "quick": bool(quick), "n": n, "ring": SEG * n,
        "pos": [-1] * (4 * n), "deck": new_deck(2 if n == 6 else 1, rng), "discard": [],
        "hands": [[] for _ in range(n)], "dealer": rng.randrange(n), "turn": None, "deal_no": 0,
        "log": [], "winner": None, "plies": 0, "played": [0] * n, "seed": rng.randrange(1 << 30),
    }
    deal(st)
    return st


def rng_of(st):
    r = random.Random(st["seed"] + st["plies"] * 7919)
    return r


def deal(st):
    n = st["n"]
    need = 4 * n
    if len(st["deck"]) < need:
        pool = st["deck"] + st["discard"]
        rng_of(st).shuffle(pool)
        st["deck"], st["discard"] = pool, []
    st["dealer"] = (st["dealer"] + 1) % n if st["deal_no"] else st["dealer"]
    for _ in range(4):
        for i in range(n):
            st["hands"][(st["dealer"] + 1 + i) % n].append(st["deck"].pop())
    st["deal_no"] += 1
    st["turn"] = (st["dealer"] + 1) % n


def team_of(st, seat):
    for t, seats in enumerate(LAYOUTS[st["layout"]]):
        if seat in seats:
            return t
    return None


def base_of(st, seat):
    return seat * SEG


def owner(m):
    return m // 4


def rel(st, m, p):
    """Steps from the marble owner's base to ring hole p."""
    return (p - base_of(st, owner(m))) % st["ring"]


def safe_count(st, seat):
    return sum(1 for m in range(seat * 4, seat * 4 + 4) if st["pos"][m] >= SAFE0)


def target(st):
    if not st["quick"]:
        return 4
    return 2 if st["mode"] == "complex" else 1


def done(st, seat):
    """A player who has reached the goal plays for their teammates."""
    return safe_count(st, seat) >= target(st)


def controlled(st, seat):
    """Marbles this player moves: their own, or their unfinished teammates' once they're done."""
    if not done(st, seat):
        return list(range(seat * 4, seat * 4 + 4))
    t = team_of(st, seat)
    out = []
    for s in LAYOUTS[st["layout"]][t]:
        if s != seat and not done(st, s):
            out += list(range(s * 4, s * 4 + 4))
    return out


def at(st, p):
    """Marble on ring hole p, or None."""
    if p < 0 or p >= SAFE0:
        return None
    for m, q in enumerate(st["pos"]):
        if q == p:
            return m
    return None


def blocker(st, p):
    """A marble sitting on its own base: nobody can pass or land on it."""
    m = at(st, p)
    return m is not None and p == base_of(st, owner(m))


# ---------------------------------------------------------------- single-marble moves
def walk(st, m, steps, kill_passed=False, allow_safe=True):
    """Move marble m forward (steps>0) or backward (steps<0). Returns (new_pos, killed) or None if illegal."""
    p = st["pos"][m]
    if p < 0:
        return None
    me = owner(m)
    if p >= SAFE0:            # inside the safe holes: only further in, exact count, no jumping
        if steps <= 0 or not allow_safe:
            return None
        k = p - SAFE0 + steps
        if k >= SAFE:
            return None
        taken = [st["pos"][x] for x in range(me * 4, me * 4 + 4) if x != m]
        if any(SAFE0 + j in taken for j in range(p - SAFE0 + 1, k + 1)):
            return None
        return SAFE0 + k, []
    N = st["ring"]
    killed = []
    if steps < 0:
        cur = p
        for i in range(-steps):
            cur = (cur - 1) % N
            o = at(st, cur)
            last = i == -steps - 1
            if o is not None and o != m:
                if blocker(st, cur) or owner(o) == me:
                    return None
                if last:
                    killed.append(o)
        return cur, killed
    E = N - 2                  # home entry: two holes before the start hole
    r = rel(st, m, p)
    if r == N - 1:             # on the gap hole: already past the entry, needs another round
        r = -1
    end = r + steps
    if not allow_safe:         # someone else's marble (a 5 played by an opponent) never goes into this home
        end = -10 ** 6
    elif end > E + SAFE:
        return None
    ring_steps = steps if end <= E else E - r
    cur = p
    for i in range(ring_steps):
        cur = (cur + 1) % N
        o = at(st, cur)
        last = (i == ring_steps - 1) and end <= E
        if o is not None and o != m:
            if blocker(st, cur) or owner(o) == me:
                return None
            if last or kill_passed:
                killed.append(o)
    if end <= E:
        return cur, killed
    # home holes: exact, empty, no jumping
    k = end - E - 1
    for j in range(k + 1):
        if (SAFE0 + j) in [st["pos"][x] for x in range(me * 4, me * 4 + 4) if x != m]:
            return None
    return SAFE0 + k, killed


def can_swap(st, m):
    p = st["pos"][m]
    return 0 <= p < SAFE0 and not blocker(st, p)


# ---------------------------------------------------------------- legal moves
def card_options(st, card):
    """What a card can do in this mode (for learn mode and the move generator)."""
    r, cx = rank(card), st["mode"] == "complex"
    if r == "A":
        return ["out", 1, 11]
    if r == "K":
        return ["out", "k13"] if cx else ["out"]
    if r == "Q":
        return ["discard"] if (cx and not red(card)) else [12]
    if r == "J":
        return [11] if (cx and red(card)) else ["swap"]
    if r == "10":
        return [10, "skip"] if cx else [10]
    if r == "7":
        return ["seven"]
    if r == "4":
        return [-4]
    if r == "5":
        return ["any5"]
    return [int(r)]


def next_seat(st, seat):
    n = st["n"]
    for i in range(1, n):
        s = (seat + i) % n
        if st["hands"][s]:
            return s
    return None


def legal_moves(st, seat):
    """Every legal play for seat. Each move is a dict the server can apply and the page can show."""
    hand = st["hands"][seat]
    out = []
    mine = controlled(st, seat)
    for ci, card in enumerate(hand):
        for opt in card_options(st, card):
            out += _moves_for(st, seat, ci, card, opt, mine)
    return out


def _moves_for(st, seat, ci, card, opt, mine):
    mv = []
    base = lambda m: {"card": ci, "c": card}  # noqa: E731
    if opt == "out":
        seen = set()
        for m in mine:
            if st["pos"][m] == -1 and owner(m) not in seen:
                seen.add(owner(m))
                b = base_of(st, owner(m))
                o = at(st, b)
                if o is not None and owner(o) == owner(m):
                    continue
                mv.append(base(m) | {"kind": "out", "m": m, "kill": [o] if o is not None else []})
        return mv
    if opt == "swap":
        for m in mine:
            if not can_swap(st, m):
                continue
            for o in range(len(st["pos"])):
                if o != m and owner(o) != owner(m) and can_swap(st, o):
                    mv.append(base(m) | {"kind": "swap", "m": m, "o": o})
        return mv
    if opt == "discard":
        t = next_seat(st, seat)
        if t is not None:
            for k in range(len(st["hands"][t])):
                mv.append(base(None) | {"kind": "discard", "target": t, "pick": k})
        return mv
    if opt == "skip":
        t = next_seat(st, seat)
        if t is not None:
            mv.append(base(None) | {"kind": "skip", "target": t})
        return mv
    if opt == "k13":
        for m in mine:
            w = walk(st, m, 13, kill_passed=True)
            if w:
                mv.append(base(m) | {"kind": "move", "m": m, "steps": 13, "to": w[0], "kill": w[1], "king": True})
        return mv
    if opt == "any5":
        my_team = team_of(st, seat)
        for m in range(len(st["pos"])):
            p = st["pos"][m]
            if p < 0 or p >= SAFE0:
                continue
            own_side = m in mine
            if not own_side and blocker(st, p):        # only its owner moves a marble off its start hole
                continue
            w = walk(st, m, 5, allow_safe=team_of(st, owner(m)) == my_team)
            if w:
                mv.append(base(m) | {"kind": "move", "m": m, "steps": 5, "to": w[0], "kill": w[1], "other": not own_side})
        return mv
    if opt == "seven":
        for m in mine:
            w = walk(st, m, 7)
            if w:
                mv.append(base(m) | {"kind": "move", "m": m, "steps": 7, "to": w[0], "kill": w[1]})
        for i, a in enumerate(mine):
            for b in mine:
                if a == b:
                    continue
                for x in range(1, 7):
                    w1 = walk(st, a, x)
                    if not w1:
                        continue
                    tmp = sim(st, [(a, w1[0], w1[1])])
                    if tmp["pos"][b] < 0:
                        continue
                    w2 = walk(tmp, b, 7 - x)
                    if w2:
                        mv.append(base(a) | {"kind": "split", "m": a, "steps": x, "to": w1[0], "kill": w1[1],
                                             "m2": b, "steps2": 7 - x, "to2": w2[0], "kill2": w2[1]})
        return mv
    steps = opt
    for m in mine:
        w = walk(st, m, steps)
        if w:
            mv.append(base(m) | {"kind": "move", "m": m, "steps": steps, "to": w[0], "kill": w[1]})
    return mv


def sim(st, changes):
    """Copy of the position with marbles moved: [(marble, new_pos, killed_list)]."""
    t = dict(st)
    t["pos"] = list(st["pos"])
    for m, p, killed in changes:
        for k in killed:
            t["pos"][k] = -1
        t["pos"][m] = p
    return t


def burns(st, seat):
    return [{"kind": "burn", "card": i, "c": c} for i, c in enumerate(st["hands"][seat])]


def options(st, seat):
    """Legal plays, or burns when nothing is playable."""
    if st["winner"] is not None or st["turn"] != seat:
        return []
    mv = legal_moves(st, seat)
    return mv if mv else burns(st, seat)


# ---------------------------------------------------------------- applying a move
def apply(st, seat, move, rng=None):
    """Play move for seat (it must come from options()). Returns a log line."""
    rng = rng or rng_of(st)
    hand = st["hands"][seat]
    card = hand.pop(move["card"])
    st["discard"].append(card)
    pos = st["pos"]
    k = move["kind"]
    who = COLOR_NAMES[seat]
    text = ""
    if k == "burn":
        text = f"{who} had no move and burned the {card_name(card)}"
    elif k == "out":
        for o in move.get("kill", []):
            pos[o] = -1
        pos[move["m"]] = base_of(st, owner(move["m"]))
        text = f"{who} brought a {COLOR_NAMES[owner(move['m'])].lower()} marble out"
    elif k in ("move", "split"):
        for o in move.get("kill", []):
            pos[o] = -1
        pos[move["m"]] = move["to"]
        if k == "split":
            for o in move.get("kill2", []):
                pos[o] = -1
            pos[move["m2"]] = move["to2"]
        text = f"{who} played the {card_name(card)}"
    elif k == "swap":
        a, b = move["m"], move["o"]
        pos[a], pos[b] = pos[b], pos[a]
        text = f"{who} swapped with a {COLOR_NAMES[owner(b)].lower()} marble"
    elif k == "discard":
        t = move["target"]
        h = st["hands"][t]
        if h:
            st["discard"].append(h.pop(move["pick"] % len(h)))
        text = f"{who} made {COLOR_NAMES[t]} throw away a card"
    elif k == "skip":
        t = move["target"]
        st["skip"] = t
        text = f"{who} made {COLOR_NAMES[t]} lose their next turn"
    kills = (move.get("kill") or []) + (move.get("kill2") or [])
    if kills:
        text += " and knocked out " + ", ".join(COLOR_NAMES[owner(o)].lower() for o in kills)
    st["played"][seat] += 1
    cyc = st.setdefault("cycle", [])
    if seat in cyc:                     # everyone has had a turn: clear the cards on the table
        st["lastc"] = [None] * st["n"]
        cyc.clear()
    cyc.append(seat)
    if k == "burn":
        st["burnt"] = st.get("burnt", 0) + 1
    else:
        st.setdefault("lastc", [None] * st["n"])[seat] = card     # this round's card in front of each player
    st["plies"] += 1
    st["last"] = {"seat": seat, "card": card, "move": move}
    st["log"] = (st["log"] + [text])[-40:]
    check_winner(st)
    if st["winner"] is None:
        advance(st, rng)
    return text


def check_winner(st):
    for t, seats in enumerate(LAYOUTS[st["layout"]]):
        if all(done(st, s) for s in seats):
            st["winner"] = t
            st["turn"] = None
            return t
    return None


def advance(st, rng):
    """Next player's turn; skipped players lose a random card; a new deal when every hand is empty."""
    n = st["n"]
    seat = st["turn"]
    for _ in range(2 * n + 2):
        if not any(st["hands"]):
            deal(st)
            seat = st["turn"]
        else:
            seat = (seat + 1) % n
        if not st["hands"][seat]:
            continue
        if st.get("skip") == seat:
            st["skip"] = None
            h = st["hands"][seat]
            st["discard"].append(h.pop(rng.randrange(len(h))))
            st["log"] = (st["log"] + [f"{COLOR_NAMES[seat]} lost a turn"])[-40:]
            continue
        st["turn"] = seat
        return
    st["turn"] = seat


# ---------------------------------------------------------------- views
def view(st, seat=None, reveal=False):
    """What a player may see: their own hand only (everything after the game ends)."""
    v = {k: st[k] for k in ("layout", "mode", "quick", "n", "ring", "pos", "dealer", "turn", "deal_no", "winner", "plies", "played")}
    v["log"] = st["log"][-12:]
    v["deck_left"] = len(st["deck"])
    v["top"] = st["discard"][-1] if st["discard"] else None
    v["hand_sizes"] = [len(h) for h in st["hands"]]
    v["hand"] = st["hands"][seat] if seat is not None else []
    v["teams"] = LAYOUTS[st["layout"]]
    v["target"] = target(st)
    v["last"] = st.get("last")
    v["lastc"] = st.get("lastc") or [None] * st["n"]
    v["burnt"] = st.get("burnt", 0)
    v["home"] = [safe_count(st, s) for s in range(st["n"])]
    if reveal:
        v["hands"] = st["hands"]
    return v


# ---------------------------------------------------------------- bot and advice
def progress(st, m):
    p = st["pos"][m]
    if p < 0:
        return 0.0
    if p >= SAFE0:
        return st["ring"] + 10 + (p - SAFE0) * 2
    r = rel(st, m, p)
    return 3 if r == st["ring"] - 1 else 4 + r


def danger(st, m):
    """How exposed marble m is: opponent marbles 1..13 holes behind it."""
    p = st["pos"][m]
    if p < 0 or p >= SAFE0 or blocker(st, p):
        return 0.0
    me = team_of(st, owner(m))
    N = st["ring"]
    d = 0.0
    for o, q in enumerate(st["pos"]):
        if q < 0 or q >= SAFE0 or team_of(st, owner(o)) == me:
            continue
        dist = (p - q) % N
        if 1 <= dist <= 13:
            d += 1.6 if dist in (1, 2, 3, 5, 6, 8, 9, 10, 11, 12) else 1.0
    return d


def team_value(st, t):
    v = 0.0
    for s in LAYOUTS[st["layout"]][t]:
        for m in range(s * 4, s * 4 + 4):
            v += progress(st, m) - 2.2 * danger(st, m)
            if st["pos"][m] >= SAFE0:
                v += 25
            if st["pos"][m] == base_of(st, s):
                v += 2
        v += 40 * min(safe_count(st, s), target(st))
    return v


def after(st, move):
    t = {k: (list(v) if isinstance(v, list) else v) for k, v in st.items()}
    t["pos"] = list(st["pos"])
    k = move["kind"]
    if k == "out":
        for o in move.get("kill", []):
            t["pos"][o] = -1
        t["pos"][move["m"]] = base_of(st, owner(move["m"]))
    elif k in ("move", "split"):
        for o in move.get("kill", []):
            t["pos"][o] = -1
        t["pos"][move["m"]] = move["to"]
        if k == "split":
            for o in move.get("kill2", []):
                t["pos"][o] = -1
            t["pos"][move["m2"]] = move["to2"]
    elif k == "swap":
        a, b = move["m"], move["o"]
        t["pos"][a], t["pos"][b] = t["pos"][b], t["pos"][a]
    return t


def card_keep_value(st, seat, card):
    """How much it hurts to give up this card now."""
    r = rank(card)
    in_grave = sum(1 for m in controlled(st, seat) if st["pos"][m] == -1)
    v = 0.0
    if r in ("A", "K"):
        v += 6 + 4 * in_grave
    if r == "4":
        v += 3
    if r == "7":
        v += 3
    if r in ("J", "5"):
        v += 2
    return v


def score(st, seat, move, cache=None):
    me = team_of(st, seat)
    cache = cache if cache is not None else {}
    tv = lambda x: cache.setdefault(x, team_value(st, x))  # noqa: E731
    if move["kind"] == "burn":
        return -card_keep_value(st, seat, move["c"]) - 0.1 * VALUE.get(rank(move["c"]), 0)
    t = after(st, move)
    if move["kind"] in ("discard", "skip"):
        tgt = move["target"]
        gain = 6 if team_of(st, tgt) != me else -8
        return gain - card_keep_value(st, seat, move["c"]) + (0.2 * move.get("pick", 0) if move["kind"] == "discard" else 0)
    mine = team_value(t, me) - tv(me)
    others = sum(team_value(t, x) - tv(x) for x in range(len(LAYOUTS[st["layout"]])) if x != me)
    return mine - 0.9 * others - card_keep_value(st, seat, move["c"])


def best(st, seat, rng=None):
    opts = options(st, seat)
    if not opts:
        return None
    rng = rng or rng_of(st)
    cache = {}
    scored = sorted(((score(st, seat, m, cache) + rng.random() * 0.01, i) for i, m in enumerate(opts)), reverse=True)
    return opts[scored[0][1]]


def explain_card(st, card):
    """Plain words for what a card does in this game's mode."""
    r, cx = rank(card), st["mode"] == "complex"
    if r == "A":
        return "Ace: bring a marble out onto your start hole, or move a marble 1 or 11."
    if r == "K":
        return ("King: bring a marble out, or move 13 and knock out every marble it passes." if cx
                else "King: bring a marble out onto your start hole.")
    if r == "Q":
        if cx and not red(card):
            return "Black Queen: the next player throws away one card. You pick it face down."
        return "Queen: move 12."
    if r == "J":
        if cx and red(card):
            return "Red Jack: move 11."
        return "Jack: swap one of your marbles with another player's marble (not one on its start hole or in a home)."
    if r == "10":
        return "10: move 10, or make the next player lose their turn (and a random card)." if cx else "10: move 10."
    if r == "7":
        return "7: move 7, or split it between two marbles (for example 4 and 3)."
    if r == "4":
        return "4: move a marble 4 backwards. From your start hole this is the shortcut: it lands 2 holes behind your home entry."
    if r == "5":
        return "5: move any marble 5, any colour. It can knock out; it takes your own or a teammate's marble home, never an opponent's."
    return f"{r}: move {r}."


def describe(st, seat, move):
    """Why a play is good, in a short sentence (learn mode)."""
    k = move["kind"]
    c = card_name(move["c"])
    if k == "burn":
        return f"Nothing is playable, so burn the {c} (the card you'll miss least)."
    if k == "discard":
        return f"Play the {c}: {COLOR_NAMES[move['target']]} loses a card they might need."
    if k == "skip":
        return f"Play the {c} to make {COLOR_NAMES[move['target']]} lose their turn."
    bits = []
    t = after(st, move)
    if k == "out":
        bits.append("bring a marble out onto your start hole, where nobody can touch it")
    if k == "swap":
        bits.append(f"swap places with a {COLOR_NAMES[owner(move['o'])].lower()} marble to jump ahead")
    if k in ("move", "split"):
        ms = [(move["m"], move["to"])] + ([(move["m2"], move["to2"])] if k == "split" else [])
        for m, to in ms:
            name = COLOR_NAMES[owner(m)].lower()
            who = "your" if owner(m) == seat else (f"your teammate's {name}" if team_of(st, owner(m)) == team_of(st, seat) else f"the {name}")
            if to >= SAFE0:
                bits.append(f"take {who} marble into home hole {to - SAFE0 + 1}")
            elif move.get("other"):
                bits.append(f"push {who} marble {move['steps']} holes")
            elif move["steps"] < 0:
                bits.append(f"move {who} marble back 4, close to its home")
            else:
                bits.append(f"move {who} marble {move['steps'] if m == move['m'] else move['steps2']}")
    kills = (move.get("kill") or []) + (move.get("kill2") or [])
    mine = team_of(st, seat)
    foes = [o for o in kills if team_of(st, owner(o)) != mine]
    friends = [o for o in kills if team_of(st, owner(o)) == mine]
    if foes:
        bits.append("knock out " + " and ".join(COLOR_NAMES[owner(o)].lower() for o in foes))
    if friends:
        bits.append("but it knocks out your own team's marble")
    moved = [move.get("m"), move.get("m2")]
    safer = [m for m in moved if m is not None and danger(st, m) > danger(t, m) + 0.5]
    riskier = [m for m in moved if m is not None and t["pos"][m] < SAFE0 and danger(t, m) > danger(st, m) + 0.5]
    if safer:
        bits.append("and get out of danger")
    if riskier:
        bits.append("though it lands where opponents can reach it")
    keep = [x for x in st["hands"][seat] if x != move["c"] and rank(x) in ("A", "K")]
    tail = f" Keep the {card_name(keep[0])} for bringing marbles out." if keep and k != "out" else ""
    plain = [b for b in bits if not b.startswith(("and ", "but ", "though "))]
    extra = [b for b in bits if b.startswith(("and ", "but ", "though "))]
    main = plain[0] if len(plain) == 1 else ", ".join(plain[:-1]) + " and " + plain[-1] if plain else "move"
    return f"Play the {c} to {main}" + "".join((", " if e.startswith("though") else " ") + e for e in extra) + "." + tail


def advice(st, seat, n=3):
    """The best few plays with reasons, for learn mode."""
    opts = options(st, seat)
    cache = {}
    scored = sorted(((score(st, seat, m, cache), i) for i, m in enumerate(opts)), reverse=True)
    out, seen = [], set()
    for sc, i in scored:
        m = opts[i]
        key = (m["kind"], rank(m["c"]) + ("r" if red(m["c"]) else "b"), m.get("m"), m.get("steps"), m.get("o"), m.get("m2"))
        if key in seen:
            continue
        seen.add(key)
        out.append({"move": m, "index": i, "why": describe(st, seat, m), "score": round(sc, 1)})
        if len(out) >= n:
            break
    return out
