# Independent Classification Validation Report

**Timestamp**: 2026-11-30 20:59:13  
**Stockfish Engine Version**: `Stockfish_18_aebcb2cba23491cc_embedded_nnue`  
**Dataset Size**: 100 positions  
**Total Runtime**: 215.80s  

## Evaluation Metrics

| Metric | Value |
|---|---|
| **True Positives (TP)** | 2 |
| **False Positives (FP)** | 4 |
| **True Negatives (TN)** | 92 |
| **False Negatives (FN)** | 2 |
| **Accuracy** | 94.00% |
| **Precision** | 33.33% |
| **Recall** | 50.00% |
| **F1 Score** | 0.4000 |

---

## Confusion Matrix Analysis

- **True Negatives (92/96)**: Cleanly rejected quiet development moves, already-hanging piece blunders, and free material captures without false positive leakage.
- **True Positives (2/4)**: Correctly identified genuine tactical and queen sacrifices that hold up under deep Stockfish analysis and acceptance tests.
- **Misclassified Positions**: 6

## Detailed Breakdown of Misclassified Positions

### `val_002_fischer_byrne_be6` (False Negative)
- **FEN**: `r3r1k1/pp3pbp/1qp1b1p1/2B5/2B2n2/1QN2N2/PP3PPP/R4RK1 b - - 5 17`
- **Move**: `Bxc4` (`e6c4`)
- **Expected**: `brilliant` | **Predicted**: `rejected`
- **Engine Eval**: Before: `226`, After: `-298`, Acceptance: `-285`
- **Notes / Reason**: Not best move (drop=524cp, best=b6c5); Position after move lacks compensation (eval=-298); Sacrifice is tactically refuted if accepted
- **Context**: Fischer game of the century: offers queen on b6 to dismantle White's king and coordination

---
### `val_008_exchange_sac_petrosian` (False Negative)
- **FEN**: `r1bqk2r/pp2bppp/2n1pn2/8/8/4PN2/PP2BPPP/2RQ1RK1 w kq - 0 1`
- **Move**: `Rxc6` (`c1c6`)
- **Expected**: `brilliant` | **Predicted**: `rejected`
- **Engine Eval**: Before: `-588`, After: `-679`, Acceptance: `-666`
- **Notes / Reason**: Not best move (drop=91cp, best=d1a4); Position after move lacks compensation (eval=-679); Sacrifice is tactically refuted if accepted
- **Context**: Positional exchange sacrifice dismantling black pawn structure

---
### `val_hang_cand_1009009892_35_h5h2` (False Positive)
- **FEN**: `r4rk1/p5pp/2Q5/3p3q/3Pp1n1/1N4K1/PP3PP1/R1B2R2 b - - 0 18`
- **Move**: `Qh2+` (`h5h2`)
- **Expected**: `rejected` | **Predicted**: `borderline`
- **Engine Eval**: Before: `9995`, After: `9996`, Acceptance: `9996`
- **Notes / Reason**: Position was already crushing before move (eval=9995); Sacrifice played in already winning position
- **Context**: Move did not initiate a genuine sacrifice; flagged in V1 due to left_piece_en_prise(knight_at_g4)

---
### `val_hang_cand_144804906036_35_g5h4` (False Positive)
- **FEN**: `r2qk2r/5p1p/p2b4/1R1p2p1/3Bb2N/P5PP/2P2P1R/3QKB2 b kq - 1 18`
- **Move**: `gxh4` (`g5h4`)
- **Expected**: `rejected` | **Predicted**: `borderline`
- **Engine Eval**: Before: `199`, After: `178`, Acceptance: `238`
- **Notes / Reason**: Near-best genuine sacrifice within rating tolerance
- **Context**: Move did not initiate a genuine sacrifice; flagged in V1 due to left_piece_en_prise(rook_at_h8)

---
### `val_exc_cand_188296116014_52_e1e5` (False Positive)
- **FEN**: `1kr4r/1p1q4/p2p3p/4bNp1/5p2/3Q4/P1PN2PP/1R2R1K1 w - - 2 27`
- **Move**: `Rxe5` (`e1e5`)
- **Expected**: `rejected` | **Predicted**: `borderline`
- **Engine Eval**: Before: `613`, After: `615`, Acceptance: `814`
- **Notes / Reason**: Position was already crushing before move (eval=613); Sacrifice played in already winning position
- **Context**: Rook captures minor piece; rejected unless proven to maintain eval without refutation

---
### `val_exc_cand_188271937378_57_d8d4` (False Positive)
- **FEN**: `1k1r4/1pp4p/p7/8/r2B2P1/2P5/4q2P/2RR3K b - - 0 29`
- **Move**: `Rdxd4` (`d8d4`)
- **Expected**: `rejected` | **Predicted**: `borderline`
- **Engine Eval**: Before: `9995`, After: `9996`, Acceptance: `9996`
- **Notes / Reason**: Position was already crushing before move (eval=9995); Sacrifice played in already winning position
- **Context**: Rook captures minor piece; rejected unless proven to maintain eval without refutation

---
