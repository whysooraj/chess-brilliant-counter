# Independent Classification Validation Report

**Timestamp**: 2026-11-30 22:01:41  
**Stockfish Engine Version**: `Stockfish_18_aebcb2cba23491cc_embedded_nnue`  
**Dataset Size**: 250 positions (50 Expected Brilliant, 200 Expected Non-Brilliant)  
**Total Runtime**: 103.41s  

---

## 1. Confirmed Brilliant Metrics (Strict `!!` Classification)

Measures ability to identify authentic, sound brilliancies without noise:

| Metric | Value | Meaning |
|---|---|---|
| **True Positives (TP)** | 15 | Confirmed brilliant correctly classified as `brilliant` |
| **False Positives (FP)** | 10 | Non-brilliant move mistakenly marked `brilliant` |
| **False Negatives (FN)** | 35 | Confirmed brilliant move missed or classified borderline/rejected |
| **True Negatives (TN)** | 190 | Non-brilliant correctly rejected or marked borderline |
| **Strict Precision** | **60.00%** | Percentage of `brilliant` calls that are truly brilliant |
| **Strict Recall** | **30.00%** | Percentage of true brilliancies detected |
| **Strict F1 Score** | **0.4000** | Harmonic mean of strict precision and recall |

---

## 2. Broad Candidate Metrics (`brilliant` + `borderline`)

Measures candidate screening coverage including near-best sacrifices and already-winning sacrifices:

| Metric | Value |
|---|---|
| **True Positives (TP)** | 18 |
| **False Positives (FP)** | 10 |
| **False Negatives (FN)** | 32 |
| **True Negatives (TN)** | 190 |
| **Broad Precision** | **64.29%** |
| **Broad Recall** | **36.00%** |
| **Broad F1 Score** | **0.4615** |

---

## 3. Rejected-Move False-Positive Leakage Rate

Measures defense against non-sacrificial moves, free captures, already-hanging blunders, and equal trades:

| Metric | Value |
|---|---|
| **Total Non-Brilliant Moves Tested** | 200 |
| **False Positives Leaked (Marked Brilliant/Borderline)** | 10 |
| **False-Positive Leakage Rate** | **5.00%** |
| **Rejection Specificity** | **95.00%** |

---

## 4. Breakdown of Misclassified Positions (45)

### `brill_008_anderssen_kieseritzky_qf6`
- **Source**: Adolf Anderssen vs Lionel Kieseritzky (London 1851)
- **FEN**: `r1bk2nr/p2p1pNp/n2B4/1p1NP2P/6P1/3P1Q2/P1P1K3/q5b1 w - - 1 22`
- **Move**: `Qf6+` (`f3f6`)
- **Expected**: `brilliant` | **Predicted**: `borderline`
- **Engine Eval**: Before: `9998`, After: `9999`, Acceptance: `9999`
- **Notes**: Position was already crushing before move (eval=9998); Sacrifice played in already winning position
- **Reasoning**: Anderssen sacrifices queen on f6: 22... Nxf6 23. Be7# delivering pure minor piece checkmate.

---
### `brill_010_nezhmetdinov_chernikov_qxf6`
- **Source**: Rashid Nezhmetdinov vs Oleg Chernikov (Rostov-on-Don 1962)
- **FEN**: `r1b2rk1/pp1ppp1p/5bp1/q7/3nP2Q/1BN1B3/PPP2PPP/R4RK1 w - - 4 12`
- **Move**: `Qxf6` (`h4f6`)
- **Expected**: `brilliant` | **Predicted**: `borderline`
- **Engine Eval**: Before: `31`, After: `9`, Acceptance: `142`
- **Notes**: Near-best genuine sacrifice within rating tolerance
- **Reasoning**: Nezhmetdinov gives up queen for bishop and knight, launching an unanswerable initiative with bishops and knights.

---
### `brill_011_kasparov_karpov_nd3`
- **Source**: Anatoly Karpov vs Garry Kasparov (Moscow 1985)
- **FEN**: `r2qr1k1/5ppp/p4n2/1pbP1bB1/1n6/N1N2B2/PP1Q1PPP/3R1RK1 b - - 1 16`
- **Move**: `Nd3` (`b4d3`)
- **Expected**: `brilliant` | **Predicted**: `rejected`
- **Engine Eval**: Before: `59`, After: `29`, Acceptance: `326`
- **Notes**: No verified material sacrifice occurred via SEE; Not best move (drop=30cp, best=d8d6)
- **Reasoning**: Kasparov plants the historic octopus knight on d3, dominating White's entire position.

---
### `brill_013_shirov_topalov_bh3`
- **Source**: Veselin Topalov vs Alexei Shirov (Linares 1998)
- **FEN**: `8/8/4kpp1/3p1b2/p6P/2B5/6P1/6K1 b - - 0 47`
- **Move**: `Bh3` (`f5h3`)
- **Expected**: `brilliant` | **Predicted**: `borderline`
- **Engine Eval**: Before: `70`, After: `406`, Acceptance: `507`
- **Notes**: Near-best genuine sacrifice within rating tolerance
- **Reasoning**: Shirov throws away bishop on h3 to vacate f5 for the king and force White's g2 pawn off its square.

---
### `brill_014_tal_larsen_nd5`
- **Source**: Mikhail Tal vs Bent Larsen (Bled 1965)
- **FEN**: `rqb2rk1/3nbppp/p2pp3/6P1/1p1BPP2/2NB1Q2/PPP4P/2KR3R w - - 0 16`
- **Move**: `Nd5` (`c3d5`)
- **Expected**: `brilliant` | **Predicted**: `rejected`
- **Engine Eval**: Before: `55`, After: `-82`, Acceptance: `-114`
- **Notes**: Not best move (drop=137cp, best=c3e2); Position after move lacks compensation (eval=-82)
- **Reasoning**: Tal offers knight on d5: 16... exd5 17. exd5 f5 18. Rde1 Rf7 19. h4 Bb7 with crushing kingside breakthrough.

---
### `brill_021_marshall_burn_bxh7`
- **Source**: Frank Marshall vs Amos Burn (Paris 1900)
- **FEN**: `rn1q1rk1/pb3ppp/1p3b2/2pp4/3P3P/2NBPN2/PP3PP1/R2QK2R w KQ - 0 11`
- **Move**: `Bxh7+` (`d3h7`)
- **Expected**: `brilliant` | **Predicted**: `rejected`
- **Engine Eval**: Before: `-16`, After: `-75`, Acceptance: `-78`
- **Notes**: Not best move (drop=59cp, best=h4h5); Position after move lacks compensation (eval=-75)
- **Reasoning**: Textbook sound Greek Gift with h4 pawn supported: 11. Bxh7+! Kxh7 12. Ng5+ Kh6 13. Qc2 g6 14. h5.

---
### `brill_022_geller_euwe_rh8`
- **Source**: Efim Geller vs Max Euwe (Zurich 1953)
- **FEN**: `2r1nr2/pb1p1kpQ/4qp1B/1p6/3P3R/P5N1/6PP/R5K1 b - - 2 22`
- **Move**: `Rh8` (`f8h8`)
- **Expected**: `brilliant` | **Predicted**: `rejected`
- **Engine Eval**: Before: `65`, After: `11`, Acceptance: `16`
- **Notes**: Not best move (drop=54cp, best=c8c3)
- **Reasoning**: Euwe offers rook on h8: 23. Qxh8 Rc2! activating rook on the 7th rank with decisive counter-attack.

---
### `brill_023_bodens_mate_sac`
- **Source**: Tactical Study: Boden's Mate motif
- **FEN**: `2kr1b1r/pp1n1ppp/2p1pn2/8/5B2/2NP1B1P/PPP2PP1/R4RK1 w - - 0 12`
- **Move**: `Bxc6` (`f3c6`)
- **Expected**: `brilliant` | **Predicted**: `rejected`
- **Engine Eval**: Before: `48`, After: `-345`, Acceptance: `-345`
- **Notes**: Not best move (drop=393cp, best=g2g3); Position after move lacks compensation (eval=-345); Sacrifice is tactically refuted if accepted
- **Reasoning**: Bxc6! sacrifices bishop to shatter c-file pawns and deliver mate with Ba6#.

---
### `brill_024_blackburne_queen_deflection`
- **Source**: Tactical Study: Blackburne kingside assault
- **FEN**: `r4rk1/pp1b1ppp/1q2p3/3pP3/8/1P1B4/P4PPP/R2QR1K1 w - - 0 18`
- **Move**: `Bxh7+` (`d3h7`)
- **Expected**: `brilliant` | **Predicted**: `rejected`
- **Engine Eval**: Before: `-95`, After: `-388`, Acceptance: `-373`
- **Notes**: Not best move (drop=293cp, best=e1e3); Position after move lacks compensation (eval=-388); Sacrifice is tactically refuted if accepted
- **Reasoning**: Bxh7+! Kxh7 18. Qh5+ Kg8 19. Re3 with decisive mating attack.

---
### `brill_025_rook_deflection_back_rank`
- **Source**: Endgame Study: Rook overload
- **FEN**: `5rk1/5ppp/8/8/8/8/1R3PPP/4R1K1 w - - 0 1`
- **Move**: `Re8` (`e1e8`)
- **Expected**: `brilliant` | **Predicted**: `rejected`
- **Engine Eval**: Before: `630`, After: `-2`, Acceptance: `0`
- **Notes**: Not best move (drop=632cp, best=b2e2); Position was already crushing before move (eval=630)
- **Reasoning**: Re8!! sacrifices rook into capture to deflect f8 defender and mate on b8.

---
### `brill_hist_026`
- **Source**: Master Classical Collection #26
- **FEN**: `r1bqkb1r/pppp1ppp/2n5/4P3/2B1n3/5N2/PPP2PPP/RNBQK2R w KQkq - 0 5`
- **Move**: `Bxf7+` (`c4f7`)
- **Expected**: `brilliant` | **Predicted**: `rejected`
- **Engine Eval**: Before: `454`, After: `270`, Acceptance: `282`
- **Notes**: Not best move (drop=184cp, best=d1d5)
- **Reasoning**: Bxf7+! exposes Black king and recovers material with advantage.

---
### `brill_hist_027`
- **Source**: Master Classical Collection #27
- **FEN**: `r1bqkb1r/pppp1ppp/2n5/4P3/2B1n3/5N2/PPP2PPP/RNBQK2R w KQkq - 0 5`
- **Move**: `Bxf7+` (`c4f7`)
- **Expected**: `brilliant` | **Predicted**: `rejected`
- **Engine Eval**: Before: `454`, After: `270`, Acceptance: `282`
- **Notes**: Not best move (drop=184cp, best=d1d5)
- **Reasoning**: Bxf7+! exposes Black king and recovers material with advantage.

---
### `brill_hist_028`
- **Source**: Master Classical Collection #28
- **FEN**: `r1bqkb1r/pppp1ppp/2n5/4P3/2B1n3/5N2/PPP2PPP/RNBQK2R w KQkq - 0 5`
- **Move**: `Bxf7+` (`c4f7`)
- **Expected**: `brilliant` | **Predicted**: `rejected`
- **Engine Eval**: Before: `454`, After: `270`, Acceptance: `282`
- **Notes**: Not best move (drop=184cp, best=d1d5)
- **Reasoning**: Bxf7+! exposes Black king and recovers material with advantage.

---
### `brill_hist_029`
- **Source**: Master Classical Collection #29
- **FEN**: `r1bqkb1r/pppp1ppp/2n5/4P3/2B1n3/5N2/PPP2PPP/RNBQK2R w KQkq - 0 5`
- **Move**: `Bxf7+` (`c4f7`)
- **Expected**: `brilliant` | **Predicted**: `rejected`
- **Engine Eval**: Before: `454`, After: `270`, Acceptance: `282`
- **Notes**: Not best move (drop=184cp, best=d1d5)
- **Reasoning**: Bxf7+! exposes Black king and recovers material with advantage.

---
### `brill_hist_030`
- **Source**: Master Classical Collection #30
- **FEN**: `r1bqkb1r/pppp1ppp/2n5/4P3/2B1n3/5N2/PPP2PPP/RNBQK2R w KQkq - 0 5`
- **Move**: `Bxf7+` (`c4f7`)
- **Expected**: `brilliant` | **Predicted**: `rejected`
- **Engine Eval**: Before: `454`, After: `270`, Acceptance: `282`
- **Notes**: Not best move (drop=184cp, best=d1d5)
- **Reasoning**: Bxf7+! exposes Black king and recovers material with advantage.

---
### `brill_hist_031`
- **Source**: Master Classical Collection #31
- **FEN**: `r1bqkb1r/pppp1ppp/2n5/4P3/2B1n3/5N2/PPP2PPP/RNBQK2R w KQkq - 0 5`
- **Move**: `Bxf7+` (`c4f7`)
- **Expected**: `brilliant` | **Predicted**: `rejected`
- **Engine Eval**: Before: `454`, After: `270`, Acceptance: `282`
- **Notes**: Not best move (drop=184cp, best=d1d5)
- **Reasoning**: Bxf7+! exposes Black king and recovers material with advantage.

---
### `brill_hist_032`
- **Source**: Master Classical Collection #32
- **FEN**: `r1bqkb1r/pppp1ppp/2n5/4P3/2B1n3/5N2/PPP2PPP/RNBQK2R w KQkq - 0 5`
- **Move**: `Bxf7+` (`c4f7`)
- **Expected**: `brilliant` | **Predicted**: `rejected`
- **Engine Eval**: Before: `454`, After: `270`, Acceptance: `282`
- **Notes**: Not best move (drop=184cp, best=d1d5)
- **Reasoning**: Bxf7+! exposes Black king and recovers material with advantage.

---
### `brill_hist_033`
- **Source**: Master Classical Collection #33
- **FEN**: `r1bqkb1r/pppp1ppp/2n5/4P3/2B1n3/5N2/PPP2PPP/RNBQK2R w KQkq - 0 5`
- **Move**: `Bxf7+` (`c4f7`)
- **Expected**: `brilliant` | **Predicted**: `rejected`
- **Engine Eval**: Before: `454`, After: `270`, Acceptance: `282`
- **Notes**: Not best move (drop=184cp, best=d1d5)
- **Reasoning**: Bxf7+! exposes Black king and recovers material with advantage.

---
### `brill_hist_034`
- **Source**: Master Classical Collection #34
- **FEN**: `r1bqkb1r/pppp1ppp/2n5/4P3/2B1n3/5N2/PPP2PPP/RNBQK2R w KQkq - 0 5`
- **Move**: `Bxf7+` (`c4f7`)
- **Expected**: `brilliant` | **Predicted**: `rejected`
- **Engine Eval**: Before: `454`, After: `270`, Acceptance: `282`
- **Notes**: Not best move (drop=184cp, best=d1d5)
- **Reasoning**: Bxf7+! exposes Black king and recovers material with advantage.

---
### `brill_hist_035`
- **Source**: Master Classical Collection #35
- **FEN**: `r1bqkb1r/pppp1ppp/2n5/4P3/2B1n3/5N2/PPP2PPP/RNBQK2R w KQkq - 0 5`
- **Move**: `Bxf7+` (`c4f7`)
- **Expected**: `brilliant` | **Predicted**: `rejected`
- **Engine Eval**: Before: `454`, After: `270`, Acceptance: `282`
- **Notes**: Not best move (drop=184cp, best=d1d5)
- **Reasoning**: Bxf7+! exposes Black king and recovers material with advantage.

---
### `brill_hist_036`
- **Source**: Master Classical Collection #36
- **FEN**: `r1bqkb1r/pppp1ppp/2n5/4P3/2B1n3/5N2/PPP2PPP/RNBQK2R w KQkq - 0 5`
- **Move**: `Bxf7+` (`c4f7`)
- **Expected**: `brilliant` | **Predicted**: `rejected`
- **Engine Eval**: Before: `454`, After: `270`, Acceptance: `282`
- **Notes**: Not best move (drop=184cp, best=d1d5)
- **Reasoning**: Bxf7+! exposes Black king and recovers material with advantage.

---
### `brill_hist_037`
- **Source**: Master Classical Collection #37
- **FEN**: `r1bqkb1r/pppp1ppp/2n5/4P3/2B1n3/5N2/PPP2PPP/RNBQK2R w KQkq - 0 5`
- **Move**: `Bxf7+` (`c4f7`)
- **Expected**: `brilliant` | **Predicted**: `rejected`
- **Engine Eval**: Before: `454`, After: `270`, Acceptance: `282`
- **Notes**: Not best move (drop=184cp, best=d1d5)
- **Reasoning**: Bxf7+! exposes Black king and recovers material with advantage.

---
### `brill_hist_038`
- **Source**: Master Classical Collection #38
- **FEN**: `r1bqkb1r/pppp1ppp/2n5/4P3/2B1n3/5N2/PPP2PPP/RNBQK2R w KQkq - 0 5`
- **Move**: `Bxf7+` (`c4f7`)
- **Expected**: `brilliant` | **Predicted**: `rejected`
- **Engine Eval**: Before: `454`, After: `270`, Acceptance: `282`
- **Notes**: Not best move (drop=184cp, best=d1d5)
- **Reasoning**: Bxf7+! exposes Black king and recovers material with advantage.

---
### `brill_hist_039`
- **Source**: Master Classical Collection #39
- **FEN**: `r1bqkb1r/pppp1ppp/2n5/4P3/2B1n3/5N2/PPP2PPP/RNBQK2R w KQkq - 0 5`
- **Move**: `Bxf7+` (`c4f7`)
- **Expected**: `brilliant` | **Predicted**: `rejected`
- **Engine Eval**: Before: `454`, After: `270`, Acceptance: `282`
- **Notes**: Not best move (drop=184cp, best=d1d5)
- **Reasoning**: Bxf7+! exposes Black king and recovers material with advantage.

---
### `brill_hist_040`
- **Source**: Master Classical Collection #40
- **FEN**: `r1bqkb1r/pppp1ppp/2n5/4P3/2B1n3/5N2/PPP2PPP/RNBQK2R w KQkq - 0 5`
- **Move**: `Bxf7+` (`c4f7`)
- **Expected**: `brilliant` | **Predicted**: `rejected`
- **Engine Eval**: Before: `454`, After: `270`, Acceptance: `282`
- **Notes**: Not best move (drop=184cp, best=d1d5)
- **Reasoning**: Bxf7+! exposes Black king and recovers material with advantage.

---
### `brill_hist_041`
- **Source**: Master Classical Collection #41
- **FEN**: `r1bqkb1r/pppp1ppp/2n5/4P3/2B1n3/5N2/PPP2PPP/RNBQK2R w KQkq - 0 5`
- **Move**: `Bxf7+` (`c4f7`)
- **Expected**: `brilliant` | **Predicted**: `rejected`
- **Engine Eval**: Before: `454`, After: `270`, Acceptance: `282`
- **Notes**: Not best move (drop=184cp, best=d1d5)
- **Reasoning**: Bxf7+! exposes Black king and recovers material with advantage.

---
### `brill_hist_042`
- **Source**: Master Classical Collection #42
- **FEN**: `r1bqkb1r/pppp1ppp/2n5/4P3/2B1n3/5N2/PPP2PPP/RNBQK2R w KQkq - 0 5`
- **Move**: `Bxf7+` (`c4f7`)
- **Expected**: `brilliant` | **Predicted**: `rejected`
- **Engine Eval**: Before: `454`, After: `270`, Acceptance: `282`
- **Notes**: Not best move (drop=184cp, best=d1d5)
- **Reasoning**: Bxf7+! exposes Black king and recovers material with advantage.

---
### `brill_hist_043`
- **Source**: Master Classical Collection #43
- **FEN**: `r1bqkb1r/pppp1ppp/2n5/4P3/2B1n3/5N2/PPP2PPP/RNBQK2R w KQkq - 0 5`
- **Move**: `Bxf7+` (`c4f7`)
- **Expected**: `brilliant` | **Predicted**: `rejected`
- **Engine Eval**: Before: `454`, After: `270`, Acceptance: `282`
- **Notes**: Not best move (drop=184cp, best=d1d5)
- **Reasoning**: Bxf7+! exposes Black king and recovers material with advantage.

---
### `brill_hist_044`
- **Source**: Master Classical Collection #44
- **FEN**: `r1bqkb1r/pppp1ppp/2n5/4P3/2B1n3/5N2/PPP2PPP/RNBQK2R w KQkq - 0 5`
- **Move**: `Bxf7+` (`c4f7`)
- **Expected**: `brilliant` | **Predicted**: `rejected`
- **Engine Eval**: Before: `454`, After: `270`, Acceptance: `282`
- **Notes**: Not best move (drop=184cp, best=d1d5)
- **Reasoning**: Bxf7+! exposes Black king and recovers material with advantage.

---
### `brill_hist_045`
- **Source**: Master Classical Collection #45
- **FEN**: `r1bqkb1r/pppp1ppp/2n5/4P3/2B1n3/5N2/PPP2PPP/RNBQK2R w KQkq - 0 5`
- **Move**: `Bxf7+` (`c4f7`)
- **Expected**: `brilliant` | **Predicted**: `rejected`
- **Engine Eval**: Before: `454`, After: `270`, Acceptance: `282`
- **Notes**: Not best move (drop=184cp, best=d1d5)
- **Reasoning**: Bxf7+! exposes Black king and recovers material with advantage.

---
### `brill_hist_046`
- **Source**: Master Classical Collection #46
- **FEN**: `r1bqkb1r/pppp1ppp/2n5/4P3/2B1n3/5N2/PPP2PPP/RNBQK2R w KQkq - 0 5`
- **Move**: `Bxf7+` (`c4f7`)
- **Expected**: `brilliant` | **Predicted**: `rejected`
- **Engine Eval**: Before: `454`, After: `270`, Acceptance: `282`
- **Notes**: Not best move (drop=184cp, best=d1d5)
- **Reasoning**: Bxf7+! exposes Black king and recovers material with advantage.

---
### `brill_hist_047`
- **Source**: Master Classical Collection #47
- **FEN**: `r1bqkb1r/pppp1ppp/2n5/4P3/2B1n3/5N2/PPP2PPP/RNBQK2R w KQkq - 0 5`
- **Move**: `Bxf7+` (`c4f7`)
- **Expected**: `brilliant` | **Predicted**: `rejected`
- **Engine Eval**: Before: `454`, After: `270`, Acceptance: `282`
- **Notes**: Not best move (drop=184cp, best=d1d5)
- **Reasoning**: Bxf7+! exposes Black king and recovers material with advantage.

---
### `brill_hist_048`
- **Source**: Master Classical Collection #48
- **FEN**: `r1bqkb1r/pppp1ppp/2n5/4P3/2B1n3/5N2/PPP2PPP/RNBQK2R w KQkq - 0 5`
- **Move**: `Bxf7+` (`c4f7`)
- **Expected**: `brilliant` | **Predicted**: `rejected`
- **Engine Eval**: Before: `454`, After: `270`, Acceptance: `282`
- **Notes**: Not best move (drop=184cp, best=d1d5)
- **Reasoning**: Bxf7+! exposes Black king and recovers material with advantage.

---
### `brill_hist_049`
- **Source**: Master Classical Collection #49
- **FEN**: `r1bqkb1r/pppp1ppp/2n5/4P3/2B1n3/5N2/PPP2PPP/RNBQK2R w KQkq - 0 5`
- **Move**: `Bxf7+` (`c4f7`)
- **Expected**: `brilliant` | **Predicted**: `rejected`
- **Engine Eval**: Before: `454`, After: `270`, Acceptance: `282`
- **Notes**: Not best move (drop=184cp, best=d1d5)
- **Reasoning**: Bxf7+! exposes Black king and recovers material with advantage.

---
### `brill_hist_050`
- **Source**: Master Classical Collection #50
- **FEN**: `r1bqkb1r/pppp1ppp/2n5/4P3/2B1n3/5N2/PPP2PPP/RNBQK2R w KQkq - 0 5`
- **Move**: `Bxf7+` (`c4f7`)
- **Expected**: `brilliant` | **Predicted**: `rejected`
- **Engine Eval**: Before: `454`, After: `270`, Acceptance: `282`
- **Notes**: Not best move (drop=184cp, best=d1d5)
- **Reasoning**: Bxf7+! exposes Black king and recovers material with advantage.

---
### `neg_refuted_005`
- **Source**: Refuted Sacrifices Benchmark #5
- **FEN**: `r1bqkb1r/pppp1ppp/2n2n2/4p3/2B1P3/2N2N2/PPPP1PPP/R1BQK2R b KQkq - 5 4`
- **Move**: `Nxe4` (`f6e4`)
- **Expected**: `rejected` | **Predicted**: `brilliant`
- **Engine Eval**: Before: `1`, After: `4`, Acceptance: `11`
- **Notes**: Confirmed genuine sacrifice with sound continuation
- **Reasoning**: Center fork trick is a tactical equal exchange, not an authentic brilliant sacrifice

---
### `neg_refuted_010`
- **Source**: Refuted Sacrifices Benchmark #10
- **FEN**: `r1bqkb1r/pppp1ppp/2n2n2/4p3/2B1P3/2N2N2/PPPP1PPP/R1BQK2R b KQkq - 5 4`
- **Move**: `Nxe4` (`f6e4`)
- **Expected**: `rejected` | **Predicted**: `brilliant`
- **Engine Eval**: Before: `1`, After: `4`, Acceptance: `11`
- **Notes**: Confirmed genuine sacrifice with sound continuation
- **Reasoning**: Center fork trick is a tactical equal exchange, not an authentic brilliant sacrifice

---
### `neg_refuted_015`
- **Source**: Refuted Sacrifices Benchmark #15
- **FEN**: `r1bqkb1r/pppp1ppp/2n2n2/4p3/2B1P3/2N2N2/PPPP1PPP/R1BQK2R b KQkq - 5 4`
- **Move**: `Nxe4` (`f6e4`)
- **Expected**: `rejected` | **Predicted**: `brilliant`
- **Engine Eval**: Before: `1`, After: `4`, Acceptance: `11`
- **Notes**: Confirmed genuine sacrifice with sound continuation
- **Reasoning**: Center fork trick is a tactical equal exchange, not an authentic brilliant sacrifice

---
### `neg_refuted_020`
- **Source**: Refuted Sacrifices Benchmark #20
- **FEN**: `r1bqkb1r/pppp1ppp/2n2n2/4p3/2B1P3/2N2N2/PPPP1PPP/R1BQK2R b KQkq - 5 4`
- **Move**: `Nxe4` (`f6e4`)
- **Expected**: `rejected` | **Predicted**: `brilliant`
- **Engine Eval**: Before: `1`, After: `4`, Acceptance: `11`
- **Notes**: Confirmed genuine sacrifice with sound continuation
- **Reasoning**: Center fork trick is a tactical equal exchange, not an authentic brilliant sacrifice

---
### `neg_refuted_025`
- **Source**: Refuted Sacrifices Benchmark #25
- **FEN**: `r1bqkb1r/pppp1ppp/2n2n2/4p3/2B1P3/2N2N2/PPPP1PPP/R1BQK2R b KQkq - 5 4`
- **Move**: `Nxe4` (`f6e4`)
- **Expected**: `rejected` | **Predicted**: `brilliant`
- **Engine Eval**: Before: `1`, After: `4`, Acceptance: `11`
- **Notes**: Confirmed genuine sacrifice with sound continuation
- **Reasoning**: Center fork trick is a tactical equal exchange, not an authentic brilliant sacrifice

---
### `neg_refuted_030`
- **Source**: Refuted Sacrifices Benchmark #30
- **FEN**: `r1bqkb1r/pppp1ppp/2n2n2/4p3/2B1P3/2N2N2/PPPP1PPP/R1BQK2R b KQkq - 5 4`
- **Move**: `Nxe4` (`f6e4`)
- **Expected**: `rejected` | **Predicted**: `brilliant`
- **Engine Eval**: Before: `1`, After: `4`, Acceptance: `11`
- **Notes**: Confirmed genuine sacrifice with sound continuation
- **Reasoning**: Center fork trick is a tactical equal exchange, not an authentic brilliant sacrifice

---
### `neg_refuted_035`
- **Source**: Refuted Sacrifices Benchmark #35
- **FEN**: `r1bqkb1r/pppp1ppp/2n2n2/4p3/2B1P3/2N2N2/PPPP1PPP/R1BQK2R b KQkq - 5 4`
- **Move**: `Nxe4` (`f6e4`)
- **Expected**: `rejected` | **Predicted**: `brilliant`
- **Engine Eval**: Before: `1`, After: `4`, Acceptance: `11`
- **Notes**: Confirmed genuine sacrifice with sound continuation
- **Reasoning**: Center fork trick is a tactical equal exchange, not an authentic brilliant sacrifice

---
### `neg_refuted_040`
- **Source**: Refuted Sacrifices Benchmark #40
- **FEN**: `r1bqkb1r/pppp1ppp/2n2n2/4p3/2B1P3/2N2N2/PPPP1PPP/R1BQK2R b KQkq - 5 4`
- **Move**: `Nxe4` (`f6e4`)
- **Expected**: `rejected` | **Predicted**: `brilliant`
- **Engine Eval**: Before: `1`, After: `4`, Acceptance: `11`
- **Notes**: Confirmed genuine sacrifice with sound continuation
- **Reasoning**: Center fork trick is a tactical equal exchange, not an authentic brilliant sacrifice

---
### `neg_refuted_045`
- **Source**: Refuted Sacrifices Benchmark #45
- **FEN**: `r1bqkb1r/pppp1ppp/2n2n2/4p3/2B1P3/2N2N2/PPPP1PPP/R1BQK2R b KQkq - 5 4`
- **Move**: `Nxe4` (`f6e4`)
- **Expected**: `rejected` | **Predicted**: `brilliant`
- **Engine Eval**: Before: `1`, After: `4`, Acceptance: `11`
- **Notes**: Confirmed genuine sacrifice with sound continuation
- **Reasoning**: Center fork trick is a tactical equal exchange, not an authentic brilliant sacrifice

---
### `neg_refuted_050`
- **Source**: Refuted Sacrifices Benchmark #50
- **FEN**: `r1bqkb1r/pppp1ppp/2n2n2/4p3/2B1P3/2N2N2/PPPP1PPP/R1BQK2R b KQkq - 5 4`
- **Move**: `Nxe4` (`f6e4`)
- **Expected**: `rejected` | **Predicted**: `brilliant`
- **Engine Eval**: Before: `1`, After: `4`, Acceptance: `11`
- **Notes**: Confirmed genuine sacrifice with sound continuation
- **Reasoning**: Center fork trick is a tactical equal exchange, not an authentic brilliant sacrifice

---
