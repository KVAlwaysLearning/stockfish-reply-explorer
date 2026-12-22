# Chess site with Stockfish

**Player site** (`/`): people create an account and play
- against Stockfish (levels 1–8), with an optional **learn mode**: where each piece can go, pieces that can be taken,
  pinned pieces, checks you can give, a best-move hint and take-backs, and a **coach** that grades every move
  (book / best / good / inaccuracy / mistake / blunder), explains what went wrong, shows the better move with its likely
  continuation and result, names tactics, mating patterns, famous traps and the opening (Lichess openings list, CC0),
  and adds principles and short sayings from chess literature. The coach (female or male avatar) speaks its advice with
  the browser's voices, explains Stockfish's moves (purpose, threats, plan), gives pros/cons of your move and your
  situation, and suggests candidate moves on request. The board can be edited in games against the computer.
- against a friend: create a game, send the link, they log in or sign up and join. No hints in these games.
  Chat beside the board: text, emojis and quick reactions, pictures, voice messages and live voice or video calls (WebRTC).
- with a clock (minutes + seconds per move, set separately for White and Black) or without one
- profiles with a picture, display name, about, country, favourite opening and player, password change, statistics, a rating for games between people, and full game history with replay and PGN download

**Admin** (`/admin`): every account with its statistics, recent games, disable / new password / delete.
**Stockfish lab** (`/lab`): the reply explorer, admin only.

## Settings (Render → Environment)
| Key | What |
|---|---|
| `DATABASE_URL` | Neon Postgres connection string. Without it the app uses a local SQLite file, which Render's free plan wipes on every restart. |
| `ADMIN_USERNAME`, `ADMIN_PASSWORD` | The admin login. Created or updated at every start. |
| `TURN_URLS`, `TURN_USERNAME`, `TURN_CREDENTIAL` | Optional relay for voice chat when players' networks block direct connections. |
| `COACH_SECS` | Engine time per coach review (default 0.5). |
| `HASH_MB`, `THREADS` | Engine memory and CPU threads. |

Files: `app.py` (server, engine, lab), `play.py` (accounts, games, chat, media, stats, admin), `coach.py` (move reviews), `story.py` (story-style notes with piece names and move arrows), `jackaroo.py` (Jackaroo rules, bots and hints), `jack.py` (Jackaroo lobby, live games and results), `social.py` (people search, follows, blocks and private direct chats with calls), `narrator.py` (optional free AI rewording: set `GROQ_API_KEY` or `GEMINI_API_KEY` on Render),
`openings.tsv` (opening names, Lichess chess-openings, CC0), `db.py` (database),
`static/play.html` (player site), `static/index.html` (lab), `static/pieces.js` (piece images).

Use Neon's direct connection string (connection pooling off): with no open connections Neon's free compute
sleeps after 5 idle minutes, so the monthly free compute hours last.
