#!/usr/bin/env /home/whysooraj/Projects/chess-brilliant-counter/.venv/bin/python
import argparse
from src.app import BrilliantCounterApp, console

def main():
    parser = argparse.ArgumentParser(description="Chess.com Brilliant Move Counter")
    parser.add_argument("--username", default="whysooraj", help="Chess.com username")
    parser.add_argument("--sync", action="store_true", help="Download & parse games from Chess.com")
    parser.add_argument("--benchmark", action="store_true", help="Run Stockfish configuration benchmark")
    parser.add_argument("--verify", action="store_true", help="Run Deep Stockfish verification on candidate moves")
    parser.add_argument("--limit-candidates", type=int, default=None, help="Limit number of candidates to process")
    parser.add_argument("--report", action="store_true", help="Print brilliant moves report")
    parser.add_argument("--export", action="store_true", help="Export brilliants to CSV, JSON, PGN")
    parser.add_argument("--all", action="store_true", help="Run full pipeline: sync, verify, report, export")

    args = parser.parse_args()
    app = BrilliantCounterApp(username=args.username)

    try:
        if args.all:
            app.sync_games()
            best_threads = app.run_benchmark(num_samples=15)
            app.init_engine(threads=best_threads, hash_mb=1024)
            app.process_candidates(max_candidates=args.limit_candidates)
            app.print_report()
            app.export_data()
        else:
            if args.sync:
                app.sync_games()
            if args.benchmark:
                app.run_benchmark()
            if args.verify:
                app.init_engine(threads=4, hash_mb=1024)
                app.process_candidates(max_candidates=args.limit_candidates)
            if args.report:
                app.print_report()
            if args.export:
                app.export_data()
            if not any([args.sync, args.benchmark, args.verify, args.report, args.export]):
                parser.print_help()
    finally:
        app.close()

if __name__ == "__main__":
    main()
