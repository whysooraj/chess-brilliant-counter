# Held-Out Evaluation V4 (own moves only)

- Account: `whysooraj`; moves by the opponent are skipped before candidate detection
- Timestamp: 2026-12-01 12:40:37
- Dataset: `validation_suite/held_out_dataset_v4.json`, SHA-256 `ea835df6a59eb0f015be5b09e7fafb6db148c81d30b356db77ac1a87867d6b90`
- Sampling: seed `20261201`, 50 games, overlap with 283 historical game ids: 0
- Engine: `Stockfish_18_aebcb2cba23491cc_embedded_nnue`, threads 1, hash 256 MB, default time 0.3 s, deep time 1.0 s, MultiPV 2, assumed rating 1500
- Hash clear: verified before every candidate; result cache: disabled
- Runtime per run: [147.11, 147.45, 152.29, 155.65, 149.39] s

## 1. Scan

| Item | Count |
|---|---|
| Games sampled | 50 |
| Total moves in those games | 3402 |
| Your moves scanned | 1698 |
| Opponent moves skipped | 1704 |
| Candidate sacrifices (your moves only) | 59 |
| Predicted brilliant | 2 |
| Predicted borderline | 1 |
| Rejected | 56 |

Predicted brilliant per your moves: 2 / 1698 (0.118%). These are unreviewed classifier outputs, not confirmed brilliancies.

## 2. Reproducibility (same dataset, fresh engine process each run)

- Runs: 5; candidates: 59
- Predictions identical in every run: yes
- All recorded scores and notes identical in every run: NO
- Varying `best_uci`: 16 candidate(s): heldout4_004_170773662312, heldout4_020_172924552548, heldout4_022_172546135352, heldout4_023_172546135352, heldout4_030_171298394122, heldout4_031_173688179582, heldout4_032_173688179582, heldout4_042_166586437232, heldout4_044_170598985930, heldout4_045_171686565304
- Varying `eval_before`: 43 candidate(s): heldout4_001_169753430118, heldout4_002_184881650614, heldout4_003_170773662312, heldout4_004_170773662312, heldout4_006_170773662312, heldout4_008_173464855328, heldout4_009_173464855328, heldout4_010_173067152800, heldout4_011_173067152800, heldout4_012_173067152800
- Varying `eval_after`: 46 candidate(s): heldout4_001_169753430118, heldout4_002_184881650614, heldout4_003_170773662312, heldout4_006_170773662312, heldout4_007_184798211244, heldout4_008_173464855328, heldout4_009_173464855328, heldout4_010_173067152800, heldout4_011_173067152800, heldout4_012_173067152800
- Varying `acceptance_eval`: 48 candidate(s): heldout4_001_169753430118, heldout4_002_184881650614, heldout4_003_170773662312, heldout4_006_170773662312, heldout4_007_184798211244, heldout4_008_173464855328, heldout4_009_173464855328, heldout4_010_173067152800, heldout4_011_173067152800, heldout4_012_173067152800
- Varying `notes`: 49 candidate(s): heldout4_001_169753430118, heldout4_002_184881650614, heldout4_003_170773662312, heldout4_004_170773662312, heldout4_006_170773662312, heldout4_007_184798211244, heldout4_008_173464855328, heldout4_009_173464855328, heldout4_010_173067152800, heldout4_011_173067152800

## 3. Predicted brilliant (2), unreviewed

### `heldout4_013_173067152800` Bc3 (`a5c3`)
- Game `173067152800`, 2026.08.16, whysooraj vs parthi333-3, move 46 (you played white)
- FEN: `8/1P6/5k2/B3b3/5r2/4K3/P7/8 w - - 10 46`
- Detector: destination_sacrifice(see=-330)
- Engine: best `a5c3`, eval before 7, after 0, after best reply 277
- Classifier reasoning: Confirmed genuine sacrifice with sound continuation
- Review status: unreviewed prediction (human-confirmed: no)

### `heldout4_055_167543451010` Kg2 (`g1g2`)
- Game `167543451010`, 2026.04.19, whysooraj vs aytatila, move 35 (you played white)
- FEN: `6nr/1P3k2/8/4R3/p1P3p1/8/P4P2/3R2Kr w - - 1 35`
- Detector: newly_left_en_prise(rook_at_d1,gain=500)
- Engine: best `g1g2`, eval before 0, after 0, after best reply 678
- Classifier reasoning: Confirmed genuine sacrifice with sound continuation
- Review status: unreviewed prediction (human-confirmed: no)

## 4. Predicted borderline (1), unreviewed

### `heldout4_046_185245413798` Bxa2+ (`e6a2`)
- Game `185245413798`, 2026.10.13, BillytheMarlin vs whysooraj, move 18 (you played black)
- FEN: `r2qr1k1/pp3ppp/2n1b3/8/3PQ3/2B3P1/PP5P/1K1R2NR b - - 4 18`
- Detector: destination_sacrifice(see=-230)
- Engine: best `e6a2`, eval before 668, after 708, after best reply 743
- Classifier reasoning: Position was already crushing before move (eval=668); Sacrifice played in already winning position
- Review status: unreviewed prediction (human-confirmed: no)

## 5. Games

| Game | You | Date | Your moves | Opponent moves skipped |
|---|---|---|---|---|
| `169753430118` | white | 2026.06.05 | 55 | 54 |
| `184881650614` | black | 2026.10.06 | 29 | 30 |
| `170773662312` | white | 2026.06.27 | 66 | 66 |
| `184798211244` | black | 2026.10.04 | 37 | 38 |
| `173464855328` | white | 2026.08.24 | 22 | 22 |
| `173067152800` | white | 2026.08.16 | 66 | 65 |
| `184881614278` | white | 2026.10.06 | 20 | 19 |
| `174092182252` | black | 2026.09.06 | 37 | 37 |
| `173841143988` | black | 2026.09.01 | 39 | 39 |
| `184070568476` | black | 2026.09.19 | 20 | 21 |
| `170103507286` | white | 2026.06.12 | 17 | 16 |
| `168286393698` | black | 2026.05.05 | 26 | 27 |
| `172924552548` | white | 2026.08.13 | 45 | 45 |
| `174446648754` | black | 2026.09.14 | 38 | 38 |
| `174168693444` | black | 2026.09.08 | 7 | 8 |
| `172546135352` | white | 2026.08.05 | 29 | 29 |
| `186782502254` | white | 2026.11.08 | 45 | 45 |
| `184882208054` | black | 2026.10.06 | 17 | 18 |
| `167718451598` | black | 2026.04.23 | 23 | 23 |
| `170126869856` | black | 2026.06.13 | 31 | 32 |
| `171298394122` | black | 2026.07.08 | 23 | 24 |
| `172013457050` | white | 2026.07.24 | 32 | 32 |
| `174303761104` | black | 2026.09.11 | 31 | 31 |
| `173688179582` | black | 2026.08.29 | 49 | 50 |
| `167858598048` | black | 2026.04.26 | 38 | 39 |
| `170410197592` | black | 2026.06.19 | 36 | 36 |
| `166586437232` | white | 2026.03.29 | 14 | 13 |
| `185201964284` | black | 2026.10.12 | 32 | 33 |
| `170936780704` | white | 2026.06.30 | 26 | 26 |
| `170332856614` | white | 2026.06.17 | 41 | 40 |
| `170598985930` | white | 2026.06.23 | 45 | 45 |
| `172161971456` | white | 2026.07.27 | 31 | 31 |
| `169929264326` | white | 2026.06.09 | 29 | 29 |
| `171686565304` | white | 2026.07.17 | 48 | 47 |
| `185245413798` | black | 2026.10.13 | 35 | 35 |
| `165370628144` | white | 2026.03.01 | 47 | 47 |
| `171317525950` | black | 2026.07.09 | 37 | 38 |
| `173110013536` | white | 2026.08.17 | 33 | 32 |
| `170496316800` | black | 2026.06.21 | 56 | 57 |
| `172154484932` | black | 2026.07.27 | 26 | 27 |
| `170563499990` | black | 2026.06.22 | 48 | 49 |
| `171682553098` | black | 2026.07.17 | 16 | 17 |
| `167543451010` | white | 2026.04.19 | 39 | 38 |
| `170326757412` | white | 2026.06.17 | 28 | 28 |
| `167192732938` | black | 2026.04.12 | 80 | 80 |
| `168978973478` | black | 2026.05.20 | 18 | 18 |
| `167065885890` | white | 2026.04.09 | 7 | 6 |
| `184799434640` | black | 2026.10.04 | 35 | 36 |
| `174310811988` | white | 2026.09.11 | 30 | 30 |
| `173202336456` | white | 2026.08.19 | 19 | 18 |
