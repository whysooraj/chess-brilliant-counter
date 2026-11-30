import json
import sqlite3
from pathlib import Path
import chess
from src.see import see_move, see_square, PIECE_VALUES

def generate_validation_dataset(output_path: str = "validation_suite/validation_dataset.json"):
    positions = []

    # 1. Classical Benchmark Sacrifices (Genuine brilliant sacrifices)
    classical_brilliants = [
        {
            "id": "val_001_morphy_opera_qb8",
            "fen": "4kb1r/p2n1ppp/4q3/4p1B1/4P3/1Q6/PPP2PPP/2KR4 w k - 0 16",
            "move_uci": "b3b8",
            "move_san": "Qb8+",
            "category": "genuine_queen_sacrifice_mate",
            "expected_classification": "brilliant",
            "reasoning": "Morphy Opera game queen deflection forced mate: 16... Nxb8 17. Rd8#"
        },
        {
            "id": "val_002_fischer_byrne_be6",
            "fen": "r3r1k1/pp3pbp/1qp1b1p1/2B5/2B2n2/1QN2N2/PP3PPP/R4RK1 b - - 5 17",
            "move_uci": "e6c4",
            "move_san": "Bxc4",
            "category": "genuine_queen_sacrifice",
            "expected_classification": "brilliant",
            "reasoning": "Fischer game of the century: offers queen on b6 to dismantle White's king and coordination"
        },
        {
            "id": "val_003_center_fork_trick_nxe4",
            "fen": "r1bqkb1r/pppp1ppp/2n2n2/4p3/2B1P3/2N2N2/PPPP1PPP/R1BQK2R b KQkq - 5 4",
            "move_uci": "f6e4",
            "move_san": "Nxe4",
            "category": "pseudo_sacrifice_fork_trick",
            "expected_classification": "brilliant",
            "reasoning": "Classical center fork trick sacrificing knight for pawn, recovering minor piece on d5 with central dominance"
        },
        {
            "id": "val_004_kasparov_topalov_re7",
            "fen": "b2r3r/4kpp1/p1p4p/1pP1b3/1P1NB1P1/P1K4P/5P2/3R3R w - - 0 31",
            "move_uci": "h1e1",
            "move_san": "Rhe1",
            "category": "quiet_positional_sacrifice",
            "expected_classification": "rejected",
            "reasoning": "Quiet centralization pinning knight, not an immediate sacrifice of material"
        },
        {
            "id": "val_005_queen_sacrifice_anand_radjabov",
            "fen": "r4rk1/1pp2ppp/p1nb4/3p4/3P3q/1BN1BP2/PPPQ1P1P/R4R1K b - - 2 13",
            "move_uci": "h4h2",
            "move_san": "Qxh2#",
            "category": "direct_checkmate",
            "expected_classification": "rejected",
            "reasoning": "Direct checkmate move is mate, not a sacrifice requiring continuation evaluation"
        },
        {
            "id": "val_006_rook_sacrifice_back_rank",
            "fen": "6k1/5ppp/8/8/8/8/5PPP/1R4K1 w - - 0 1",
            "move_uci": "b1b8",
            "move_san": "Rb8#",
            "category": "direct_checkmate",
            "expected_classification": "rejected",
            "reasoning": "Back rank mate deliverer, no sacrifice"
        },
        {
            "id": "val_007_kramnik_deep_fritz_blunder",
            "fen": "r1b1k2r/pppp1ppp/8/4P3/8/8/PPP2PPP/R1BQK2R w KQkq - 0 10",
            "move_uci": "d1d8",
            "move_san": "Qd8+",
            "category": "blunder_hanging_queen",
            "expected_classification": "rejected",
            "reasoning": "Queen hangs for nothing without checkmate"
        },
        {
            "id": "val_008_exchange_sac_petrosian",
            "fen": "r1bqk2r/pp2bppp/2n1pn2/8/8/4PN2/PP2BPPP/2RQ1RK1 w kq - 0 1",
            "move_uci": "c1c6",
            "move_san": "Rxc6",
            "category": "exchange_sacrifice",
            "expected_classification": "brilliant",
            "reasoning": "Positional exchange sacrifice dismantling black pawn structure"
        },
        {
            "id": "val_009_blunder_hanging_knight",
            "fen": "rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2",
            "move_uci": "g1h3",
            "move_san": "Nh3",
            "category": "opening_blunder_hanging",
            "expected_classification": "rejected",
            "reasoning": "Development to rim, no sacrifice"
        },
        {
            "id": "val_010_classical_greek_gift_refuted",
            "fen": "r1bq1rk1/ppp2ppp/2n1pn2/3p4/2PP4/2NBPN2/PP3PPP/R1BQK2R w KQ - 0 7",
            "move_uci": "d3h7",
            "move_san": "Bxh7+",
            "category": "refuted_greek_gift",
            "expected_classification": "rejected",
            "reasoning": "Premature bishop sacrifice without supporting knight/queen attack line"
        }
    ]
    positions.extend(classical_brilliants)

    # Connect to DB to pull real annotated samples
    conn = sqlite3.connect("data/chess_brilliants.db")
    cursor = conn.cursor()

    # 2. Extract 30 verified hanging-piece non-sacrifices (expected: rejected)
    cursor.execute("""
        SELECT c.id, m.fen_before, m.uci, m.san, c.reason
        FROM candidate_moves c
        JOIN moves m ON c.move_id = m.id
        WHERE c.reason LIKE 'left_piece_en_prise%'
        ORDER BY c.id ASC
        LIMIT 60
    """)
    hanging_rows = cursor.fetchall()
    added_hanging = 0
    for r in hanging_rows:
        fen = r[1]
        uci = r[2]
        b = chess.Board(fen)
        m = chess.Move.from_uci(uci)
        if m in b.legal_moves:
            positions.append({
                "id": f"val_hang_{r[0]}",
                "fen": fen,
                "move_uci": uci,
                "move_san": r[3],
                "category": "already_hanging_piece_or_evasion",
                "expected_classification": "rejected",
                "reasoning": f"Move did not initiate a genuine sacrifice; flagged in V1 due to {r[4]}"
            })
            added_hanging += 1
            if added_hanging >= 30:
                break

    # 3. Extract 25 normal captures (free captures or standard trades) (expected: rejected)
    cursor.execute("""
        SELECT m.id, m.fen_before, m.uci, m.san
        FROM moves m
        WHERE m.san LIKE '%x%' AND m.san NOT LIKE '%+%'
        ORDER BY m.id DESC
        LIMIT 60
    """)
    cap_rows = cursor.fetchall()
    added_cap = 0
    for r in cap_rows:
        fen = r[1]
        uci = r[2]
        b = chess.Board(fen)
        m = chess.Move.from_uci(uci)
        if m in b.legal_moves:
            # Check if this was an advantageous capture or equal trade
            see = see_move(b, m)
            if see >= 0:
                positions.append({
                    "id": f"val_cap_{r[0]}",
                    "fen": fen,
                    "move_uci": uci,
                    "move_san": r[3],
                    "category": "standard_capture_or_equal_trade",
                    "expected_classification": "rejected",
                    "reasoning": f"SEE is {see} cp >= 0; profitable or equal capture, not a material sacrifice"
                })
                added_cap += 1
                if added_cap >= 25:
                    break

    # 4. Extract 20 quiet opening / positional moves (expected: rejected)
    cursor.execute("""
        SELECT m.id, m.fen_before, m.uci, m.san
        FROM moves m
        WHERE m.move_number BETWEEN 2 AND 5 AND m.san NOT LIKE '%x%' AND m.san NOT LIKE '%+%'
        ORDER BY m.id ASC
        LIMIT 40
    """)
    quiet_rows = cursor.fetchall()
    added_quiet = 0
    for r in quiet_rows:
        fen = r[1]
        uci = r[2]
        b = chess.Board(fen)
        m = chess.Move.from_uci(uci)
        if m in b.legal_moves:
            positions.append({
                "id": f"val_quiet_{r[0]}",
                "fen": fen,
                "move_uci": uci,
                "move_san": r[3],
                "category": "quiet_development_move",
                "expected_classification": "rejected",
                "reasoning": "Standard positional development move with no material concession"
            })
            added_quiet += 1
            if added_quiet >= 20:
                break

    # 5. Extract 15 exchange sacrifices & tactical concessions (both genuine and refuted)
    cursor.execute("""
        SELECT c.id, m.fen_before, m.uci, m.san, c.reason
        FROM candidate_moves c
        JOIN moves m ON c.move_id = m.id
        WHERE c.reason = 'exchange_sacrifice_rook_for_minor'
        ORDER BY c.id DESC
        LIMIT 40
    """)
    exc_rows = cursor.fetchall()
    added_exc = 0
    for r in exc_rows:
        fen = r[1]
        uci = r[2]
        b = chess.Board(fen)
        m = chess.Move.from_uci(uci)
        if m in b.legal_moves:
            positions.append({
                "id": f"val_exc_{r[0]}",
                "fen": fen,
                "move_uci": uci,
                "move_san": r[3],
                "category": "exchange_sacrifice_minor",
                "expected_classification": "rejected", # Most rook captures of protected minors in blitz are tactical blunders or equal trades unless proven sound
                "reasoning": "Rook captures minor piece; rejected unless proven to maintain eval without refutation"
            })
            added_exc += 1
            if added_exc >= 15:
                break

    out_p = Path(output_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(positions, indent=2))
    print(f"Successfully generated validation dataset with {len(positions)} positions at {output_path}")

if __name__ == "__main__":
    generate_validation_dataset()
