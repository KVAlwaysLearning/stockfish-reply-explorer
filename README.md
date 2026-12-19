# Stockfish reply explorer

Play both sides on the main board. For every position, Stockfish (running on the
server) ranks every reply the side to move can play and shows the best answer to
each: ten small boards with arrows, a golden arrow for Stockfish's own best move,
and a full list of replies.

- `app.py` – FastAPI server; runs native Stockfish and streams results (Server-Sent Events)
- `static/index.html` – the page
- `Dockerfile`, `start.sh` – installs the latest official Stockfish and starts the server
- `render.yaml` – Render blueprint (change `plan` for more CPU)

Run locally: `pip install -r requirements.txt`, install Stockfish, then
`STOCKFISH_PATH=$(which stockfish) uvicorn app:app --port 8000`.

Piece images: cburnett set by Colin M.L. Burnett (GPL), as used by Lichess.
