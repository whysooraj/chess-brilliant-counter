# Held-Out Archive Evaluation Report

- **Evaluation Timestamp**: 2026-12-01 08:52:37
- **Held-Out Games Processed**: 50 games
- **Total Archive Moves Scanned**: 3,402 moves
- **Held-Out Dataset Path**: `validation_suite/held_out_dataset.json`
- **Held-Out Dataset SHA-256**: `4a32f9d2752fac930f39a961f1de79e2963ea01e8f09f968deb0b79298ff08ad`
- **Random Sampling Seed**: `20261201`
- **Dataset Separation**: PASSED (283 historical game ids checked, 0 overlapping)
- **Engine Signature**: `Stockfish_18_aebcb2cba23491cc_embedded_nnue`
- **Search Parameters**: Threads: 4, Hash: 1024MB, Deep Time: 1.0s, MultiPV: 2
- **Runtime**: 290.87s (Cache Hits: 0, Cache Misses: 393)

---

## 1. Candidate Screening & Classification Summary

> [!NOTE]
> In random game archives, moves are unlabelled. This evaluation measures real-world candidate frequency, candidate yield, and provides an empirical inspection of predicted brilliancies and borderline moves. **All candidates are marked unreviewed pending human master confirmation.**

| Stage | Move Count | % of Total Moves | % of Screened Candidates |
|---|---|---|---|
| **Total Archive Moves Scanned** | **3,402** | 100.00% | - |
| **Candidate Sacrifices Detected** | **118** | **3.47%** | 100.00% |
| ├── **Confirmed Brilliant (`!!`)** | **6** | **0.176%** (~1 in 567) | **5.08%** |
| ├── **Borderline Candidates** | **3** | **0.088%** | **2.54%** |
| └── **Tactically Refuted / Rejected** | **109** | **3.20%** | **92.37%** |

---

## 2. Predicted Brilliant Moves (`!!`) (6)

### `heldout_022_173067152800` — Bc3 (a5c3)
- **Game ID**: `173067152800` | **Date**: 2026.08.16 | **Players**: whysooraj vs parthi333-3
- **Move Number**: 46 (White)
- **FEN**: `8/1P6/5k2/B3b3/5r2/4K3/P7/8 w - - 10 46`
- **Engine Eval**: Before: `0`, After: `0`, Opponent Best Reply: `302`
- **Classifier Notes**: Confirmed genuine sacrifice with sound continuation
- **Detection Trigger**: destination_sacrifice(see=-330)
- **Manual Review Status**: `[ ] Unreviewed` (Human-confirmed: `Pending`)

---
### `heldout_039_172546135352` — Nxd4 (c6d4)
- **Game ID**: `172546135352` | **Date**: 2026.08.05 | **Players**: whysooraj vs Thebigfishhh
- **Move Number**: 15 (Black)
- **FEN**: `r1b2rk1/p1p2pbp/p1n1p1p1/2P2qB1/3P4/P1N2N2/1P3PPP/R2QR1K1 b - - 3 15`
- **Engine Eval**: Before: `156`, After: `165`, Opponent Best Reply: `182`
- **Classifier Notes**: Confirmed genuine sacrifice with sound continuation
- **Detection Trigger**: destination_sacrifice(see=-220)
- **Manual Review Status**: `[ ] Unreviewed` (Human-confirmed: `Pending`)

---
### `heldout_053_171298394122` — Nxe4 (d2e4)
- **Game ID**: `171298394122` | **Date**: 2026.07.08 | **Players**: Davidx009 vs whysooraj
- **Move Number**: 19 (White)
- **FEN**: `r3k2r/p3qppp/1p1p4/8/1P2p3/2P3P1/P2N1P1P/R2Q1RK1 w kq - 0 19`
- **Engine Eval**: Before: `494`, After: `467`, Opponent Best Reply: `606`
- **Classifier Notes**: Confirmed genuine sacrifice with sound continuation
- **Detection Trigger**: destination_sacrifice(see=-220)
- **Manual Review Status**: `[ ] Unreviewed` (Human-confirmed: `Pending`)

---
### `heldout_055_172013457050` — Nc3+ (d5c3)
- **Game ID**: `172013457050` | **Date**: 2026.07.24 | **Players**: whysooraj vs KentLogan81
- **Move Number**: 31 (Black)
- **FEN**: `5k2/p5pp/3r4/2Nn2P1/1n6/P4PN1/1P5P/1K1R4 b - - 0 31`
- **Engine Eval**: Before: `226`, After: `210`, Opponent Best Reply: `226`
- **Classifier Notes**: Confirmed genuine sacrifice with sound continuation
- **Detection Trigger**: destination_sacrifice(see=-320)
- **Manual Review Status**: `[ ] Unreviewed` (Human-confirmed: `Pending`)

---
### `heldout_075_185201964284` — Qe8+ (e2e8)
- **Game ID**: `185201964284` | **Date**: 2026.10.12 | **Players**: missstrawhat vs whysooraj
- **Move Number**: 31 (White)
- **FEN**: `3r3k/1p4pp/8/pPbB1p2/q2p4/6P1/4QPKP/4R3 w - - 6 31`
- **Engine Eval**: Before: `9995`, After: `9996`, Opponent Best Reply: `9998`
- **Classifier Notes**: Confirmed genuine sacrifice with sound continuation
- **Detection Trigger**: destination_sacrifice(see=-400)
- **Manual Review Status**: `[ ] Unreviewed` (Human-confirmed: `Pending`)

---
### `heldout_100_167543451010` — Kg2 (g1g2)
- **Game ID**: `167543451010` | **Date**: 2026.04.19 | **Players**: whysooraj vs aytatila
- **Move Number**: 35 (White)
- **FEN**: `6nr/1P3k2/8/4R3/p1P3p1/8/P4P2/3R2Kr w - - 1 35`
- **Engine Eval**: Before: `0`, After: `0`, Opponent Best Reply: `751`
- **Classifier Notes**: Confirmed genuine sacrifice with sound continuation
- **Detection Trigger**: newly_left_en_prise(rook_at_d1,gain=500)
- **Manual Review Status**: `[ ] Unreviewed` (Human-confirmed: `Pending`)

---
## 3. Predicted Borderline Moves (3)

### `heldout_015_184798211244` — Qa8 (a7a8)
- **Game ID**: `184798211244` | **Date**: 2026.10.04 | **Players**: Selcukys vs whysooraj
- **Move Number**: 29 (White)
- **FEN**: `3r2k1/Q4ppp/4q3/4b3/3p4/3R1BP1/R3PP1P/6K1 w - - 2 29`
- **Engine Eval**: Before: `600`, After: `588`
- **Classifier Notes**: Position was already crushing before move (eval=600); Sacrifice played in already winning position
- **Manual Review Status**: `[ ] Unreviewed`

---
### `heldout_085_185245413798` — Bxa2+ (e6a2)
- **Game ID**: `185245413798` | **Date**: 2026.10.13 | **Players**: BillytheMarlin vs whysooraj
- **Move Number**: 18 (Black)
- **FEN**: `r2qr1k1/pp3ppp/2n1b3/8/3PQ3/2B3P1/PP5P/1K1R2NR b - - 4 18`
- **Engine Eval**: Before: `718`, After: `728`
- **Classifier Notes**: Position was already crushing before move (eval=718); Sacrifice played in already winning position
- **Manual Review Status**: `[ ] Unreviewed`

---
### `heldout_114_184799434640` — Bxg6 (d3g6)
- **Game ID**: `184799434640` | **Date**: 2026.10.04 | **Players**: ponomarevartem vs whysooraj
- **Move Number**: 20 (White)
- **FEN**: `4rk2/2R2p1Q/p3bqp1/1p2p3/8/1P1B4/P2P1PPP/5RK1 w - - 1 20`
- **Engine Eval**: Before: `568`, After: `546`
- **Classifier Notes**: Position was already crushing before move (eval=568); Sacrifice played in already winning position
- **Manual Review Status**: `[ ] Unreviewed`

---
## 4. Distinct Game List (50 Games Sampled)

| Index | Game ID | White | Black | Date |
|---|---|---|---|---|
| 1 | `169753430118` | whysooraj | 1Khan2 | 2026.06.05 |
| 2 | `184881650614` | ArsenicMuffin55 | whysooraj | 2026.10.06 |
| 3 | `170773662312` | whysooraj | Vejey87 | 2026.06.27 |
| 4 | `184798211244` | Selcukys | whysooraj | 2026.10.04 |
| 5 | `173464855328` | whysooraj | missstrawhat | 2026.08.24 |
| 6 | `173067152800` | whysooraj | parthi333-3 | 2026.08.16 |
| 7 | `184881614278` | whysooraj | Babayaghaa | 2026.10.06 |
| 8 | `174092182252` | AnimalPolitico | whysooraj | 2026.09.06 |
| 9 | `173841143988` | akashak2113 | whysooraj | 2026.09.01 |
| 10 | `184070568476` | jackperez001 | whysooraj | 2026.09.19 |
| 11 | `170103507286` | whysooraj | MGN-GMaster | 2026.06.12 |
| 12 | `168286393698` | Aabdalslam1 | whysooraj | 2026.05.05 |
| 13 | `172924552548` | whysooraj | LearnedWool | 2026.08.13 |
| 14 | `174446648754` | HieuduongQN | whysooraj | 2026.09.14 |
| 15 | `174168693444` | PokerNChess1 | whysooraj | 2026.09.08 |
| 16 | `172546135352` | whysooraj | Thebigfishhh | 2026.08.05 |
| 17 | `186782502254` | whysooraj | missstrawhat | 2026.11.08 |
| 18 | `184882208054` | lil_cappu_43 | whysooraj | 2026.10.06 |
| 19 | `167718451598` | Oldmonarque | whysooraj | 2026.04.23 |
| 20 | `170126869856` | Daaariiisss | whysooraj | 2026.06.13 |
| 21 | `171298394122` | Davidx009 | whysooraj | 2026.07.08 |
| 22 | `172013457050` | whysooraj | KentLogan81 | 2026.07.24 |
| 23 | `174303761104` | gojoiste3 | whysooraj | 2026.09.11 |
| 24 | `173688179582` | vish3207 | whysooraj | 2026.08.29 |
| 25 | `167858598048` | Totalpro25 | whysooraj | 2026.04.26 |
| 26 | `170410197592` | braggsche | whysooraj | 2026.06.19 |
| 27 | `166586437232` | whysooraj | x-2051894481 | 2026.03.29 |
| 28 | `185201964284` | missstrawhat | whysooraj | 2026.10.12 |
| 29 | `170936780704` | whysooraj | Asrorbek-1234 | 2026.06.30 |
| 30 | `170332856614` | whysooraj | DakotaMonk | 2026.06.17 |
| 31 | `170598985930` | whysooraj | JoaoBentes2 | 2026.06.23 |
| 32 | `172161971456` | whysooraj | peacefulyash | 2026.07.27 |
| 33 | `169929264326` | whysooraj | charabehera | 2026.06.09 |
| 34 | `171686565304` | whysooraj | TwinPeaksFireWalkWithMe | 2026.07.17 |
| 35 | `185245413798` | BillytheMarlin | whysooraj | 2026.10.13 |
| 36 | `165370628144` | whysooraj | radjaa_08 | 2026.03.01 |
| 37 | `171317525950` | Illbehere | whysooraj | 2026.07.09 |
| 38 | `173110013536` | whysooraj | yyyyyyyyyyyn | 2026.08.17 |
| 39 | `170496316800` | pejabatIND | whysooraj | 2026.06.21 |
| 40 | `172154484932` | RavenclawForLife7 | whysooraj | 2026.07.27 |
| 41 | `170563499990` | qqqq018 | whysooraj | 2026.06.22 |
| 42 | `171682553098` | subac_c | whysooraj | 2026.07.17 |
| 43 | `167543451010` | whysooraj | aytatila | 2026.04.19 |
| 44 | `170326757412` | whysooraj | Kayblizzy314 | 2026.06.17 |
| 45 | `167192732938` | TheAlmightySepoy | whysooraj | 2026.04.12 |
| 46 | `168978973478` | AQJ9 | whysooraj | 2026.05.20 |
| 47 | `167065885890` | whysooraj | Oli_one123 | 2026.04.09 |
| 48 | `184799434640` | ponomarevartem | whysooraj | 2026.10.04 |
| 49 | `174310811988` | whysooraj | foutueur | 2026.09.11 |
| 50 | `173202336456` | whysooraj | Pranav_Saketh | 2026.08.19 |
