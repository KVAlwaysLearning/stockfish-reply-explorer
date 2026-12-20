"""The coach: reviews a learner's move the way a chess teacher would.

For each move it compares Stockfish's view before and after, grades the move, explains what went
wrong (or right), shows the better move with a likely continuation and where it leads, names
tactics and classic patterns, the opening (from the Lichess CC0 openings list, ECO codes), and
adds a principle or a short saying from chess literature when it fits.

Text uses **bold** markers; the page turns them into bold and escapes everything else.
"""
import os

import chess
import chess.engine

VAL = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 0}
PNAME = {chess.PAWN: "pawn", chess.KNIGHT: "knight", chess.BISHOP: "bishop", chess.ROOK: "rook",
         chess.QUEEN: "queen", chess.KING: "king"}
SIDE = {chess.WHITE: "White", chess.BLACK: "Black"}
MATE = 100_000

# --------------------------------------------------------------------------- openings (ECO)
OPENINGS: dict = {}


def load_openings(path=None):
    path = path or os.path.join(os.path.dirname(os.path.abspath(__file__)), "openings.tsv")
    if not os.path.exists(path):
        print("openings.tsv missing: no opening names", flush=True)
        return
    for line in open(path, encoding="utf-8").read().splitlines()[1:]:
        try:
            eco, name, pgn = line.split("\t")
            b = chess.Board()
            for tok in pgn.split():
                if not tok[0].isdigit():
                    b.push_san(tok)
            OPENINGS[b.epd()] = (eco, name)
        except ValueError:
            continue
    print(f"Opening names loaded: {len(OPENINGS)}", flush=True)


def opening_of(board: chess.Board):
    """Deepest named opening along the game so far."""
    b, found = chess.Board(), None
    if b.epd() in OPENINGS:
        found = OPENINGS[b.epd()]
    for m in board.move_stack:
        b.push(m)
        if b.epd() in OPENINGS:
            found = OPENINGS[b.epd()]
    return found


# --------------------------------------------------------------------------- sayings and principles
QUOTES = {
    "blunder": ("The blunders are all there on the board, waiting to be made.", "often credited to Savielly Tartakower"),
    "better": ("When you see a good move, look for a better one.", "often credited to Emanuel Lasker"),
    "pawns": ("Pawns are the soul of chess.", "François-André Danican Philidor, 1749"),
    "passed": ("Passed pawns must be pushed.", "a classic chess saying"),
    "rim": ("A knight on the rim is dim.", "a classic chess saying"),
    "tarrasch": ("Rooks belong behind passed pawns.", "the Tarrasch rule, after Siegbert Tarrasch"),
    "blockade": ("The passed pawn is a criminal, who should be kept under lock and key.", "Aron Nimzowitsch, My System"),
    "threat": ("The threat is stronger than the execution.", "a famous chess maxim"),
}

PRINCIPLES = {
    "develop": "Opening principle: bring out your knights and bishops first. Every move should add a piece to the game.",
    "queen": "Opening principle: don't bring the queen out early. Enemy pieces attack her with tempo while they develop, and you fall behind.",
    "twice": "Opening principle: avoid moving the same piece twice in the opening unless it wins something; each repeat move is a lost tempo.",
    "castle": "Castle early: it tucks your king away from the centre and connects your rooks.",
    "center": "Control the centre (e4, d4, e5, d5): pieces in the centre reach more squares and support both wings.",
    "fpawn": "Moving the f-pawn early weakens your king: it opens the diagonal to it. This is how Fool's Mate happens.",
    "flank": "Edge pawn moves in the opening (a- and h-pawns) don't help development or the centre.",
    "kingwalk": "Keep the king safe in the opening and middlegame: moving it without castling also gives up the right to castle.",
    "trade": "When you are ahead in material, trade pieces (not pawns): the fewer pieces left, the more your extra material counts.",
    "endking": "In the endgame the king becomes a strong piece: bring it towards the centre.",
    "openfile": "Rooks are strongest on open files, where no pawns block them.",
    "small": "Wilhelm Steinitz's idea: when there is no direct attack, improve your position step by step and collect small advantages.",
}


# --------------------------------------------------------------------------- famous traps
# (name, moves, index of the losing move, note for the side that falls in, note for the side that springs it)
TRAPS = [
    ("Légal Trap", "e4 e5 Nf3 d6 Bc4 Bg4 Nc3 g6 Nxe5 Bxd1 Bxf7+ Ke7 Nd5#", 9,
     "Taking the queen walks into the **Légal Trap** (named after the 18th-century player Legall de Kermeur): Bxf7+ Ke7 Nd5# is checkmate. The knight on e5 was bait.",
     "This is the famous **Légal Trap**: you give up your queen, and the minor pieces mate the king."),
    ("Elephant Trap", "d4 d5 c4 e6 Nc3 Nf6 Bg5 Nbd7 cxd5 exd5 Nxd5 Nxd5 Bxd8 Bb4+ Qd2 Bxd2+ Kxd2 Kxd8", 10,
     "This falls into the **Elephant Trap** of the Queen's Gambit Declined: the knight on f6 only looks pinned. After Nxd5! Bxd8 Bb4+ Black gets the queen back and stays a piece up.",
     "You sprang the **Elephant Trap**: if they take your queen, Bb4+ wins it back and you stay a piece up."),
    ("Blackburne Shilling Gambit", "e4 e5 Nf3 Nc6 Bc4 Nd4 Nxe5 Qg5 Nxf7 Qxg2 Rf1 Qxe4+ Be2 Nf3#", 6,
     "Grabbing e5 falls into the **Blackburne Shilling** trap (named after Joseph Blackburne, who is said to have won shillings with it): Qg5! hits the knight and g2 at once.",
     "This is the **Blackburne Shilling** trap: your queen attacks the knight and g2 together."),
    ("Noah's Ark Trap", "e4 e5 Nf3 Nc6 Bb5 a6 Ba4 d6 d4 b5 Bb3 Nxd4 Nxd4 exd4 Qxd4 c5 Qd5 Be6 Qc6+ Bd7 Qd5 c4", 14,
     "Taking back with the queen falls into the **Noah's Ark Trap**: ...c5 and ...c4 will trap your bishop on b3 behind Black's pawns.",
     "This is the **Noah's Ark Trap**: your queenside pawns can now cage the bishop on b3."),
    ("Englund Gambit Trap", "d4 e5 dxe5 Nc6 Nf3 Qe7 Bf4 Qb4+ Bd2 Qxb2 Bc3 Bb4 Qd2 Bxc3 Qxc3 Qc1#", 10,
     "This walks into the **Englund Gambit Trap**: ...Bb4! pins the bishop, and after the trades ...Qc1# is mate.",
     "This is the **Englund Gambit Trap**: the pin wins material and can end in ...Qc1#."),
    ("Lasker Trap", "d4 d5 c4 e5 dxe5 d4 e3 Bb4+ Bd2 dxe3 Bxb4 exf2+ Ke2 fxg1=N+", 6,
     "This allows the **Lasker Trap** of the Albin Countergambit (named after Emanuel Lasker): ...Bb4+ and ...dxe3 end with a knight promotion on g1.",
     "You set up the **Lasker Trap**: the underpromotion ...fxg1=N+ is the famous finish."),
]


TRAP_SETUP = {
    "Blackburne Shilling Gambit": (5, "This sets the **Blackburne Shilling** trap: if White grabs e5 with Nxe5?, Qg5! wins. But against calm play (Nxd4, or O-O) the knight move just loses time."),
    "Englund Gambit Trap": (1, "This is the **Englund Gambit**, a tricky but unsound gambit known for the trap ...Bb4! and ...Qc1#."),
    "Lasker Trap": (3, "This is the **Albin Countergambit**, which contains the famous **Lasker Trap** if White plays e3 too early."),
}


def trap_note(board_before: chess.Board, move: chess.Move):
    """Return a note if this move completes a famous trap, as the victim or as the trapper."""
    b, sans = chess.Board(), []
    for m in board_before.move_stack + [move]:
        sans.append(b.san(m))
        b.push(m)
    n = len(sans)
    for name, line, fatal, victim, trapper in TRAPS:
        seq = line.split()
        if name in TRAP_SETUP and n == TRAP_SETUP[name][0] + 1 and sans == seq[:n]:
            return name, TRAP_SETUP[name][1]
        if n == fatal + 1 and sans == seq[:n]:
            return name, victim
        if n == fatal + 2 and sans == seq[:n]:
            return name, trapper
    return None


# --------------------------------------------------------------------------- small helpers
def material(board, color):
    return sum(VAL[p.piece_type] for p in board.piece_map().values() if p.color == color)


def balance(board, color):
    return material(board, color) - material(board, not color)


def cp_of(score: chess.engine.PovScore, color):
    return score.pov(color).score(mate_score=MATE)


def mate_of(score: chess.engine.PovScore, color):
    return score.pov(color).mate()


def clamp(v, lim=1500):
    return max(-lim, min(lim, v))


def eval_words(cp, mate=None):
    """Learner's point of view."""
    if mate is not None:
        if mate > 0:
            return f"you have a forced checkmate in {mate}"
        if mate < 0:
            return f"your opponent has a forced checkmate in {-mate}"
    a = abs(cp)
    pawns = f"{a / 100:.1f}"
    if a < 35:
        return "the position is about equal"
    who = "you are" if cp > 0 else "your opponent is"
    if a < 100:
        return f"{who} slightly better (+{pawns} pawns)" if cp > 0 else f"{who} slightly better ({pawns} pawns in their favour)"
    if a < 250:
        return f"{who} better, worth about {round(a / 100)} pawn{'s' if round(a / 100) > 1 else ''}"
    if a < 600:
        return f"{who} clearly better, worth about {round(a / 100)} pawns"
    return "you are winning" if cp > 0 else "you are losing"


def line_san(board: chess.Board, pv, n=6):
    b, out = board.copy(stack=False), []
    for i, m in enumerate(pv[:n]):
        if m not in b.legal_moves:
            break
        num = b.fullmove_number
        if b.turn == chess.WHITE:
            out.append(f"{num}.{b.san(m)}")
        else:
            out.append(f"{num}...{b.san(m)}" if i == 0 else b.san(m))
        b.push(m)
    return " ".join(out)


def play_line(board, pv, n=8):
    b = board.copy(stack=False)
    for m in pv[:n]:
        if m not in b.legal_moves:
            break
        b.push(m)
    return b


def piece_at_name(board, sq):
    p = board.piece_at(sq)
    return f"{PNAME[p.piece_type]} on {chess.square_name(sq)}" if p else chess.square_name(sq)


def en_prise(board: chess.Board, color):
    """Pieces of `color` that can be taken with profit: undefended, or attacked by something cheaper."""
    out = []
    for sq, p in board.piece_map().items():
        if p.color != color or p.piece_type == chess.KING:
            continue
        atk = board.attackers(not color, sq)
        if not atk:
            continue
        cheapest = min(VAL[board.piece_at(a).piece_type] or 99 for a in atk)
        if not board.attackers(color, sq) or cheapest < VAL[p.piece_type]:
            out.append((sq, p, sorted(atk, key=lambda a: VAL[board.piece_at(a).piece_type] or 99)[0]))
    return out


def mate_in_one(board: chess.Board):
    for m in board.legal_moves:
        board.push(m)
        mate = board.is_checkmate()
        board.pop()
        if mate:
            return m
    return None


# --------------------------------------------------------------------------- tactics and patterns
def tactic_of(board_before: chess.Board, move: chess.Move, whose="your"):
    """Name the tactic a move creates (board_before = position before the move). Returns (key, text) or None."""
    me = board_before.turn
    b = board_before.copy(stack=False)
    is_cap = b.is_capture(move)
    cap_piece = b.piece_at(move.to_square) if is_cap else None
    mover = b.piece_at(move.from_square)
    # pieces our other sliders hit before the move (for discovered attacks)
    before_hits = {sq: set(b.attacks(sq)) for sq, p in b.piece_map().items() if p.color == me and sq != move.from_square}
    b.push(move)
    if b.is_checkmate():
        return "mate", "it is checkmate"
    to = move.to_square
    checkers = b.checkers()
    if len(checkers) >= 2:
        return "double", "it is a **double check**: the king must move"
    enemy = not me
    targets = [s for s in b.attacks(to) if b.piece_at(s) and b.piece_at(s).color == enemy]
    valuable = [s for s in targets if b.piece_at(s).piece_type == chess.KING
                or VAL[b.piece_at(s).piece_type] > VAL[mover.piece_type] or not b.attackers(enemy, s)]
    safe = not b.attackers(enemy, to) or (b.attackers(me, to) and min(
        VAL[b.piece_at(a).piece_type] or 99 for a in b.attackers(enemy, to)) >= VAL[mover.piece_type])
    if len(valuable) >= 2 and safe:
        names = " and the ".join(piece_at_name(b, s) for s in valuable[:2])
        kind = "royal fork" if any(b.piece_at(s).piece_type == chess.KING for s in valuable) and \
            any(b.piece_at(s).piece_type == chess.QUEEN for s in valuable) else "fork"
        return "fork", f"it is a **{kind}**: {whose} {PNAME[mover.piece_type]} attacks the {names} at once"
    # pin / skewer along the moved slider's lines
    if mover.piece_type in (chess.BISHOP, chess.ROOK, chess.QUEEN):
        for s in targets:
            first = b.piece_at(s)
            ray = chess.ray(to, s)
            beyond = [x for x in chess.SquareSet(ray) if chess.square_distance(to, x) > chess.square_distance(to, s)
                      and (chess.SquareSet(chess.between(to, x)) & b.occupied) == chess.SquareSet([s])]
            behind = [x for x in beyond if b.piece_at(x)]
            if not behind:
                continue
            back = b.piece_at(behind[0])
            if back.color != enemy:
                continue
            if back.piece_type == chess.KING:
                return "pin", f"it **pins** the {piece_at_name(b, s)} to the king: it can't move away"
            if first.piece_type in (chess.KING, chess.QUEEN) and VAL[back.piece_type] >= 3 and first.piece_type != back.piece_type:
                return "skewer", f"it is a **skewer**: the {piece_at_name(b, s)} must move and the {piece_at_name(b, behind[0])} behind it falls"
            if VAL[back.piece_type] > VAL[first.piece_type] and back.piece_type == chess.QUEEN:
                return "pin", f"it **pins** the {piece_at_name(b, s)} to the queen behind it"
    # discovered attack: another of our pieces now hits the king or queen
    for sq, hits in before_hits.items():
        p = b.piece_at(sq)
        if not p or p.color != me:
            continue
        new = set(b.attacks(sq)) - hits
        for t in new:
            tp = b.piece_at(t)
            if tp and tp.color == enemy and tp.piece_type in (chess.KING, chess.QUEEN):
                what = "a **discovered check**" if tp.piece_type == chess.KING else "a **discovered attack** on the queen"
                return "discovered", f"it is {what}: moving the {PNAME[mover.piece_type]} uncovers the {PNAME[p.piece_type]} behind it"
    if b.is_check():
        return "check", "it gives **check**, so your opponent has to answer it"
    if is_cap and cap_piece and (not b.attackers(enemy, to) or VAL[cap_piece.piece_type] > VAL[mover.piece_type]):
        return "capture", f"it wins the {PNAME[cap_piece.piece_type]} on {chess.square_name(to)}"
    return None


def mate_pattern(board: chess.Board):
    """Name a checkmate pattern on a mated board."""
    if not board.is_checkmate():
        return None
    k = board.king(board.turn)
    checkers = list(board.checkers())
    if not checkers or k is None:
        return None
    c = board.piece_at(checkers[0])
    around = [s for s in chess.SQUARES if chess.square_distance(s, k) == 1]
    own = [s for s in around if board.piece_at(s) and board.piece_at(s).color == board.turn]
    if c.piece_type == chess.KNIGHT and len(own) == len(around):
        return "a **smothered mate**: the king is boxed in by its own pieces and a knight delivers mate (the pattern called Philidor's Legacy when a queen sacrifice forces it)"
    back = 0 if board.turn == chess.WHITE else 7
    if chess.square_rank(k) == back and c.piece_type in (chess.ROOK, chess.QUEEN) and chess.square_rank(checkers[0]) == back:
        return "a **back-rank mate**: the king is trapped behind its own pawns. Making an escape square (\"luft\") with h3/h6 prevents it"
    if c.piece_type == chess.QUEEN and chess.square_name(checkers[0]) in ("f7", "f2") and len(board.move_stack) < 16:
        return "the **Scholar's Mate** pattern: queen and bishop together against the weak f7/f2 square"
    if len(board.move_stack) <= 4 and c.piece_type == chess.QUEEN:
        return "**Fool's Mate**, the fastest checkmate in chess"
    return None


def greek_gift(board: chess.Board, move: chess.Move):
    p = board.piece_at(move.from_square)
    if not p or p.piece_type != chess.BISHOP:
        return False
    tgt = "h7" if board.turn == chess.WHITE else "h2"
    king_sq = "g8" if board.turn == chess.WHITE else "g1"
    return chess.square_name(move.to_square) == tgt and board.is_capture(move) and \
        board.king(not board.turn) == chess.parse_square(king_sq) and board.gives_check(move)


def scholar_threat(board: chess.Board, color):
    """Is `color`'s f7/f2 attacked by both a queen and a bishop of the opponent?"""
    f = chess.parse_square("f7" if color == chess.BLACK else "f2")
    atk = [board.piece_at(s).piece_type for s in board.attackers(not color, f)]
    return chess.QUEEN in atk and chess.BISHOP in atk


# --------------------------------------------------------------------------- the review
GRADES = [(10, "best", "!"), (25, "excellent", ""), (60, "good", ""), (120, "inaccuracy", "?!"),
          (250, "mistake", "?"), (10 ** 9, "blunder", "??")]


def grade(loss):
    for lim, name, sym in GRADES:
        if loss <= lim:
            return name, sym


def join_bits(bits):
    bits = [b[3:] if b.startswith("it ") else b for b in bits]
    return bits[0] if len(bits) == 1 else ", ".join(bits[:-1]) + " and " + bits[-1]


def describe_move(board: chess.Board, move: chess.Move):
    """What a (good) move does, in plain words."""
    me = board.turn
    p = board.piece_at(move.from_square)
    bits = []
    if board.is_castling(move):
        bits.append("castles: the king is safe and the rooks are connected")
    elif p.piece_type in (chess.KNIGHT, chess.BISHOP) and chess.square_rank(move.from_square) in (0, 7):
        bits.append(f"develops your {PNAME[p.piece_type]}")
    elif p.piece_type == chess.PAWN and chess.square_name(move.to_square) in ("e4", "d4", "e5", "d5", "c4", "c5"):
        bits.append("claims the centre")
    t = tactic_of(board, move)
    if t:
        bits.append(t[1])
    else:
        b = board.copy(stack=False)
        b.push(move)
        hit = [s for s in b.attacks(move.to_square) if b.piece_at(s) and b.piece_at(s).color != me
               and b.piece_at(s).piece_type != chess.PAWN]
        if hit and not bits:
            bits.append(f"puts pressure on the {piece_at_name(b, hit[0])}")
    return bits


def review_move(board_before: chess.Board, move: chess.Move, infos_before, info_after):
    """board_before: position before the learner's move (learner to move). infos_before: Stockfish MultiPV
    list for board_before; info_after: Stockfish analysis of the position after the move."""
    me = board_before.turn
    them = not me
    after = board_before.copy()
    san = after.san(move)
    after.push(move)
    ply = len(board_before.move_stack) + 1
    num = board_before.fullmove_number
    label_move = f"{num}.{san}" if me == chess.WHITE else f"{num}...{san}"
    r = {"ply": ply, "san": san, "move": label_move, "uci": move.uci(), "reasons": [], "tips": [], "quote": None,
         "patterns": []}
    op = opening_of(after)
    if op:
        r["opening"] = {"eco": op[0], "name": op[1]}
    in_book = after.epd() in OPENINGS

    if after.is_checkmate():
        r.update(grade="best", symbol="!!", loss=0, eval_after=MATE, eval_text="checkmate: you won the game")
        pat = mate_pattern(after)
        r["reasons"].append("**Checkmate!** " + (f"This is {pat}." if pat else "Well played."))
        return r

    best = infos_before[0]
    best_move = best["pv"][0]
    best_cp = cp_of(best["score"], me)
    after_cp = cp_of(info_after["score"], me)
    best_mate, after_mate = mate_of(best["score"], me), mate_of(info_after["score"], me)
    played_is_best = move == best_move
    if played_is_best:
        after_cp = max(after_cp, best_cp - 5)
    loss = 0 if played_is_best else max(0, clamp(best_cp) - clamp(after_cp))
    g, sym = grade(loss)
    # context: don't shout about small slips in won or lost positions
    if best_cp > 500 and after_cp > 300 and g in ("mistake", "blunder"):
        g, sym = "inaccuracy", "?!"
    if best_cp < -500 and after_cp < -500 and g == "blunder":
        g, sym = "mistake", "?"
    if after_mate is not None and after_mate < 0 and not (best_mate is not None and best_mate < 0):
        g, sym = "blunder", "??"
    if best_mate is not None and best_mate > 0 and not (after_mate is not None and after_mate > 0):
        g, sym = ("inaccuracy", "?!") if after_cp > 500 else ("mistake", "?") if after_cp > 0 else ("blunder", "??")
    if in_book and g in ("best", "excellent", "good") and ply <= 24:
        g, sym = "book", "📖"
    r.update(grade=g, symbol=sym, loss=loss, eval_before=best_cp, eval_after=after_cp,
             eval_text=eval_words(after_cp, after_mate))

    refute_pv = info_after.get("pv", [])
    r["refute"] = {"line": line_san(after, refute_pv, 6), "eval_text": eval_words(after_cp, after_mate)} if refute_pv else None
    if not played_is_best and loss > 25:
        r["best"] = {"san": board_before.san(best_move), "uci": best_move.uci(), "line": line_san(board_before, best["pv"], 6),
                     "eval_text": eval_words(best_cp, best_mate)}
        alts = [i for i in infos_before[1:] if i.get("pv") and i["pv"][0] != move and best_cp - cp_of(i["score"], me) <= 40]
        r["alts"] = [board_before.san(i["pv"][0]) for i in alts]
    elif not played_is_best:
        r["engine_also"] = [board_before.san(best_move)]

    reasons, tips = r["reasons"], r["tips"]
    bad = g in ("inaccuracy", "mistake", "blunder")
    trap = trap_note(board_before, move)
    if trap:
        r["patterns"].append(trap[0])
        reasons.append(trap[1])
    if after_mate is not None and after_mate > 0:
        how = "forces checkmate next move" if after_mate == 1 else f"starts a **forced checkmate in {after_mate}**"
        reasons.append(f"This {how}: **{line_san(after, refute_pv, 2 * after_mate)}**.")
    if bad and in_book and op:
        reasons.append(f"This line has a name, the **{op[1]}** ({op[0]}), but it is known to be dubious.")

    # ---- good moves: say what the move does
    if not bad:
        if g == "book" and op:
            reasons.append(f"A known opening move: this is the **{op[1]}** ({op[0]}).")
        what = describe_move(board_before, move)
        if what and not (after_mate is not None and after_mate > 0):
            reasons.append("Your move " + join_bits(what) + ".")
        elif g in ("best", "excellent") and not reasons:
            reasons.append("This is what Stockfish would play too." if played_is_best else "A strong move, as good as the engine's choice.")
        if greek_gift(board_before, move):
            r["patterns"].append("Greek Gift")
            reasons.append("This is the classic **Greek Gift** sacrifice: the bishop takes on h7 with check to open the king.")
        if r.get("engine_also"):
            tips.append(f"Stockfish's first choice was **{r['engine_also'][0]}**, about equally good.")
        if not played_is_best and g == "good" and r.get("best"):
            tips.append(f"Even stronger was **{r['best']['san']}**.")
            r["quote"] = QUOTES["better"]
        return finish(r, board_before, move, after)

    # ---- what went wrong
    if after_mate is not None and after_mate < 0:
        end = play_line(after, refute_pv, 12)
        pat = mate_pattern(end)
        reasons.append(f"This allows **checkmate in {-after_mate}**: {line_san(after, refute_pv, 2 * -after_mate)}."
                       + (f" That is {pat}." if pat else ""))
        if pat and "back-rank" in pat:
            r["patterns"].append("Back-rank mate")
        if pat and "Scholar" in pat:
            r["patterns"].append("Scholar's Mate")
        if scholar_threat(board_before, me) and not (pat and "Scholar" in pat):
            r["patterns"].append("Scholar's Mate")
            reasons.append("Your f-pawn square (f7/f2) was attacked by the queen and bishop together: that is the **Scholar's Mate** threat. Defend it with a piece (for example Qe7/Qe2 or Nf6/Nf3 blocking the queen).")
    elif best_mate is not None and best_mate > 0:
        reasons.append(f"You had a **forced checkmate in {best_mate}**: {r['best']['line']}.")
        t = tactic_of(board_before, best_move)
        if t and t[0] not in ("mate",):
            reasons.append(f"The first move, **{r['best']['san']}**: {t[1]}.")
    else:
        # material lost in the opponent's best answer?
        end = play_line(after, refute_pv, 6)
        drop = balance(board_before, me) - balance(end, me)
        moved_hanging = [x for x in en_prise(after, me) if x[0] == move.to_square]
        before_hanging = {x[0] for x in en_prise(board_before, me)}
        now_hanging = en_prise(after, me)
        if drop >= 2 and refute_pv:
            reply = refute_pv[0]
            reply_san = after.san(reply)
            lost = after.piece_at(reply.to_square) if after.is_capture(reply) else None
            if moved_hanging:
                sq, p, a = moved_hanging[0]
                reasons.append(f"Your {PNAME[p.piece_type]} on {chess.square_name(sq)} can be taken by the "
                               f"{piece_at_name(after, a)}{' and nothing defends it' if not after.attackers(me, sq) else ', a cheaper piece'}.")
            else:
                new_h = [x for x in now_hanging if x[0] not in before_hanging]
                old_h = [x for x in now_hanging if x[0] in before_hanging]
                if new_h:
                    sq, p, a = new_h[0]
                    reasons.append(f"Your move took away the protection of your **{PNAME[p.piece_type]} on {chess.square_name(sq)}**: "
                                   f"now the {piece_at_name(after, a)} can take it.")
                elif old_h:
                    sq, p, a = old_h[0]
                    reasons.append(f"Your **{PNAME[p.piece_type]} on {chess.square_name(sq)}** was already under attack "
                                   f"(by the {piece_at_name(after, a)}) and the move didn't save it.")
                    r["quote"] = QUOTES["threat"]
            specific = len(reasons) > 0
            t = tactic_of(after, reply, "their")
            pts = f"**{drop} point{'s' if drop != 1 else ''}** of material (pawn 1, knight/bishop 3, rook 5, queen 9)"
            if t and t[0] not in ("check", "capture"):
                reasons.append(f"Your opponent answers **{reply_san}**: {t[1]}. You lose about {pts}.")
            elif specific:
                reasons.append(f"After **{line_san(after, refute_pv, 4)}** you are down about {pts}.")
            else:
                reasons.append(f"Follow the exchanges: **{line_san(after, refute_pv, 4)}**. When the captures stop, "
                               f"you have lost about {pts}. Count attackers and defenders before you capture.")
        # missed chance?
        best_end = play_line(board_before, best["pv"], 6)
        gain = balance(best_end, me) - balance(board_before, me)
        t = tactic_of(board_before, best_move)
        if greek_gift(board_before, best_move):
            r["patterns"].append("Greek Gift")
            reasons.append(f"You missed **{r['best']['san']}**, the classic **Greek Gift** sacrifice on h7.")
        elif gain >= 2 and t:
            reasons.append(f"You missed a tactic: **{r['best']['san']}**, because {t[1]}. It wins about {gain} points of material.")
        elif t and t[0] in ("fork", "skewer", "pin", "discovered", "double"):
            reasons.append(f"There was a stronger idea: **{r['best']['san']}**, because {t[1]}.")
        if not [x for x in reasons if not x.startswith("This line has a name")] and not trap:
            reply_t = tactic_of(after, refute_pv[0], "their") if refute_pv else None
            if refute_pv:
                reasons.append(f"Look at the best answer: **{line_san(after, refute_pv, 5)}**. After it, {eval_words(after_cp, after_mate)}"
                               + (f". The key move {after.san(refute_pv[0])}: {reply_t[1]}." if reply_t else "."))
            reasons.append(f"With **{r['best']['san']}** instead, {eval_words(best_cp, best_mate)}.")

    # ---- principles that fit this move
    p = board_before.piece_at(move.from_square)
    nmoves = len(board_before.move_stack)
    best_p = board_before.piece_at(best_move.from_square)
    if nmoves < 24:
        earlier = [m for m in board_before.move_stack[(1 if me == chess.BLACK else 0)::2]]
        if p.piece_type == chess.QUEEN and nmoves < 12 and not board_before.is_capture(move):
            tips.append(PRINCIPLES["queen"])
        elif any(m.to_square == move.from_square for m in earlier) and p.piece_type != chess.PAWN \
                and not board_before.is_capture(move) and nmoves < 16:
            tips.append(PRINCIPLES["twice"])
        if p.piece_type == chess.KNIGHT and chess.square_file(move.to_square) in (0, 7):
            tips.append("Knights on the edge of the board control only half as many squares.")
            r["quote"] = QUOTES["rim"]
        if p.piece_type == chess.PAWN and chess.square_file(move.from_square) == 5 and nmoves < 12:
            tips.append(PRINCIPLES["fpawn"])
        if p.piece_type == chess.PAWN and chess.square_file(move.from_square) in (0, 7) and nmoves < 14:
            tips.append(PRINCIPLES["flank"])
        if p.piece_type == chess.KING and not board_before.is_castling(move):
            tips.append(PRINCIPLES["kingwalk"])
        if board_before.is_castling(best_move):
            tips.append(PRINCIPLES["castle"])
        elif best_p and best_p.piece_type in (chess.KNIGHT, chess.BISHOP) and chess.square_rank(best_move.from_square) in (0, 7):
            tips.append(PRINCIPLES["develop"])
        elif best_p and best_p.piece_type == chess.PAWN and chess.square_name(best_move.to_square) in ("e4", "d4", "e5", "d5"):
            tips.append(PRINCIPLES["center"])
    else:
        pieces = len(board_before.piece_map())
        if best_p and best_p.piece_type == chess.KING and pieces <= 12:
            tips.append(PRINCIPLES["endking"])
        elif best_p and best_p.piece_type == chess.PAWN and is_passed(board_before, best_move.from_square):
            tips.append("Your passed pawn was the key: push it while the pieces support it.")
            r["quote"] = QUOTES["passed"]
        elif best_p and best_p.piece_type == chess.ROOK and open_file(board_before, chess.square_file(best_move.to_square)):
            tips.append(PRINCIPLES["openfile"])
        elif balance(board_before, me) >= 3 and board_before.is_capture(best_move):
            tips.append(PRINCIPLES["trade"])
        elif opp_passed_blockade(board_before, best_move, them):
            tips.append("Stop the enemy passed pawn by putting a piece directly in front of it.")
            r["quote"] = QUOTES["blockade"]
    if not r["quote"]:
        r["quote"] = QUOTES["blunder"] if g == "blunder" else QUOTES["better"] if g == "mistake" else None
    return finish(r, board_before, move, after)


def finish(r, board_before, move, after):
    if r.get("best"):
        r["best"]["why"] = describe_move(board_before, chess.Move.from_uci(r["best"]["uci"]))
    return r


def is_passed(board, sq):
    p = board.piece_at(sq)
    if not p or p.piece_type != chess.PAWN:
        return False
    f, rk = chess.square_file(sq), chess.square_rank(sq)
    step = 1 if p.color == chess.WHITE else -1
    for ff in (f - 1, f, f + 1):
        if not 0 <= ff <= 7:
            continue
        r = rk + step
        while 0 <= r <= 7:
            q = board.piece_at(chess.square(ff, r))
            if q and q.piece_type == chess.PAWN and q.color != p.color:
                return False
            r += step
    return True


def open_file(board, f):
    return not any(board.piece_at(chess.square(f, r)) and board.piece_at(chess.square(f, r)).piece_type == chess.PAWN
                   for r in range(8))


def opp_passed_blockade(board, move, them):
    """Does the best move put a piece right in front of an enemy passed pawn?"""
    for sq, p in board.piece_map().items():
        if p.color == them and p.piece_type == chess.PAWN and is_passed(board, sq):
            ahead = sq + (8 if them == chess.WHITE else -8)
            if 0 <= ahead < 64 and move.to_square == ahead:
                return True
    return False
