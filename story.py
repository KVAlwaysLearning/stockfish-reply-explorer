"""Story-style coach commentary.

Turns the coach's facts into a short, varied narrative that uses classical piece names
(king's knight, queen's bishop, king's bishop pawn...) and move markers of the form
[[uci|SAN|role|words]]. The page shows each marker as a coloured chip and draws a matching
arrow on the board; the voice reads the words.

Roles: you (your move, orange), best (a better or suggested move, green), engine (Stockfish's
move, blue), threat (a threat, red), plan (a follow-up idea, blue), line (part of a longer line,
drawn only when tapped).
"""
import hashlib
import re

import chess

import coach

MARK_RE = re.compile(r"\[\[([a-h][1-8][a-h][1-8][qrbn]?)\|([^|\]]+)\|(\w+)\|([^\]|]+)\]\]")
VERBS = {
    chess.PAWN: ["steps forward to", "advances to", "marches to", "pushes on to"],
    chess.KNIGHT: ["hops to", "leaps to", "jumps to", "springs to"],
    chess.BISHOP: ["slides to", "glides to", "sweeps to", "takes up its post on"],
    chess.ROOK: ["swings to", "rolls to", "moves across to", "lands on"],
    chess.QUEEN: ["steps out to", "sweeps to", "glides to", "heads for"],
    chess.KING: ["walks to", "steps to", "edges to", "tucks itself onto"],
}
OPEN = {
    "best": ["Lovely!", "That's the one.", "Spot on.", "Exactly what I was hoping you'd find."],
    "excellent": ["Very nice.", "Strong choice.", "Nicely played."],
    "good": ["Good, solid move.", "Sensible.", "A healthy, natural move."],
    "book": ["Straight out of the opening books.", "Textbook stuff.", "A well-trodden path."],
    "inaccuracy": ["Hmm, playable, but not the sharpest.", "Not bad, though there was a little more on offer.",
                   "It works, but it's a touch slow."],
    "mistake": ["Ah, that one hurts a little.", "Careful there, that's a mistake.", "Hmm, I'm afraid that slips."],
    "blunder": ["Oh no, that's a serious slip.", "Ouch, that one could cost you dearly.", "Stop for a second, that's a big one."],
}


def pick(seed, options):
    if not options:
        return ""
    h = int(hashlib.md5(seed.encode()).hexdigest()[:8], 16)
    return options[h % len(options)]


def clean(s):
    return s.replace("|", "/").replace("]", ")").replace("[", "(").replace("**", "")


def move_words(board: chess.Board, move: chess.Move, owner="", seed=""):
    """'king's knight to f3', 'queen's bishop takes the king's knight on f6', 'castles kingside'."""
    p = board.piece_at(move.from_square)
    if p is None:
        return move.uci()
    own = f"{owner} " if owner else ""
    if board.is_castling(move):
        return f"{owner + ' king' if owner else 'king'} castles {'kingside' if board.is_kingside_castling(move) else 'queenside'}"
    name = coach.nick(board, move.from_square)
    to = chess.square_name(move.to_square)
    if board.is_en_passant(move):
        w = f"{own}{name} takes en passant on {to}"
    elif board.is_capture(move):
        victim = coach.nick(board, move.to_square)
        w = f"{own}{name} takes the {victim} on {to}"
    else:
        w = f"{own}{name} to {to}"
    if move.promotion:
        w += f" and becomes a {coach.PNAME[move.promotion]}"
    b = board.copy()
    b.push(move)
    if b.is_checkmate():
        w += ", checkmate"
    elif b.is_check():
        w += ", with check"
    return clean(w)


def mark(board: chess.Board, move: chess.Move, role, owner=""):
    try:
        san = board.san(move)
    except (ValueError, AssertionError):
        san = move.uci()
    return f"[[{move.uci()}|{san}|{role}|{move_words(board, move, owner)}]]"


def line_marks(board: chess.Board, pv, n, first_role="best"):
    """A short line: the first move in first_role, the rest as 'line' markers (drawn when tapped)."""
    b, out = board.copy(), []
    for i, m in enumerate(pv[:n]):
        if m not in b.legal_moves:
            break
        out.append(mark(b, m, first_role if i == 0 else "line"))
        b.push(m)
    return ", then ".join(out)


def narrate(board: chess.Board, move: chess.Move, owner, seed):
    """'Your king's knight hops to f3' without notation, for prose around a marker."""
    p = board.piece_at(move.from_square)
    if board.is_castling(move):
        return f"{owner} king tucks itself away: castling {'kingside' if board.is_kingside_castling(move) else 'queenside'}"
    name = coach.nick(board, move.from_square)
    to = chess.square_name(move.to_square)
    if board.is_capture(move):
        victim = coach.nick(board, move.to_square) if board.piece_at(move.to_square) else "pawn"
        return f"{owner} {name} captures the {victim} on {to}"
    return f"{owner} {name} {pick(seed + 'v', VERBS[p.piece_type])} {to}"


def vp(t):
    """A verb phrase without a leading 'it': 'pins the pawn...', 'is a fork: ...'."""
    t = (t or "").strip().rstrip(".")
    return t[3:] if t.startswith("it ") else t


def tactic_clause(t):
    """'it is a **fork**: ...' -> 'that's a **fork**: ...'; 'it **pins** ...' -> 'which **pins** ...'."""
    t = vp(t)
    return "that's " + t[3:] if t.startswith("is ") else "which " + t


def ideas(bits, n=2):
    bits = [vp(b) for b in (bits or []) if b][:n]
    if not bits:
        return ""
    return bits[0] if len(bits) == 1 else f"{bits[0]}, and {bits[1]}"


def quote_line(r, seed):
    q = r.get("quote")
    if not q:
        return ""
    text, who = q
    lead = pick(seed + "q", ["As the old saying goes", "Remember", "There's a lovely line for this"])
    return f" {lead}: \u201c{text}\u201d ({who})."


# ---------------------------------------------------------------- your move

def review_story(r, board_before: chess.Board, move: chess.Move, after: chess.Board, infos_before, info_after):
    seed = board_before.fen() + move.uci()
    me = board_before.turn
    g = r.get("grade", "good")
    you = mark(board_before, move, "you", "your")
    out = []
    if after.is_checkmate():
        pat = coach.mate_pattern(after)
        out.append(f"Checkmate! {you} ends it." + (f" That's {pat}." if pat else " Beautifully done."))
        return finish(r, " ".join(out))
    out.append(pick(seed, OPEN.get(g, OPEN["good"])))
    does = coach.describe_move(board_before, move)
    sentence = f"You play {you}" + (f", which {ideas(does)}." if does else ", keeping things tidy.")
    out.append(sentence)
    if r.get("opening") and g in ("book", "best", "excellent", "good"):
        out.append(pick(seed + "o", [f"We're now in the {r['opening']['name']}.",
                                     f"This position is known as the {r['opening']['name']}.",
                                     f"Players call this the {r['opening']['name']}."]))
    refute = [m for m in (info_after or {}).get("pv", [])]
    best = infos_before[0] if infos_before else None
    best_move = best["pv"][0] if best and best.get("pv") else None
    bad = g in ("inaccuracy", "mistake", "blunder")
    if bad and refute:
        reply = refute[0]
        t = coach.tactic_of(after, reply, "their")
        rm = mark(after, reply, "threat", "their")
        end = coach.play_line(after, refute, 6)
        drop = coach.balance(board_before, me) - coach.balance(end, me)
        am = coach.mate_of(info_after["score"], me) if info_after.get("score") is not None else None
        if am is not None and am < 0:
            out.append(f"The trouble is {rm}, and the attack on your king becomes unstoppable: checkmate in {-am}.")
        elif t and t[0] not in ("check", "capture"):
            out.append(f"The trouble is the reply {rm}, {tactic_clause(t[1])}.")
        elif drop >= 2:
            out.append(f"The trouble is the reply {rm}: when the dust settles you are about {drop} point{'s' if drop != 1 else ''} down.")
        else:
            out.append(f"Your opponent can answer with {rm} and take over the initiative.")
    if best_move is not None and best_move != move and (bad or g == "good"):
        why = coach.describe_move(board_before, best_move)
        bm = mark(board_before, best_move, "best", "your")
        bt = coach.tactic_of(board_before, best_move)
        if bad:
            lead = pick(seed + "b", ["Instead, picture", "A stronger idea was", "What I'd have liked to see was"])
            reason = tactic_clause(bt[1]) if bt and bt[0] not in ("capture", "check") else ("which " + ideas(why) if why else "")
            out.append(f"{lead} {bm}" + (f", {reason}." if reason else "."))
        else:
            out.append(f"Still, {bm} was a touch more precise" + (f": it {vp(why[0])}." if why else "."))
    sit = r.get("situation") or []
    if sit and bad:
        out.append(sit[0])
    text = " ".join(out) + (quote_line(r, seed) if bad or g == "good" else "")
    return finish(r, text)


# ---------------------------------------------------------------- Stockfish's move

def engine_story(r, before: chess.Board, move: chess.Move, after: chess.Board, infos_after, threat_info):
    seed = before.fen() + move.uci()
    em = mark(before, move, "engine", "its")
    does = coach.describe_move(before, move, own="its", opp="your")
    lead = pick(seed, ["Stockfish answers with", "Here comes", "The engine replies with", "Stockfish chooses"])
    out = [f"{lead} {em}." + (f" The idea: it {ideas(does)}." if does else "")]
    them = before.turn
    if after.is_check():
        out.append("You're in check, so that comes first: move the king, block, or capture the checking piece.")
    else:
        nb = coach.flipped(after)
        if threat_info and threat_info.get("pv"):
            tm = threat_info["pv"][0]
            if tm in nb.legal_moves:
                t_mate = coach.mate_of(threat_info["score"], them)
                gain = coach.balance(coach.play_line(nb, threat_info["pv"], 4), them) - coach.balance(nb, them)
                tt = coach.tactic_of(nb, tm, "its")
                tk = mark(nb, tm, "threat", "its")
                if t_mate is not None and t_mate > 0:
                    out.append(f"Danger: it is threatening checkmate, starting with {tk}. Stop that before anything else.")
                elif gain >= 1:
                    what = tactic_clause(tt[1]) if tt else f"which would win about {gain} point{'s' if gain != 1 else ''}"
                    out.append(pick(seed + "t", ["Watch out:", "Careful:", "Look closely:"]) + f" it now threatens {tk}, {what}.")
        sneaky = None
        main = threat_info["pv"][0] if threat_info and threat_info.get("pv") else None
        for m in nb.legal_moves:
            if m == main:
                continue
            tt = coach.tactic_of(nb, m, "its")
            if tt and tt[0] in ("fork", "skewer", "double"):
                sneaky = (m, tt)
                break
        if sneaky and len(out) < 3:
            m, tt = sneaky
            txt = tactic_clause(tt[1]).replace("that's a", "that would be a")
            out.append(f"There's a sneaky idea in the air too: {mark(nb, m, 'threat', 'its')}, {txt}.")
        if len(out) == 1:
            out.append(pick(seed + "f", ["No direct threat, so you have a free hand: develop, castle, or start a plan of your own.",
                                         "Nothing urgent for now. Use the time to improve your worst-placed piece.",
                                         "No immediate danger, so this is a good moment to bring another piece into play."]))
    pv = (infos_after[0].get("pv") if infos_after else None) or []
    if len(pv) >= 2 and pv[0] in after.legal_moves:
        b = after.copy()
        b.push(pv[0])
        if pv[1] in b.legal_moves:
            d = coach.describe_move(b, pv[1], own="its", opp="your")
            if d:
                out.append(f"Its plan after that is {mark(b, pv[1], 'plan', 'its')}, which {vp(d[0])}.")
    sit = r.get("situation") or []
    if sit:
        out.append(sit[0])
    return finish(r, " ".join(out))


# ---------------------------------------------------------------- suggestions

def suggest_story(r, board: chess.Board, infos):
    seed = board.fen() + "s"
    me = board.turn
    out = [pick(seed, ["Let's look at this together.", "Here's how I see the position.", "Let me paint the picture."])]
    sit = r.get("situation") or []
    if sit:
        out.append(sit[0])
    good = [x for x in infos if x.get("pv")][:3]
    for i, info in enumerate(good):
        m = info["pv"][0]
        d = coach.describe_move(board, m)
        mk = mark(board, m, "best", "your")
        mate = coach.mate_of(info["score"], me)
        if i == 0:
            if mate is not None and mate > 0:
                out.append(f"My favourite is {mk}: it leads to checkmate in {mate}.")
            else:
                out.append(f"My favourite is {mk}" + (f": it {ideas(d)}." if d else "."))
        elif i == 1:
            out.append(f"{mk} is a good alternative" + (f", as it {vp(d[0])}." if d else "."))
        else:
            out.append(f"You could also consider {mk}.")
    cands = r.get("candidates") or []
    for i, info in enumerate(good):
        if i < len(cands):
            cands[i]["story"] = candidate_story(board, info, cands[i], i, seed)
    return finish(r, " ".join(out))


BOLD = re.compile(r"\*\*([^*]+)\*\*")


def marks_for_bold(text, board, role, owner):
    """Turn **SAN** inside the coach's notes into move markers played on board; other bold stays plain."""
    def sub(m):
        try:
            mv = board.parse_san(m.group(1))
        except ValueError:
            return m.group(1)
        return mark(board, mv, role, owner)
    return BOLD.sub(sub, text)


def candidate_story(board: chess.Board, info, cand, i, seed):
    """A short spoken story about one suggested move: what it does, the catch, and how it may go."""
    me = board.turn
    m = info["pv"][0]
    after = board.copy()
    after.push(m)
    mk = mark(board, m, "best", "your")
    lead = ["My first choice is", "A second idea is", "A third option is"][min(i, 2)]
    out = []
    mate = coach.mate_of(info["score"], me)
    d = coach.describe_move(board, m)
    t = coach.tactic_of(board, m)
    if mate is not None and mate > 0:
        out.append(f"{lead} {mk}. It forces checkmate in {mate}, so look no further!")
    elif t and t[0] not in ("capture", "check"):
        out.append(f"{lead} {mk}, {tactic_clause(t[1])}.")
    else:
        out.append(f"{lead} {mk}" + (f", which {ideas(d)}." if d else ". It's a calm, useful move."))
    cons = [c for c in (cand.get("cons") or []) if not c.startswith("No real drawback")]
    if cons:
        con = marks_for_bold(cons[0], after, "threat", "their").rstrip(".")
        out.append(pick(seed + str(i) + "c", ["The catch:", "Keep in mind:", "One thing to watch:"]) + f" {con[0].lower() + con[1:]}.")
    else:
        out.append(pick(seed + str(i) + "n", ["I don't see a real downside.", "It's safe: no real drawback.", "There's no real risk in it."]))
    pv = info.get("pv") or []
    if len(pv) >= 3:
        b = after.copy()
        if pv[1] in b.legal_moves:
            reply = mark(b, pv[1], "line", "their")
            b.push(pv[1])
            if pv[2] in b.legal_moves:
                out.append(f"A likely way it goes: they answer {reply}, and you follow with {mark(b, pv[2], 'line', 'your')}.")
    ev = cand.get("eval_text")
    if ev:
        out.append(f"After that, {ev[0].lower() + ev[1:]}.")
    return re.sub(r"\s+", " ", " ".join(out)).strip()


def finish(r, text):
    text = re.sub(r"\s+", " ", text).strip()
    r["story"] = text
    r["summary"] = text
    r["say"] = say(text)
    return r


def say(text):
    """Words for the voice: markers become their words, quotes kept, notation removed."""
    t = MARK_RE.sub(lambda m: m.group(4), text)
    t = t.replace("**", "")
    t = re.sub(r"\(([A-E]\d\d)\)", "", t)
    t = re.sub(r"\s+", " ", t).strip()
    return re.sub(r"(^|[.!?]\s+)([a-z])", lambda m: m.group(1) + m.group(2).upper(), t)


def marks_in(text):
    return [m.group(0) for m in MARK_RE.finditer(text or "")]
