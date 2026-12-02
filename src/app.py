import os
import sys
import time
import argparse
import csv
import io
import json
import tempfile
from pathlib import Path
from typing import List, Dict, Any, Optional

import chess.pgn

from rich.console import Console
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, BarColumn, TextColumn, TimeRemainingColumn
from rich.panel import Panel

from .db import Database
from .downloader import ChessComDownloader
from .parser import parse_game
from .engine import StockfishEngine
from .classifier import (
    BrilliantClassifier,
    CLASSIFICATION_VERIFIED_BRILLIANT,
    CLASSIFICATION_BORDERLINE,
    CLASSIFICATION_REJECTED,
)

console = Console()

class BrilliantCounterApp:
    def __init__(self, username: str = "whysooraj", db_path: str = None):
        self.username = username
        if db_path is None:
            # Default to project data directory regardless of cwd
            project_root = Path(__file__).resolve().parent.parent
            db_path = str(project_root / "data" / "chess_brilliants.db")
        self.db = Database(db_path)
        project_root = Path(__file__).resolve().parent.parent
        self.downloader = (
            ChessComDownloader(username=username, cache_dir=str(project_root / "data" / "archives"))
            if username
            else None
        )
        self.engine: StockfishEngine = None
        self.classifier = BrilliantClassifier(default_time=0.4, deep_time=1.5)

    def init_engine(self, threads: int = 4, hash_mb: int = 1024):
        self.engine = StockfishEngine(threads=threads, hash_mb=hash_mb, db_conn=self.db.get_connection())

    def sync_games(self, limit_archives: int = None):
        archives = self.downloader.fetch_archives_list()
        if limit_archives:
            archives = archives[:limit_archives]

        console.print(f"[bold cyan]Syncing Chess.com archives for {self.username}...[/bold cyan]")
        total_games_synced = 0
        total_moves_synced = 0
        total_candidates_found = 0

        with Progress() as progress:
            task = progress.add_task("[green]Downloading and parsing archives...", total=len(archives))
            for i, arch in enumerate(archives):
                is_last = (i == len(archives) - 1)
                data = self.downloader.fetch_archive_month(arch, force_refresh=is_last)
                games = data.get("games", [])
                
                parts = arch.strip("/").split("/")
                month_str = f"{parts[-2]}-{parts[-1]}"

                for g in games:
                    parsed = parse_game(g, target_username=self.username)
                    if not parsed:
                        continue
                    game_rec, moves_list = parsed
                    game_rec["archive_month"] = month_str
                    self.db.insert_game(game_rec)
                    self.db.insert_moves_batch(moves_list)

                    # Also populate candidate_moves table for newly found candidates
                    cands = [(f"cand_{m['id']}", m["game_id"], m["id"], m["candidate_reason"]) for m in moves_list if m["is_candidate"]]
                    if cands:
                        with self.db.get_connection() as conn:
                            conn.executemany("""
                                INSERT OR IGNORE INTO candidate_moves (id, game_id, move_id, reason, status)
                                VALUES (?, ?, ?, ?, 'pending')
                            """, cands)
                        total_candidates_found += len(cands)

                    total_games_synced += 1
                    total_moves_synced += len(moves_list)

                progress.update(task, advance=1)

        console.print(f"[green]✓ Sync complete:[/] {total_games_synced} games parsed, {total_moves_synced} moves, {total_candidates_found} candidates registered.")

    def run_benchmark(self, num_samples: int = 20):
        console.print("[bold yellow]Running engine configuration benchmark...[/bold yellow]")
        with self.db.get_connection() as conn:
            cur = conn.execute("""
                SELECT m.fen_before, m.uci
                FROM candidate_moves c
                JOIN moves m ON c.move_id = m.id
                LIMIT ?
            """, (num_samples,))
            samples = cur.fetchall()

        if not samples:
            console.print("[red]No candidate samples available for benchmark. Syncing archives first...[/red]")
            return 4

        configs = [2, 4, 6]
        best_threads = 4
        best_nps = 0

        for t in configs:
            eng = StockfishEngine(threads=t, hash_mb=512)
            start_t = time.time()
            nodes_acc = 0
            for row in samples:
                res = eng.evaluate_position(row["fen_before"], time_limit=0.5)
                nodes_acc += res["nodes"]
            eng.close()
            elapsed = time.time() - start_t
            nps = int(nodes_acc / max(0.001, elapsed))
            console.print(f"Threads: {t} | Time: {elapsed:.2f}s | Nodes: {nodes_acc:,} | Effective NPS: {nps:,}")
            if nps > best_nps:
                best_nps = nps
                best_threads = t

        console.print(f"[bold green]Selected optimal configuration: {best_threads} threads.[/bold green]")
        return best_threads

    def process_candidates(self, max_candidates: int = None):
        if not self.engine:
            self.init_engine(threads=4, hash_mb=1024)

        with self.db.get_connection() as conn:
            cur = conn.execute("""
                SELECT c.id as cand_id, c.game_id, c.move_id, c.reason,
                       m.fen_before, m.uci, m.san, m.move_number, m.color,
                       g.player_rating, g.opponent_username, g.date
                FROM candidate_moves c
                JOIN moves m ON c.move_id = m.id
                JOIN games g ON c.game_id = g.id
                WHERE c.status = 'pending'
            """)
            pending = cur.fetchall()

        if max_candidates:
            pending = pending[:max_candidates]

        console.print(f"[bold cyan]Processing {len(pending)} pending candidate moves...[/bold cyan]")
        if not pending:
            console.print("[green]All candidates have already been processed![/green]")
            return

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            TimeRemainingColumn(),
            console=console
        ) as progress:
            task = progress.add_task("[magenta]Verifying sacrifices...", total=len(pending))

            for row in pending:
                res = self.classifier.verify_candidate(
                    self.engine,
                    fen_before=row["fen_before"],
                    move_uci=row["uci"],
                    player_rating=row["player_rating"] or 1500
                )

                ver_id = f"ver_{row['cand_id']}"
                with self.db.get_connection() as conn:
                    conn.execute("""
                        INSERT OR REPLACE INTO verified_brilliants (
                            id, candidate_id, game_id, move_id, classification,
                            player_rating, fen_before, move_uci, move_san, best_uci,
                            eval_before, eval_after, acceptance_eval, continuation, notes
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        ver_id, row["cand_id"], row["game_id"], row["move_id"], res["classification"],
                        row["player_rating"], row["fen_before"], row["uci"], row["san"], res["best_uci"],
                        res["eval_before"], res["eval_after"], res["acceptance_eval"], res["continuation"], res["notes"]
                    ))

                    conn.execute("UPDATE candidate_moves SET status = 'completed' WHERE id = ?", (row["cand_id"],))

                progress.update(task, advance=1)

    def print_report(self):
        with self.db.get_connection() as conn:
            total_games = conn.execute("SELECT COUNT(*) FROM games").fetchone()[0]
            total_my_moves = conn.execute("SELECT COUNT(*) FROM moves WHERE is_player_move = 1").fetchone()[0]
            total_cand = conn.execute("SELECT COUNT(*) FROM candidate_moves").fetchone()[0]
            verified_candidate_count = conn.execute(
                "SELECT COUNT(*) FROM verified_brilliants WHERE classification IN (?, 'brilliant')",
                (CLASSIFICATION_VERIFIED_BRILLIANT,),
            ).fetchone()[0]
            borderline_count = conn.execute(
                "SELECT COUNT(*) FROM verified_brilliants WHERE classification IN (?, 'borderline')",
                (CLASSIFICATION_BORDERLINE,),
            ).fetchone()[0]
            rejected_count = conn.execute(
                "SELECT COUNT(*) FROM verified_brilliants WHERE classification = ?",
                (CLASSIFICATION_REJECTED,),
            ).fetchone()[0]

            cur = conn.execute("""
                SELECT v.classification, v.move_san, v.eval_after, v.continuation,
                       m.move_number, m.fen_before, m.color,
                       g.date, g.opponent_username, g.player_rating
                FROM verified_brilliants v
                JOIN moves m ON v.move_id = m.id
                JOIN games g ON v.game_id = g.id
                WHERE v.classification IN (?, 'brilliant')
                ORDER BY g.date DESC
            """, (CLASSIFICATION_VERIFIED_BRILLIANT,))
            brilliants = cur.fetchall()

        console.print("\n")
        console.rule("[bold cyan]CHESS.COM BRILLIANT REPORT[/bold cyan]")
        console.print(f"[bold]Username:[/] {self.username}")
        console.print(f"[bold]Games processed:[/] {total_games}")
        console.print(f"[bold]My moves analysed:[/] {total_my_moves}")
        console.print(f"[bold]Sacrifice candidates evaluated:[/] {total_cand}")
        console.print(f"[bold green]Engine-verified brilliant candidates (by project rules):[/] {verified_candidate_count}")
        console.print(f"[bold yellow]Borderline candidates:[/] {borderline_count}")
        console.print(f"[bold red]Rejected candidates:[/] {rejected_count}\n")

        table = Table(title="Engine-Verified Brilliant Candidates (Project Rules)", show_header=True, header_style="bold magenta")
        table.add_column("Date", style="dim", width=12)
        table.add_column("Opponent", width=16)
        table.add_column("Color", width=6)
        table.add_column("Move", width=6)
        table.add_column("SAN", style="bold green", width=8)
        table.add_column("Eval (cp)", justify="right", width=10)
        table.add_column("Continuation / Notes", width=36)

        for b in brilliants:
            eval_str = f"+{b['eval_after']}" if b['eval_after'] and b['eval_after'] > 0 else str(b['eval_after'])
            table.add_row(
                str(b["date"])[:10],
                str(b["opponent_username"]),
                str(b["color"]).capitalize(),
                str(b["move_number"]),
                str(b["move_san"]),
                eval_str,
                str(b["continuation"])[:35] + ("..." if len(str(b["continuation"])) > 35 else "")
            )

        console.print(table)

    @staticmethod
    def _atomic_write_text(target_path: Path, content: str) -> None:
        target_path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(dir=str(target_path.parent), prefix=f".{target_path.name}.", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(content)
            os.replace(tmp_name, target_path)
        except Exception:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)
            raise

    @staticmethod
    def _build_annotated_pgn(row: Dict[str, Any], username: str) -> str:
        comment = (
            f"Engine-verified brilliant candidate: {row['move_san']} ({row['move_uci']}), "
            f"Eval: {row['eval_after']} cp. Continuation: {row.get('continuation') or ''}"
        ).strip()

        raw_pgn = row.get("pgn")
        if raw_pgn:
            game = chess.pgn.read_game(io.StringIO(raw_pgn))
            if game is not None:
                target_ply = row.get("ply")
                target_uci = row.get("move_uci")
                node = game
                ply_idx = 0
                matched_node = None
                while node.variations:
                    next_node = node.variation(0)
                    ply_idx += 1
                    if (target_ply is not None and ply_idx == target_ply) or (
                        target_ply is None and next_node.move.uci() == target_uci
                    ):
                        if next_node.move.uci() == target_uci:
                            matched_node = next_node
                            break
                    node = next_node
                if matched_node is not None:
                    matched_node.nags.add(chess.pgn.NAG_BRILLIANT_MOVE)
                    matched_node.comment = f"{matched_node.comment} | {comment}".strip(" |") if matched_node.comment else comment
                    exporter = chess.pgn.StringExporter(headers=True, variations=True, comments=True)
                    return game.accept(exporter) + "\n\n"

        # Fallback: clearly labelled position-study PGN when original game cannot be reconstructed
        white = row["opponent_username"] if row["color"] == "black" else username
        black = username if row["color"] == "black" else row["opponent_username"]
        return (
            f'[Event "Position Study (Original PGN Unavailable)"]\n'
            f'[Date "{row["date"]}"]\n'
            f'[White "{white}"]\n'
            f'[Black "{black}"]\n'
            f'[FEN "{row["fen_before"]}"]\n'
            f'[SetUp "1"]\n\n'
            f'1. {row["move_san"]} $3 {{ {comment} }} *\n\n'
        )

    def export_data(self, output_dir: Optional[str] = None):
        with self.db.get_connection() as conn:
            cur = conn.execute("""
                SELECT v.id, v.classification, v.move_san, v.move_uci, v.eval_before, v.eval_after,
                       v.continuation, v.notes, m.move_number, m.ply, m.fen_before, m.color,
                       g.date, g.opponent_username, g.player_rating, g.opponent_rating, g.url, g.pgn
                FROM verified_brilliants v
                JOIN moves m ON v.move_id = m.id
                JOIN games g ON v.game_id = g.id
                WHERE v.classification IN (?, ?, 'brilliant', 'borderline')
                ORDER BY g.date DESC
            """, (CLASSIFICATION_VERIFIED_BRILLIANT, CLASSIFICATION_BORDERLINE))
            rows = [dict(r) for r in cur.fetchall()]

        out_root = Path(output_dir) if output_dir else Path(__file__).resolve().parent.parent
        out_root.mkdir(parents=True, exist_ok=True)

        # Export CSV
        csv_path = out_root / "brilliants.csv"
        fieldnames = ["classification", "date", "opponent_username", "color", "move_number", "move_san", "move_uci", "eval_before", "eval_after", "continuation", "notes", "url", "fen_before"]
        csv_buf = io.StringIO()
        writer = csv.DictWriter(csv_buf, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for r in rows:
            writer.writerow(r)
        self._atomic_write_text(csv_path, csv_buf.getvalue())

        # Export JSON
        json_path = out_root / "analysis.json"
        self._atomic_write_text(json_path, json.dumps(rows, indent=2))

        # Export PGN
        pgn_path = out_root / "brilliants.pgn"
        pgn_chunks = [
            self._build_annotated_pgn(r, self.username)
            for r in rows
            if r["classification"] in (CLASSIFICATION_VERIFIED_BRILLIANT, "brilliant")
        ]
        self._atomic_write_text(pgn_path, "".join(pgn_chunks))

        console.print(f"[green]✓ Exported:[/] {csv_path}, {json_path}, {pgn_path}")

    def close(self):
        if self.engine:
            self.engine.close()
        self.db.close()
