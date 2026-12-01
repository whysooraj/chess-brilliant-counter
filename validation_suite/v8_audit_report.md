# V8 Final Candidate Review and Reproducibility Audit

## Reproducibility Metadata
- Reproducibility status: `partial_nnue_embedded` (`nnue_verification_status=embedded_in_binary_not_separately_hashed`)
- Command: `/home/whysooraj/Projects/chess-brilliant-counter/.venv/bin/python scripts/v8_final_audit.py`
- Git commit: `240d93e9b7d2c4afb9279df8bd40ff7c908747ad`
- Dataset: `validation_suite/held_out_dataset_v4.json` (SHA-256: `ea835df6a59eb0f015be5b09e7fafb6db148c81d30b356db77ac1a87867d6b90`, seed: `20261201`)
- Engine binary: `/home/whysooraj/Projects/chess-brilliant-counter/bin/stockfish/stockfish-ubuntu-x86-64-avx2` (SHA-256: `6b087694916228c905a5e14db74cca8c7e5643602226af1fa5d42353c455b9f9`)
- NNUE identity: `{"engine_id": "Stockfish 18", "EvalFile": "nn-c288c895ea92.nnue", "EvalFileSmall": "nn-37f18f62d772.nnue"}`
- Classifier config: `default_time=0.4`, `deep_time=1.2`, `multipv=2`, `exclude_forced_moves=True`

## Forced-Move Policy
- Default (`exclude_forced_moves=True`): rejects 1 of 3 V4 candidates (`35. Kg2` in game `167543451010`).
- No Chess.com parity is claimed.

## PGN Provenance Comparison
| Game ID | Archive Source | Orig Plies | Recon Plies | Exact Move Match | Metadata Match | Orig Result | Orig SHA-256 (prefix) | Recon SHA-256 (prefix) |
| --- | --- | ---: | ---: | --- | --- | --- | --- | --- |
| 173067152800 | data/archives/2026_08.json | 131 | 131 | True | False | 1-0 | `931e8c80d81c` | `b53df6dfad5b` |
| 185245413798 | data/archives/2026_10.json | 70 | 70 | True | False | 0-1 | `53ba87a4fab0` | `3318d85fc411` |
| 167543451010 | data/archives/2026_04.json | 77 | 77 | True | False | 1-0 | `d9d7887a2fed` | `9ebeedde63b7` |

## Candidate-Level Audit (All Human Verdicts: `unreviewed`)
### heldout4_013_173067152800 (46. Bc3)
- FEN before: `8/1P6/5k2/B3b3/5r2/4K3/P7/8 w - - 10 46`
- Played: `Bc3` (`a5c3`) | Engine best: `Bc3` (`a5c3`)
- Eval before: `7` | Eval after: `0`
- Best continuation: `46. Bc3 Ke6 47. Bxe5 Rb4 48. b8=Q Rxb8 49. Bxb8`
- Strongest opponent response: `46... Rb4 (eval -10 cp)`
- Material sacrificed: Bishop on c3 (SEE = -330 cp if captured with 46... Bxc3)
- Compensation: Deflection/pin: 46... Bxc3 allows 47. b8=Q or 47. Kxf4; unique move holding 0.00 draw.
- Forced move: `False` | Default policy: `brilliant` | Policy disabled: `brilliant`
- Analysis duration: `2.971s` | Human verdict: `unreviewed`

### heldout4_046_185245413798 (18. Bxa2+)
- FEN before: `r2qr1k1/pp3ppp/2n1b3/8/3PQ3/2B3P1/PP5P/1K1R2NR b - - 4 18`
- Played: `Bxa2+` (`e6a2`) | Engine best: `Bxa2+` (`e6a2`)
- Eval before: `682` | Eval after: `725`
- Best continuation: `18... Bxa2+ 19. Kxa2 Rxe4 20. Nh3 Qd5+ 21. Ka1 Qf5`
- Strongest opponent response: `19. Kxa2 (eval -670 cp for White)`
- Material sacrificed: Bishop on a2 (SEE = -230 cp)
- Compensation: King deflection winning the undefended queen on e4 in an already winning (+6.56) position.
- Forced move: `False` | Default policy: `borderline` | Policy disabled: `borderline`
- Analysis duration: `2.973s` | Human verdict: `unreviewed`

### heldout4_055_167543451010 (35. Kg2)
- FEN before: `6nr/1P3k2/8/4R3/p1P3p1/8/P4P2/3R2Kr w - - 1 35`
- Played: `Kg2` (`g1g2`) | Engine best: `Kg2` (`g1g2`)
- Eval before: `0` | Eval after: `0`
- Best continuation: `35. Kg2 Rh2+ 36. Kg3 Rh3+ 37. Kg2 (perpetual check)`
- Strongest opponent response: `35... Rh2+ (eval 0 cp)`
- Material sacrificed: Rook on d1 left en prise (gain = 500 cp)
- Compensation: Only legal move out of check; 35... Rxd1 allows 36. b8=Q.
- Forced move: `True` | Default policy: `rejected` | Policy disabled: `brilliant`
- Analysis duration: `0.0s` | Human verdict: `unreviewed`

## Remaining Limitations
- All three candidates remain `unreviewed` by a human.
- Raw centipawn evaluations under time-limited search (`1.2s`) can still vary slightly across runs even with `threads=1` and `clear_hash()`.
- `Bxa2+` (`185245413798`) occurs in an already winning position (+6.56) and should be reviewed for whether it meets human brilliant criteria.
