# Independent Classification Validation Report

- **Validation Timestamp**: 2026-11-30 23:53:47
- **Dataset Path**: `validation_suite/validation_dataset.json`
- **Dataset SHA-256**: `d1e21602a3685d0e8c3c6a6ea7ca5af871985e5883b420bc005c9625434bed8a`
- **Engine Signature**: `Stockfish_18_aebcb2cba23491cc_embedded_nnue`
- **Search Parameters**: Threads: 4, Hash: 1024MB, Deep Time: 1.0s, MultiPV: 2
- **Dataset Integrity**: **PASSED** (Unique: 225/225, Duplicates: 0, Invalid FENs: 0, Illegal Moves: 0)

---

## 1. Ground Truth Dataset Composition

| Split | Count | Source / Verification Method |
|---|---|---|
| **Human-Verified Master Sacrifices** | 25 | Replayed tournament PGNs (Morphy, Fischer, Carlsen, Kasparov, Marshall, etc.) |
| **Quiet Positional Moves** | 50 | Extracted from real archive games (SEE == 0, quiet non-tactical) |
| **Advantageous Captures** | 50 | Real games, free piece captures (SEE >= +100 cp) |
| **Equal Material Trades** | 50 | Real games, equal piece trades (SEE == 0 cp) |
| **Tactical Blunders / Hung Pieces** | 50 | Real games, undefended piece gifts (SEE <= -250 cp) |
| **Total Benchmark Positions** | **225** | **100% Unique positions across all categories** |

---

## 2. Segregated Evaluation Metrics

### A. Confirmed Brilliant (`!!` Strict Tier)
*Evaluates whether a move is definitively brilliant without dilution.*

| Metric | Result | Interpretation |
|---|---|---|
| **True Positives (TP)** | **20** | Authentic brilliant sacrifices correctly detected |
| **False Positives (FP)** | **0** | Non-brilliant moves mistakenly flagged as `brilliant` |
| **False Negatives (FN)** | **5** | True brilliancies missed or downgraded |
| **True Negatives (TN)** | **200** | Non-brilliant moves correctly rejected/borderline |
| **Strict Precision** | **100.00%** | Ratio of true brilliancies among all `brilliant` predictions |
| **Strict Recall** | **80.00%** | Percentage of master brilliancies found |
| **Strict F1 Score** | **0.8889** | Harmonic mean of strict precision and recall |

### B. Broad Candidate Screening (`brilliant` + `borderline`)
*Evaluates screening coverage across sacrifices, near-best choices, and crushing sacrifices.*

| Metric | Result |
|---|---|
| **True Positives (TP)** | **22** |
| **False Positives (FP)** | **2** |
| **False Negatives (FN)** | **3** |
| **True Negatives (TN)** | **198** |
| **Broad Precision** | **91.67%** |
| **Broad Recall** | **88.00%** |
| **Broad F1 Score** | **0.8980** |

### C. False-Positive Leakage on Negative Classes
*Measures filter immunity against non-sacrificial moves, trades, and blunders.*

| Negative Category | Total Tested | Leaked as Brilliant | Leaked as Borderline | Rejection Specificity |
|---|---|---|---|---|
| Quiet Positional Moves | 50 | 0 | 0 | **100.0%** |
| Advantageous Captures | 50 | 0 | 0 | **100.0%** |
| Equal Material Trades | 50 | 0 | 0 | **100.0%** |
| Hung Piece Blunders | 50 | 0 | 2 | **100.0%** |
| **Overall Negative Specificity** | **200** | **0 (0.0%)** | **2 (1.0%)** | **99.0%** |

---

## 3. Detailed Audit of Misclassified Positions (7)

### `brill_008_anderssen_kieseritzky_qf6`
- **Source**: Adolf Anderssen vs Lionel Kieseritzky (London 1851)
- **FEN**: `r1bk2nr/p2p1pNp/n2B4/1p1NP2P/6P1/3P1Q2/P1P1K3/q5b1 w - - 1 22`
- **Move**: `Qf6+` (`f3f6`)
- **Expected**: `brilliant` | **Predicted**: `borderline`
- **Engine Eval**: Before: `9998`, After: `9999`, Acceptance: `9999`
- **Notes / Trigger**: Position was already crushing before move (eval=9998); Sacrifice played in already winning position
- **Historical / Tactical Context**: Anderssen sacrifices queen on f6: 22... Nxf6 23. Be7# delivering pure minor piece checkmate.

---
### `brill_010_nezhmetdinov_chernikov_qxf6`
- **Source**: Rashid Nezhmetdinov vs Oleg Chernikov (Rostov-on-Don 1962)
- **FEN**: `r1b2rk1/pp1ppp1p/5bp1/q7/3nP2Q/1BN1B3/PPP2PPP/R4RK1 w - - 4 12`
- **Move**: `Qxf6` (`h4f6`)
- **Expected**: `brilliant` | **Predicted**: `borderline`
- **Engine Eval**: Before: `31`, After: `9`, Acceptance: `142`
- **Notes / Trigger**: Near-best genuine sacrifice within rating tolerance
- **Historical / Tactical Context**: Nezhmetdinov sacrifices queen for bishop and knight, launching an unanswerable initiative.

---
### `brill_012_tal_larsen_nd5`
- **Source**: Mikhail Tal vs Bent Larsen (Bled 1965)
- **FEN**: `rqb2rk1/3nbppp/p2pp3/6P1/1p1BPP2/2NB1Q2/PPP4P/2KR3R w - - 0 16`
- **Move**: `Nd5` (`c3d5`)
- **Expected**: `brilliant` | **Predicted**: `rejected`
- **Engine Eval**: Before: `55`, After: `-82`, Acceptance: `-114`
- **Notes / Trigger**: Not best move (drop=137cp, best=c3e2); Position after move lacks compensation (eval=-82)
- **Historical / Tactical Context**: Tal offers knight on d5: 16... exd5 17. exd5 f5 18. Rde1 Rf7 19. h4 Bb7 with crushing kingside breakthrough.

---
### `brill_019_marshall_burn_bxh7`
- **Source**: Frank Marshall vs Amos Burn (Paris 1900)
- **FEN**: `rn1q1rk1/pb3ppp/1p3b2/2pp4/3P3P/2NBPN2/PP3PP1/R2QK2R w KQ - 0 11`
- **Move**: `Bxh7+` (`d3h7`)
- **Expected**: `brilliant` | **Predicted**: `rejected`
- **Engine Eval**: Before: `-16`, After: `-75`, Acceptance: `-78`
- **Notes / Trigger**: Not best move (drop=59cp, best=h4h5); Position after move lacks compensation (eval=-75)
- **Historical / Tactical Context**: Textbook sound Greek Gift with h4 pawn supported: 11. Bxh7+! Kxh7 12. Ng5+ Kh6 13. Qc2 g6 14. h5.

---
### `brill_020_geller_euwe_rh8`
- **Source**: Efim Geller vs Max Euwe (Zurich 1953)
- **FEN**: `2r1nr2/pb1p1kpQ/4qp1B/1p6/3P3R/P5N1/6PP/R5K1 b - - 2 22`
- **Move**: `Rh8` (`f8h8`)
- **Expected**: `brilliant` | **Predicted**: `rejected`
- **Engine Eval**: Before: `65`, After: `11`, Acceptance: `16`
- **Notes / Trigger**: Not best move (drop=54cp, best=c8c3)
- **Historical / Tactical Context**: Euwe offers rook on h8: 23. Qxh8 Rc2! activating rook on the 7th rank with decisive counter-attack.

---
### `neg_blunder_034_188186157682`
- **Source**: xadrezhoops vs whysooraj (2026.11.28)
- **FEN**: `6rr/p3kpQ1/b1p1pp2/3p4/3P4/2P5/P1P2PPP/R3R1K1 w - - 3 20`
- **Move**: `Rxe6+` (`e1e6`)
- **Expected**: `rejected` | **Predicted**: `borderline`
- **Engine Eval**: Before: `780`, After: `788`, Acceptance: `814`
- **Notes / Trigger**: Position was already crushing before move (eval=780); Sacrifice played in already winning position
- **Historical / Tactical Context**: Moving piece into undefended capture with severe material loss (SEE <= -250 cp).

---
### `neg_blunder_041_188151567424`
- **Source**: whysooraj vs SideWinder545818 (2026.11.27)
- **FEN**: `8/6rk/7p/3P2p1/P2QP3/8/6PP/6K1 w - - 1 32`
- **Move**: `Qxg7+` (`d4g7`)
- **Expected**: `rejected` | **Predicted**: `borderline`
- **Engine Eval**: Before: `877`, After: `1271`, Acceptance: `9988`
- **Notes / Trigger**: Position was already crushing before move (eval=877); Sacrifice played in already winning position
- **Historical / Tactical Context**: Moving piece into undefended capture with severe material loss (SEE <= -250 cp).

---
