# Chess.com Brilliant Counter

A standalone, local chess analysis application that calculates how many brilliant moves were played across a player's entire Chess.com game history.

## Architecture

- **Pass A (Fast Candidate Discovery)**: Tactical sacrifice pattern detection (exchange sacrifices, queen/minor piece sacrifices, deflective tactics, insufficiently defended and en-prise squares).
- **Pass B (Deep Stockfish 18 Verification)**: Dual-position analysis (before move baseline evaluation and after move continuation). Verifies engine move agreement, eval drop tolerance based on player rating, soundness, and winning continuations without prior blowout positions.
- **Engine Optimization**: Official Stockfish 18 AVX2 binary with embedded dual NNUE networks (`nn-c288c895ea92.nnue` and `nn-37f18f62d772.nnue`), persistent UCI session, and multi-threaded scaling.
- **Storage**: SQLite database with schema tracking games, moves, candidate moves, engine analyses, and verified brilliants with checkpointing and resume support.

## Usage

### Activation

In **Fish shell**:
```fish
source .venv/bin/activate.fish
```
*(Or in Bash / Zsh: `source .venv/bin/activate`)*

Or run directly without activating:
```bash
./main.py --report
```

### Commands
```bash
./main.py --verify                # Deep Stockfish verification of pending candidate moves
./main.py --report                # Display Chess.com Brilliant report
./main.py --export                # Export to brilliants.csv, analysis.json, brilliants.pgn
./main.py --sync                  # Fetch new games / archives from Chess.com
```
