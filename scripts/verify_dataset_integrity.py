import json
import hashlib
from pathlib import Path
import chess

def check_dataset_integrity(dataset_path: str = "validation_suite/validation_dataset.json") -> dict:
    data_p = Path(dataset_path)
    if not data_p.exists():
        raise FileNotFoundError(f"Dataset not found at {dataset_path}")

    raw_bytes = data_p.read_bytes()
    dataset_hash = hashlib.sha256(raw_bytes).hexdigest()
    dataset = json.loads(raw_bytes.decode("utf-8"))

    seen_keys = set()
    duplicates = []
    invalid_fens = []
    illegal_moves = []
    san_mismatches = []
    missing_fields = []
    category_counts = {}
    class_counts = {"brilliant": 0, "rejected": 0, "borderline": 0}

    required_fields = ["id", "fen", "move_uci", "move_san", "source", "category", "expected_classification", "reasoning"]

    for idx, item in enumerate(dataset):
        # 1. Field validation
        for f in required_fields:
            if f not in item or not str(item[f]).strip():
                missing_fields.append((idx, item.get("id", f"idx_{idx}"), f))

        # 2. FEN validity
        fen = item.get("fen", "")
        try:
            board = chess.Board(fen)
        except Exception as e:
            invalid_fens.append((item.get("id"), fen, str(e)))
            continue

        # 3. Move legality
        uci = item.get("move_uci", "")
        san = item.get("move_san", "")
        try:
            move = chess.Move.from_uci(uci)
            if move not in board.legal_moves:
                illegal_moves.append((item.get("id"), fen, uci, "Illegal move in position"))
            else:
                # 4. SAN match check
                actual_san = board.san(move)
                # Normalize trailing #/+
                clean_actual = actual_san.rstrip("+#!?")
                clean_expected = san.rstrip("+#!?")
                if clean_actual != clean_expected:
                    san_mismatches.append((item.get("id"), actual_san, san))
        except Exception as e:
            illegal_moves.append((item.get("id"), fen, uci, str(e)))

        # 5. Strict FEN + UCI uniqueness
        key = (fen, uci)
        if key in seen_keys:
            duplicates.append((item.get("id"), key))
        seen_keys.add(key)

        # 6. Counters
        cat = item.get("category", "unknown")
        category_counts[cat] = category_counts.get(cat, 0) + 1

        exp_cls = item.get("expected_classification", "unknown")
        if exp_cls in class_counts:
            class_counts[exp_cls] += 1
        else:
            class_counts[exp_cls] = 1

    report = {
        "dataset_path": str(data_p),
        "dataset_sha256": dataset_hash,
        "total_records": len(dataset),
        "unique_positions": len(seen_keys),
        "duplicate_count": len(duplicates),
        "duplicates": duplicates,
        "invalid_fen_count": len(invalid_fens),
        "invalid_fens": invalid_fens,
        "illegal_move_count": len(illegal_moves),
        "illegal_moves": illegal_moves,
        "san_mismatch_count": len(san_mismatches),
        "san_mismatches": san_mismatches,
        "missing_fields_count": len(missing_fields),
        "missing_fields": missing_fields,
        "class_distribution": class_counts,
        "category_distribution": category_counts,
        "is_valid": (len(duplicates) == 0 and len(invalid_fens) == 0 and 
                     len(illegal_moves) == 0 and len(san_mismatches) == 0 and 
                     len(missing_fields) == 0)
    }

    return report

if __name__ == "__main__":
    import sys
    rep = check_dataset_integrity(*sys.argv[1:2])
    print("Dataset Integrity Check:")
    print(f"Total Records: {rep['total_records']} | Unique: {rep['unique_positions']}")
    print(f"Duplicates: {rep['duplicate_count']}")
    print(f"Invalid FENs: {rep['invalid_fen_count']}")
    print(f"Illegal Moves: {rep['illegal_move_count']}")
    print(f"SAN Mismatches: {rep['san_mismatch_count']}")
    print(f"Missing Fields: {rep['missing_fields_count']}")
    print(f"Class Distribution: {rep['class_distribution']}")
    print(f"Category Distribution: {rep['category_distribution']}")
    print(f"Passed All Gates? {rep['is_valid']}")
    if not rep['is_valid']:
        exit(1)
