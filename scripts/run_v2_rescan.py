import time
import sqlite3
import json
from pathlib import Path
from rich.console import Console
from rich.progress import Progress

from src.db import Database
from src.engine import StockfishEngine
from src.classifier import BrilliantClassifier
from src.parser import is_candidate_sacrifice
import chess

console = Console()

def run_rescan(limit: int = 100):
    db = Database("data/chess_brilliants.db")
    engine = StockfishEngine(threads=4, hash_mb=1024)
    classifier = BrilliantClassifier(default_time=0.3, deep_time=1.0, multipv=2)

    conn = db.get_connection()
    cur = conn.execute("""
        SELECT v.id, v.candidate_id, v.game_id, v.move_id, v.player_rating,
               m.fen_before, m.uci, m.san
        FROM verified_brilliants v
        JOIN moves m ON v.move_id = m.id
        WHERE v.classification IN ('brilliant', 'borderline')
        LIMIT ?
    """, (limit,))
    candidates = cur.fetchall()

    console.print(f"[bold cyan]Running V2 Strict Verification on {len(candidates)} candidates...[/bold cyan]")
    start_time = time.time()

    brilliant_count = 0
    borderline_count = 0
    rejected_count = 0

    results_to_save = []

    with Progress() as progress:
        task = progress.add_task("[green]Analyzing candidates with SEE and MultiPV 2...", total=len(candidates))
        for row in candidates:
            fen_before = row["fen_before"]
            uci = row["uci"]
            player_rating = row["player_rating"] or 1500

            b = chess.Board(fen_before)
            m = chess.Move.from_uci(uci)
            is_cand, cand_reason = is_candidate_sacrifice(b, m)

            if not is_cand:
                classification = "rejected"
                notes = "Filtered: Not a material sacrifice via SEE (free capture or equal trade)"
                best_uci = uci
                second_uci = None
                eval_before = None
                eval_after = None
                acceptance_eval = None
                continuation = ""
                rejected_count += 1
            else:
                ver = classifier.verify_candidate(engine, fen_before, uci, player_rating=player_rating)
                classification = ver["classification"]
                notes = ver.get("notes", "")
                best_uci = ver.get("best_uci", "")
                second_uci = ver.get("second_uci", "")
                eval_before = ver.get("eval_before")
                eval_after = ver.get("eval_after")
                acceptance_eval = ver.get("acceptance_eval")
                continuation = ver.get("continuation", "")

                if classification == "brilliant":
                    brilliant_count += 1
                elif classification == "borderline":
                    borderline_count += 1
                else:
                    rejected_count += 1

            results_to_save.append((
                f"v2_{row['id']}",
                row["candidate_id"],
                row["game_id"],
                row["move_id"],
                classification,
                player_rating,
                fen_before,
                uci,
                row["san"],
                best_uci,
                second_uci,
                eval_before,
                eval_after,
                acceptance_eval,
                continuation,
                notes
            ))
            progress.update(task, advance=1)

    conn.executemany("""
        INSERT OR REPLACE INTO verified_brilliants_v2 (
            id, candidate_id, game_id, move_id, classification, player_rating,
            fen_before, move_uci, move_san, best_uci, second_uci, eval_before,
            eval_after, acceptance_eval, continuation, notes
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, results_to_save)
    conn.commit()

    engine.close()
    elapsed = time.time() - start_time

    console.print(f"[bold green]V2 Rescan Complete in {elapsed:.1f}s![/bold green]")
    console.print(f"Total processed: {len(candidates)}")
    console.print(f"Confirmed Brilliant (!!): {brilliant_count}")
    console.print(f"Borderline: {borderline_count}")
    console.print(f"Rejected (False Positives Removed): {rejected_count}")

if __name__ == "__main__":
    run_rescan(100)
