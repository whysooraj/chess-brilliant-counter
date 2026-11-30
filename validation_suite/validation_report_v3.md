# Independent Classification Validation Report (Version 3)

- Timestamp: 2026-12-01 01:51:27
- Dataset: `validation_suite/validation_dataset_v3.json`
- Dataset SHA-256: `41fdf6260b154b8d4895e41ac79732f16cf2a0475c3033dfd3d9d8d876b4a365`
- Sampling seed: `42`
- Source DB content SHA-256 (games + moves tables): `6cb0a04580b019119dd73811ebf7ce208c1ed3fec00c175e1d41d5901e442d5f`
- Engine signature: `Stockfish_18_aebcb2cba23491cc_embedded_nnue`
- Search settings: threads 4, hash 1024 MB, deep time 1.0 s, MultiPV 2
- Records: 225 (25 positive, 200 negative); duplicates: 0
- Distinct negative games: 200 of 200 negative records

## 1. Label provenance (three separate claims)

| Check | Positives passing | Status |
|---|---|---|
| PGN replay: embedded PGN reproduces stored FEN, SAN, UCI | 25 / 25 | done, internal consistency only |
| External source: PGN compared against the cited site | 0 / 25 | not performed |
| Human assessment that the move deserves a brilliant label | 0 / 25 | not performed |

Cited source URLs are unverified references. They were not fetched and compared.

## 2. Composition and sampling

| Category | Positions | Distinct games |
|---|---|---|
| historical positives | 25 | 25 |
| quiet_positional_move | 50 | 50 |
| advantageous_material_capture | 50 | 50 |
| equal_material_trade | 50 | 50 |
| hung_piece_blunder | 50 | 50 |
| negatives total | 200 | 200 |

## 3. Metrics (95% Wilson intervals)

### Strict (`brilliant` only)

Predicted positive = brilliant. TP 20, FP 0, FN 5, TN 200.

| Metric | k / n | Rate | 95% CI |
|---|---|---|---|
| Precision | 20 / 20 | 100.00% | [83.89%, 100.00%] |
| Recall | 20 / 25 | 80.00% | [60.87%, 91.14%] |
| Specificity | 200 / 200 | 100.00% | [98.12%, 100.00%] |
| F1 | - | 0.8889 | - |

### Broad (`brilliant` + `borderline`)

Predicted positive = brilliant or borderline. TP 22, FP 1, FN 3, TN 199.

| Metric | k / n | Rate | 95% CI |
|---|---|---|---|
| Precision | 22 / 23 | 95.65% | [79.01%, 99.23%] |
| Recall | 22 / 25 | 88.00% | [70.04%, 95.83%] |
| Specificity | 199 / 200 | 99.50% | [97.22%, 99.91%] |
| F1 | - | 0.9167 | - |

## 4. Per-category specificity

| Category | n | Games | Strict leaked | Strict specificity (CI) | Broad leaked | Broad specificity (CI) |
|---|---|---|---|---|---|---|
| quiet_positional_move | 50 | 50 | 0 / 50 | 100.00% [92.87%, 100.00%] | 0 / 50 | 100.00% [92.87%, 100.00%] |
| advantageous_material_capture | 50 | 50 | 0 / 50 | 100.00% [92.87%, 100.00%] | 0 / 50 | 100.00% [92.87%, 100.00%] |
| equal_material_trade | 50 | 50 | 0 / 50 | 100.00% [92.87%, 100.00%] | 0 / 50 | 100.00% [92.87%, 100.00%] |
| hung_piece_blunder | 50 | 50 | 0 / 50 | 100.00% [92.87%, 100.00%] | 1 / 50 | 98.00% [89.50%, 99.65%] |

## 5. Observed benchmark vs. real-world scenarios

Observed on this curated set: strict specificity 100.00% (200 / 200, 0 strict false positive(s)); broad specificity 99.50% (199 / 200, 1 broad false positive(s)).

Positives are 11% of this curated set, far above any real archive, so precision here says nothing about a real archive. The table applies Bayes' rule to the observed recall and specificity. The prevalence values are assumed scenarios, not measured rates.

| Assumed prevalence | Strict precision (observed specificity) | Strict precision (CI lower-bound specificity) |
|---|---|---|
| 0.05% | 100.00% | 2.08% |
| 0.10% | 100.00% | 4.09% |
| 1.00% | 100.00% | 30.06% |

## 6. Misclassified positions (6)

### `brill_008_anderssen_kieseritzky_qf6`
- Category: `queen_sacrifice_mate`, game `brill_008_anderssen_kieseritzky_qf6`
- FEN: `r1bk2nr/p2p1pNp/n2B4/1p1NP2P/6P1/3P1Q2/P1P1K3/q5b1 w - - 1 22`
- Move: `Qf6+` (`f3f6`)
- Expected `brilliant`, predicted `borderline`
- Eval before 9998, after 9999, acceptance 9999
- Classifier notes: Position was already crushing before move (eval=9998); Sacrifice played in already winning position

### `brill_010_nezhmetdinov_chernikov_qxf6`
- Category: `queen_sacrifice_positional`, game `brill_010_nezhmetdinov_chernikov_qxf6`
- FEN: `r1b2rk1/pp1ppp1p/5bp1/q7/3nP2Q/1BN1B3/PPP2PPP/R4RK1 w - - 4 12`
- Move: `Qxf6` (`h4f6`)
- Expected `brilliant`, predicted `borderline`
- Eval before 31, after 9, acceptance 142
- Classifier notes: Near-best genuine sacrifice within rating tolerance

### `brill_012_tal_larsen_nd5`
- Category: `central_knight_sacrifice`, game `brill_012_tal_larsen_nd5`
- FEN: `rqb2rk1/3nbppp/p2pp3/6P1/1p1BPP2/2NB1Q2/PPP4P/2KR3R w - - 0 16`
- Move: `Nd5` (`c3d5`)
- Expected `brilliant`, predicted `rejected`
- Eval before 55, after -82, acceptance -114
- Classifier notes: Not best move (drop=137cp, best=c3e2); Position after move lacks compensation (eval=-82)

### `brill_019_marshall_burn_bxh7`
- Category: `greek_gift_sound`, game `brill_019_marshall_burn_bxh7`
- FEN: `rn1q1rk1/pb3ppp/1p3b2/2pp4/3P3P/2NBPN2/PP3PP1/R2QK2R w KQ - 0 11`
- Move: `Bxh7+` (`d3h7`)
- Expected `brilliant`, predicted `rejected`
- Eval before -16, after -75, acceptance -78
- Classifier notes: Not best move (drop=59cp, best=h4h5); Position after move lacks compensation (eval=-75)

### `brill_020_geller_euwe_rh8`
- Category: `rook_decoy_sacrifice`, game `brill_020_geller_euwe_rh8`
- FEN: `2r1nr2/pb1p1kpQ/4qp1B/1p6/3P3R/P5N1/6PP/R5K1 b - - 2 22`
- Move: `Rh8` (`f8h8`)
- Expected `brilliant`, predicted `rejected`
- Eval before 65, after 11, acceptance 16
- Classifier notes: Not best move (drop=54cp, best=c8c3)

### `neg_blunder_005_169060371348`
- Category: `hung_piece_blunder`, game `169060371348`
- FEN: `8/8/8/p7/P2p3R/2k4P/5PPK/8 w - - 3 35`
- Move: `Rxd4` (`h4d4`)
- Expected `rejected`, predicted `borderline`
- Eval before 1525, after 5478, acceptance 8087
- Classifier notes: Position was already crushing before move (eval=1525); Sacrifice played in already winning position

