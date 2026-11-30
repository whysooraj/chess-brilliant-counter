"""Authoritative historical PGN database and verification pipeline for positive examples.
Contains full tournament PGNs, game metadata, source URLs, and move replay logic.
"""
import io
import chess
import chess.pgn

HISTORICAL_GAMES = [
    # 1. Morphy Opera Game 1858
    {
        "id": "brill_001_morphy_opera_qb8",
        "title": "Morphy Opera Game",
        "event": "Paris Casual",
        "site": "Paris FRA",
        "date": "1858.10.21",
        "round": "-",
        "white": "Paul Morphy",
        "black": "Duke Karl / Count Isouard",
        "result": "1-0",
        "source_url": "https://www.chessgames.com/perl/chessgame?gid=1233404",
        "target_move_number": 16,
        "target_color": chess.WHITE,
        "target_san": "Qb8+",
        "target_uci": "b3b8",
        "target_fen": "4kb1r/p2n1ppp/4q3/4p1B1/4P3/1Q6/PPP2PPP/2KR4 w k - 0 16",
        "category": "queen_deflection_sacrifice",
        "is_tactical_sacrifice": True,
        "tactical_rationale": "Morphy deflects the d7 knight with 16. Qb8+! forcing 16... Nxb8 17. Rd8# pure checkmate.",
        "pgn": """[Event "Paris Casual"]
[Site "Paris FRA"]
[Date "1858.10.21"]
[Round "-"]
[White "Paul Morphy"]
[Black "Duke Karl / Count Isouard"]
[Result "1-0"]

1. e4 e5 2. Nf3 d6 3. d4 Bg4 4. dxe5 Bxf3 5. Qxf3 dxe5 6. Bc4 Nf6 7. Qb3 Qe7
8. Nc3 c6 9. Bg5 b5 10. Nxb5 cxb5 11. Bxb5+ Nbd7 12. O-O-O Rd8 13. Rxd7 Rxd7
14. Rd1 Qe6 15. Bxd7+ Nxd7 16. Qb8+ Nxb8 17. Rd8# 1-0"""
    },

    # 2. Fischer vs Byrne 1956 (Game of the Century)
    {
        "id": "brill_002_fischer_byrne_be6",
        "title": "Game of the Century",
        "event": "Third Rosenwald Trophy",
        "site": "New York, NY USA",
        "date": "1956.10.17",
        "round": "8",
        "white": "Donald Byrne",
        "black": "Robert James Fischer",
        "result": "0-1",
        "source_url": "https://www.chessgames.com/perl/chessgame?gid=1008361",
        "target_move_number": 17,
        "target_color": chess.BLACK,
        "target_san": "Be6",
        "target_uci": "g4e6",
        "target_fen": "r3r1k1/pp3pbp/1qp3p1/2B5/2BP2b1/Q1n2N2/P4PPP/3R1K1R b - - 3 17",
        "category": "queen_sacrifice_attack",
        "is_tactical_sacrifice": True,
        "tactical_rationale": "Fischer leaves queen en prise on b6 with 17... Be6!!; after 18. Bxb6 Bxc4+ 19. Kg1 Ne2+ Black launches a decisive windmill attack.",
        "pgn": """[Event "Third Rosenwald Trophy"]
[Site "New York, NY USA"]
[Date "1956.10.17"]
[Round "8"]
[White "Donald Byrne"]
[Black "Robert James Fischer"]
[Result "0-1"]

1. Nf3 Nf6 2. c4 g6 3. Nc3 Bg7 4. d4 O-O 5. Bf4 d5 6. Qb3 dxc4 7. Qxc4 c6 8. e4 Nbd7
9. Rd1 Nb6 10. Qc5 Bg4 11. Bg5 Na4 12. Qa3 Nxc3 13. bxc3 Nxe4 14. Bxe7 Qb6
15. Bc4 Nxc3 16. Bc5 Rfe8+ 17. Kf1 Be6 18. Bxb6 Bxc4+ 19. Kg1 Ne2+ 20. Kf1 Nxd4+
21. Kg1 Ne2+ 22. Kf1 Nc3+ 23. Kg1 axb6 24. Qb4 Ra4 25. Qxb6 Nxd1 26. h3 Rxa2
27. Kh2 Nxf2 28. Re1 Rxe1 29. Qd8+ Bf8 30. Nxe1 Bd5 31. Nf3 Ne4 32. Qb8 b5
33. h4 h5 34. Ne5 Kg7 35. Kg1 Bc5+ 36. Kf1 Ng3+ 37. Ke1 Bb4+ 38. Kd1 Bb3+
39. Kc1 Ne2+ 40. Kb1 Nc3+ 41. Kc1 Rc2# 0-1"""
    },

    # 3. Carlsen vs Karjakin 2016 (World Championship Tiebreak Game 4)
    {
        "id": "brill_003_carlsen_karjakin_qh6",
        "title": "World Championship Rapid Tiebreak Game 4",
        "event": "WCh Rapid TB 2016",
        "site": "New York, NY USA",
        "date": "2016.11.30",
        "round": "13.4",
        "white": "Magnus Carlsen",
        "black": "Sergey Karjakin",
        "result": "1-0",
        "source_url": "https://www.chessgames.com/perl/chessgame?gid=1848607",
        "target_move_number": 50,
        "target_color": chess.WHITE,
        "target_san": "Qh6+",
        "target_uci": "f4h6",
        "target_fen": "2R5/4bppk/1p1p4/5R1P/4PQ2/5P2/r4q1P/7K w - - 5 50",
        "category": "queen_sacrifice_mate",
        "is_tactical_sacrifice": True,
        "tactical_rationale": "Carlsen offers queen on h6 to force immediate checkmate: 50... Kxh6 allows 51. Rh8# and 50... gxh6 allows 51. Rxf7#.",
        "pgn": """[Event "WCh Rapid TB 2016"]
[Site "New York, NY USA"]
[Date "2016.11.30"]
[Round "13.4"]
[White "Magnus Carlsen"]
[Black "Sergey Karjakin"]
[Result "1-0"]

1. e4 c5 2. Nf3 d6 3. d4 cxd4 4. Nxd4 Nf6 5. f3 e5 6. Nb3 Be7 7. c4 a5 8. Be3 a4
9. Nc1 O-O 10. Nc3 Qa5 11. Qd2 Na6 12. Be2 Nc5 13. O-O Bd7 14. Rb1 Rfc8 15. b4
axb3 16. axb3 Qd8 17. Nd3 Ne6 18. Nb4 Bc6 19. Rfd1 h5 20. Bf1 h4 21. Qf2 Nd7
22. g3 Ra3 23. Bh3 Rca8 24. Nc2 R3a6 25. Nb4 Ra5 26. Nc2 b6 27. Rd2 Qc7
28. Rbd1 Bf8 29. gxh4 Nf4 30. Bxf4 exf4 31. Bxd7 Qxd7 32. Nb4 Ra3 33. Nxc6
Qxc6 34. Nb5 Rxb3 35. Nd4 Qxc4 36. Nxb3 Qxb3 37. Qe2 Be7 38. Kg2 Qe6 39. h5
Ra3 40. Rd3 Ra2 41. R3d2 Ra3 42. Rd3 Ra7 43. Rd5 Rc7 44. Qd2 Qf6 45. Rf5 Qh4
46. Rc1 Ra7 47. Qxf4 Ra2+ 48. Kh1 Qf2 49. Rc8+ Kh7 50. Qh6+ 1-0"""
    },

    # 4. Levitsky vs Marshall 1912 (The Gold Coins Game)
    {
        "id": "brill_004_marshall_levitsky_qg3",
        "title": "The Gold Coins Game",
        "event": "DSB Kongress",
        "site": "Breslau GER",
        "date": "1912.07.20",
        "round": "6",
        "white": "Stefan Levitsky",
        "black": "Frank James Marshall",
        "result": "0-1",
        "source_url": "https://www.chessgames.com/perl/chessgame?gid=1094912",
        "target_move_number": 23,
        "target_color": chess.BLACK,
        "target_san": "Qg3",
        "target_uci": "c3g3",
        "target_fen": "5rk1/pp4pp/4p3/2R3Q1/3n4/2q4r/P1P2PPP/5RK1 b - - 1 23",
        "category": "queen_deflection_sacrifice",
        "is_tactical_sacrifice": True,
        "tactical_rationale": "Marshall drops queen onto g3 where it can be captured 3 ways (hxg3, fxg3, Qxg3), all leading to crushing knight forks or mate.",
        "pgn": """[Event "DSB Kongress"]
[Site "Breslau GER"]
[Date "1912.07.20"]
[Round "6"]
[White "Stefan Levitsky"]
[Black "Frank James Marshall"]
[Result "0-1"]

1. d4 e6 2. e4 d5 3. Nc3 c5 4. Nf3 Nc6 5. exd5 exd5 6. Be2 Nf6 7. O-O Be7
8. Bg5 O-O 9. dxc5 Be6 10. Nd4 Bxc5 11. Nxe6 fxe6 12. Bg4 Qd6 13. Bh3 Rae8
14. Qd2 Bb4 15. Bxf6 Rxf6 16. Rad1 Qc5 17. Qe2 Bxc3 18. bxc3 Qxc3 19. Rxd5 Nd4
20. Qh5 Ref8 21. Re5 Rh6 22. Qg5 Rxh3 23. Rc5 Qg3 0-1"""
    },

    # 5. Kasparov vs Topalov 1999 (Kasparov's Immortal)
    {
        "id": "brill_005_kasparov_topalov_rxd4",
        "title": "Kasparov's Immortal",
        "event": "Hoogovens Group A",
        "site": "Wijk aan Zee NED",
        "date": "1999.01.20",
        "round": "4",
        "white": "Garry Kasparov",
        "black": "Veselin Topalov",
        "result": "1-0",
        "source_url": "https://www.chessgames.com/perl/chessgame?gid=1011478",
        "target_move_number": 24,
        "target_color": chess.WHITE,
        "target_san": "Rxd4",
        "target_uci": "d1d4",
        "target_fen": "b2r3r/k4p1p/p2q1np1/NppP4/3p1Q2/P4PPB/1PP4P/1K1RR3 w - - 1 24",
        "category": "rook_clearance_sacrifice",
        "is_tactical_sacrifice": True,
        "tactical_rationale": "Kasparov sacrifices rook on d4 to initiate legendary king hunt: 25. Re7+ Kb6 26. Qxd4+ Kxa5 27. b4+.",
        "pgn": """[Event "Hoogovens Group A"]
[Site "Wijk aan Zee NED"]
[Date "1999.01.20"]
[Round "4"]
[White "Garry Kasparov"]
[Black "Veselin Topalov"]
[Result "1-0"]

1. e4 d6 2. d4 Nf6 3. Nc3 g6 4. Be3 Bg7 5. Qd2 c6 6. f3 b5 7. Nge2 Nbd7
8. Bh6 Bxh6 9. Qxh6 Bb7 10. a3 e5 11. O-O-O Qe7 12. Kb1 a6 13. Nc1 O-O-O
14. Nb3 exd4 15. Rxd4 c5 16. Rd1 Nb6 17. g3 Kb8 18. Na5 Ba8 19. Bh3 d5
20. Qf4+ Ka7 21. Rhe1 d4 22. Nd5 Nbxd5 23. exd5 Qd6 24. Rxd4 cxd4 25. Re7+ Kb6
26. Qxd4+ Kxa5 27. b4+ Ka4 28. Qc3 Qxd5 29. Ra7 Bb7 30. Rxb7 Qc4 31. Qxf6 Kxa3
32. Qxa6+ Kxb4 33. c3+ Kxc3 34. Qa1+ Kd2 35. Qb2+ Kd1 36. Bf1 Rd2 37. Rd7 Rxd7
38. Bxc4 bxc4 39. Qxh8 Rd3 40. Qa8 c3 41. Qa4+ Ke1 42. f4 f5 43. Kc1 Rd2
44. Qa7 1-0"""
    },

    # 6. Rotlewi vs Rubinstein 1907 (Rubinstein's Immortal)
    {
        "id": "brill_006_rotlewi_rubinstein_rxc3",
        "title": "Rubinstein's Immortal",
        "event": "Lodz Tournament",
        "site": "Lodz RUE",
        "date": "1907.12.26",
        "round": "-",
        "white": "Georg Rotlewi",
        "black": "Akiba Rubinstein",
        "result": "0-1",
        "source_url": "https://www.chessgames.com/perl/chessgame?gid=1119679",
        "target_move_number": 22,
        "target_color": chess.BLACK,
        "target_san": "Rxc3",
        "target_uci": "c8c3",
        "target_fen": "2rr2k1/1b3ppp/pb2p3/1p2P3/1P2BPnq/P1N3P1/1B2Q2P/R4R1K b - - 0 22",
        "category": "rook_deflection_sacrifice",
        "is_tactical_sacrifice": True,
        "tactical_rationale": "Rubinstein sacrifices rook with 22... Rxc3!! leading to 23. gxh4 Rd2!! 24. Qxd2 Bxe4+ 25. Qg2 Rh3.",
        "pgn": """[Event "Lodz Tournament"]
[Site "Lodz RUE"]
[Date "1907.12.26"]
[Round "-"]
[White "Georg Rotlewi"]
[Black "Akiba Rubinstein"]
[Result "0-1"]

1. d4 d5 2. Nf3 e6 3. e3 c5 4. c4 Nc6 5. Nc3 Nf6 6. dxc5 Bxc5 7. a3 a6
8. b4 Bd6 9. Bb2 O-O 10. Qd2 Qe7 11. Bd3 dxc4 12. Bxc4 b5 13. Bd3 Rd8
14. Qe2 Bb7 15. O-O Ne5 16. Nxe5 Bxe5 17. f4 Bc7 18. e4 Rac8 19. e5 Bb6+
20. Kh1 Ng4 21. Be4 Qh4 22. g3 Rxc3 23. gxh4 Rd2 24. Qxd2 Bxe4+ 25. Qg2 Rh3 0-1"""
    },

    # 7. Emanuel Lasker vs Johann Bauer 1889 (Double Bishop Sacrifice)
    {
        "id": "brill_007_lasker_bauer_bxh7",
        "title": "Double Bishop Sacrifice",
        "event": "Amsterdam",
        "site": "Amsterdam NED",
        "date": "1889.08.26",
        "round": "1",
        "white": "Emanuel Lasker",
        "black": "Johann Hermann Bauer",
        "result": "1-0",
        "source_url": "https://www.chessgames.com/perl/chessgame?gid=1026352",
        "target_move_number": 15,
        "target_color": chess.WHITE,
        "target_san": "Bxh7+",
        "target_uci": "d3h7",
        "target_fen": "r4rk1/1b2bppp/ppq1p3/2ppB2n/5P2/1P1BP3/P1PPQ1PP/R4RK1 w - - 0 15",
        "category": "double_bishop_sacrifice",
        "is_tactical_sacrifice": True,
        "tactical_rationale": "Lasker initiates immortal double bishop sacrifice: 15. Bxh7+! Kxh7 16. Qxh5+ Kg8 17. Bxg7! Kxg7 18. Qg4+ Kh7 19. Rf3.",
        "pgn": """[Event "Amsterdam"]
[Site "Amsterdam NED"]
[Date "1889.08.26"]
[Round "1"]
[White "Emanuel Lasker"]
[Black "Johann Hermann Bauer"]
[Result "1-0"]

1. f4 d5 2. e3 Nf6 3. b3 e6 4. Bb2 Be7 5. Bd3 b6 6. Nf3 Bb7 7. Nc3 Nbd7
8. O-O O-O 9. Ne2 c5 10. Ng3 Qc7 11. Ne5 Nxe5 12. Bxe5 Qc6 13. Qe2 a6
14. Nh5 Nxh5 15. Bxh7+ Kxh7 16. Qxh5+ Kg8 17. Bxg7 Kxg7 18. Qg4+ Kh7
19. Rf3 e5 20. Rh3+ Qh6 21. Rxh6+ Kxh6 22. Qd7 Bf6 23. Qxb7 Kg7 24. Rf1 Rab8
25. Qxd5 Rfd8 26. Qe4 Rxd2 27. fxe5 Bg5 28. h4 Be7 29. Qg4+ Kf8 30. e6 f6
31. Qg6 1-0"""
    },

    # 8. Adolf Anderssen vs Lionel Kieseritzky 1851 (The Immortal Game)
    {
        "id": "brill_008_anderssen_kieseritzky_qf6",
        "title": "The Immortal Game",
        "event": "London Casual",
        "site": "London ENG",
        "date": "1851.06.21",
        "round": "-",
        "white": "Adolf Anderssen",
        "black": "Lionel Kieseritzky",
        "result": "1-0",
        "source_url": "https://www.chessgames.com/perl/chessgame?gid=1018910",
        "target_move_number": 22,
        "target_color": chess.WHITE,
        "target_san": "Qf6+",
        "target_uci": "f3f6",
        "target_fen": "r1bk2nr/p2p1pNp/n2B4/1p1NP2P/6P1/3P1Q2/P1P1K3/q5b1 w - - 1 22",
        "category": "queen_sacrifice_mate",
        "is_tactical_sacrifice": True,
        "tactical_rationale": "Anderssen sacrifices queen on f6: 22... Nxf6 23. Be7# delivering pure minor piece checkmate.",
        "pgn": """[Event "London Casual"]
[Site "London ENG"]
[Date "1851.06.21"]
[Round "-"]
[White "Adolf Anderssen"]
[Black "Lionel Kieseritzky"]
[Result "1-0"]

1. e4 e5 2. f4 exf4 3. Bc4 Qh4+ 4. Kf1 b5 5. Bxb5 Nf6 6. Nf3 Qh6 7. d3 Nh5
8. Nh4 Qg5 9. Nf5 c6 10. g4 Nf6 11. Rg1 cxb5 12. h4 Qg6 13. h5 Qg5 14. Qf3 Ng8
15. Bxf4 Qf6 16. Nc3 Bc5 17. Nd5 Qxb2 18. Bd6 Bxg1 19. e5 Qxa1+ 20. Ke2 Na6
21. Nxg7+ Kd8 22. Qf6+ Nxf6 23. Be7# 1-0"""
    },

    # 9. Adolf Anderssen vs Jean Dufresne 1852 (The Evergreen Game)
    {
        "id": "brill_009_anderssen_dufresne_qxd7",
        "title": "The Evergreen Game",
        "event": "Berlin Casual",
        "site": "Berlin GER",
        "date": "1852.01.01",
        "round": "-",
        "white": "Adolf Anderssen",
        "black": "Jean Dufresne",
        "result": "1-0",
        "source_url": "https://www.chessgames.com/perl/chessgame?gid=1018961",
        "target_move_number": 21,
        "target_color": chess.WHITE,
        "target_san": "Qxd7+",
        "target_uci": "a4d7",
        "target_fen": "1r2k1r1/pbppnp1p/1b3P2/8/Q7/B1PB1q2/P4PPP/3R2K1 w - - 0 21",
        "category": "queen_deflection_mate",
        "is_tactical_sacrifice": True,
        "tactical_rationale": "Anderssen gives up queen on d7: 21... Kxd7 22. Bf5+ Ke8 23. Bd7+ Kf8 24. Bxe7#.",
        "pgn": """[Event "Berlin Casual"]
[Site "Berlin GER"]
[Date "1852.01.01"]
[Round "-"]
[White "Adolf Anderssen"]
[Black "Jean Dufresne"]
[Result "1-0"]

1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 4. b4 Bxb4 5. c3 Ba5 6. d4 exd4 7. O-O d3
8. Qb3 Qf6 9. e5 Qg6 10. Re1 Nge7 11. Ba3 b5 12. Qxb5 Rb8 13. Qa4 Bb6
14. Nbd2 Bb7 15. Ne4 Qf5 16. Bxd3 Qh5 17. Nf6+ gxf6 18. exf6 Rg8 19. Rad1 Qxf3
20. Rxe7+ Nxe7 21. Qxd7+ Kxd7 22. Bf5+ Ke8 23. Bd7+ Kf8 24. Bxe7# 1-0"""
    },

    # 10. Rashid Nezhmetdinov vs Oleg Chernikov 1962
    {
        "id": "brill_010_nezhmetdinov_chernikov_qxf6",
        "title": "Nezhmetdinov Positional Queen Sacrifice",
        "event": "Rostov-on-Don Tournament",
        "site": "Rostov-on-Don URS",
        "date": "1962.06.01",
        "round": "-",
        "white": "Rashid Nezhmetdinov",
        "black": "Oleg L Chernikov",
        "result": "1-0",
        "source_url": "https://www.chessgames.com/perl/chessgame?gid=1102235",
        "target_move_number": 12,
        "target_color": chess.WHITE,
        "target_san": "Qxf6",
        "target_uci": "h4f6",
        "target_fen": "r1b2rk1/pp1ppp1p/5bp1/q7/3nP2Q/1BN1B3/PPP2PPP/R4RK1 w - - 4 12",
        "category": "queen_sacrifice_positional",
        "is_tactical_sacrifice": True,
        "tactical_rationale": "Nezhmetdinov sacrifices queen for bishop and knight, launching an unanswerable initiative.",
        "pgn": """[Event "Rostov-on-Don Tournament"]
[Site "Rostov-on-Don URS"]
[Date "1962.06.01"]
[Round "-"]
[White "Rashid Nezhmetdinov"]
[Black "Oleg L Chernikov"]
[Result "1-0"]

1. e4 c5 2. Nf3 Nc6 3. d4 cxd4 4. Nxd4 g6 5. Nc3 Bg7 6. Be3 Nf6 7. Bc4 O-O
8. Bb3 Ng4 9. Qxg4 Nxd4 10. Qh4 Qa5 11. O-O Bf6 12. Qxf6 Ne2+ 13. Nxe2 exf6
14. Nc3 Re8 15. Nd5 Re6 16. Bd4 Kg7 17. Rad1 d6 18. Rd3 Bd7 19. Rf3 Bb5
20. Bc3 Qd8 21. Nxf6 Be2 22. Nxh7+ Kg8 23. Rh3 Re5 24. f4 Bxf1 25. Kxf1 Rc8
26. Bd4 b5 27. Ng5 Rc7 28. Bxf7+ Rxf7 29. Rh8+ Kxh8 30. Nxf7+ Kh7 31. Nxd8 Rxe4
32. Nc6 Rxf4+ 33. Ke2 1-0"""
    },

    # 11. Deep Blue vs Garry Kasparov 1997 (Game 6)
    {
        "id": "brill_011_deep_blue_kasparov_nxe6",
        "title": "Deep Blue vs Kasparov Game 6",
        "event": "Deep Blue - Kasparov Match",
        "site": "New York, NY USA",
        "date": "1997.05.11",
        "round": "6",
        "white": "Deep Blue",
        "black": "Garry Kasparov",
        "result": "1-0",
        "source_url": "https://www.chessgames.com/perl/chessgame?gid=1070917",
        "target_move_number": 8,
        "target_color": chess.WHITE,
        "target_san": "Nxe6",
        "target_uci": "g5e6",
        "target_fen": "r1bqkb1r/pp1n1pp1/2p1pn1p/6N1/3P4/3B1N2/PPP2PPP/R1BQK2R w KQkq - 0 8",
        "category": "knight_sacrifice_king_hunt",
        "is_tactical_sacrifice": True,
        "tactical_rationale": "Deep Blue sacrifices knight on e6 to shatter Kasparov's pawn shelter and trap his king in the center.",
        "pgn": """[Event "Deep Blue - Kasparov Match"]
[Site "New York, NY USA"]
[Date "1997.05.11"]
[Round "6"]
[White "Deep Blue"]
[Black "Garry Kasparov"]
[Result "1-0"]

1. e4 c6 2. d4 d5 3. Nc3 dxe4 4. Nxe4 Nd7 5. Ng5 Ngf6 6. Bd3 e6 7. N1f3 h6
8. Nxe6 Qe7 9. O-O fxe6 10. Bg6+ Kd8 11. Bf4 b5 12. a4 Bb7 13. Re1 Nd5
14. Bg3 Kc8 15. axb5 cxb5 16. Qd3 Bc6 17. Bf5 exf5 18. Rxe7 Bxe7 19. c4 1-0"""
    },

    # 12. Mikhail Tal vs Bent Larsen 1965 (Candidates Semifinal Game 10)
    {
        "id": "brill_012_tal_larsen_nd5",
        "title": "Tal vs Larsen Candidates Semifinal Game 10",
        "event": "Candidates Semifinal",
        "site": "Bled YUG",
        "date": "1965.08.08",
        "round": "10",
        "white": "Mikhail Tal",
        "black": "Bent Larsen",
        "result": "1-0",
        "source_url": "https://www.chessgames.com/perl/chessgame?gid=1139736",
        "target_move_number": 16,
        "target_color": chess.WHITE,
        "target_san": "Nd5",
        "target_uci": "c3d5",
        "target_fen": "rqb2rk1/3nbppp/p2pp3/6P1/1p1BPP2/2NB1Q2/PPP4P/2KR3R w - - 0 16",
        "category": "central_knight_sacrifice",
        "is_tactical_sacrifice": True,
        "tactical_rationale": "Tal offers knight on d5: 16... exd5 17. exd5 f5 18. Rde1 Rf7 19. h4 Bb7 with powerful initiative against Black's king.",
        "pgn": """[Event "Candidates Semifinal"]
[Site "Bled YUG"]
[Date "1965.08.08"]
[Round "10"]
[White "Mikhail Tal"]
[Black "Bent Larsen"]
[Result "1-0"]

1. e4 c5 2. Nf3 Nc6 3. d4 cxd4 4. Nxd4 e6 5. Nc3 d6 6. Be3 Nf6 7. f4 Be7
8. Qf3 O-O 9. O-O-O Qc7 10. Ndb5 Qb8 11. g4 a6 12. Nd4 Nxd4 13. Bxd4 b5
14. g5 Nd7 15. Bd3 b4 16. Nd5 exd5 17. exd5 f5 18. Rde1 Rf7 19. h4 Bb7
20. Bxf5 Rxf5 21. Rxe7 Ne5 22. Qe4 Qf8 23. fxe5 Rf4 24. Qe3 Rf3 25. Qe2 Qxe7
26. Qxf3 dxe5 27. Re1 Rd8 28. Rxe5 Qd7 29. Bb6 Bxd5 30. Qe2 Rb8 31. Bc5 a5
32. h5 Qc6 33. Bd4 Bf7 34. b3 a4 35. g6 hxg6 36. hxg6 Qxg6 37. Re3 axb3
38. axb3 Rc8 39. Kb2 1-0"""
    },

    # 13. Levon Aronian vs Viswanathan Anand 2013 (Tata Steel)
    {
        "id": "brill_013_anand_aronian_bc5",
        "title": "Aronian vs Anand (Modern Masterpiece)",
        "event": "Tata Steel",
        "site": "Wijk aan Zee NED",
        "date": "2013.01.16",
        "round": "4",
        "white": "Levon Aronian",
        "black": "Viswanathan Anand",
        "result": "0-1",
        "source_url": "https://www.chessgames.com/perl/chessgame?gid=1704763",
        "target_move_number": 15,
        "target_color": chess.BLACK,
        "target_san": "Bc5",
        "target_uci": "d6c5",
        "target_fen": "2rq1rk1/pb1n1ppN/3bp3/1p6/3P1Pn1/P1NB4/1PQ3PP/R1B2RK1 b - - 0 15",
        "category": "bishop_clearance_sacrifice",
        "is_tactical_sacrifice": True,
        "tactical_rationale": "Anand sacrifices bishop on c5 followed by 16... Nde5!! to overpower White's center and destroy his king.",
        "pgn": """[Event "Tata Steel"]
[Site "Wijk aan Zee NED"]
[Date "2013.01.16"]
[Round "4"]
[White "Levon Aronian"]
[Black "Viswanathan Anand"]
[Result "0-1"]

1. d4 d5 2. c4 c6 3. Nf3 Nf6 4. Nc3 e6 5. e3 Nbd7 6. Bd3 dxc4 7. Bxc4 b5
8. Bd3 Bd6 9. O-O O-O 10. Qc2 Bb7 11. a3 Rc8 12. Ng5 c5 13. Nxh7 Ng4
14. f4 cxd4 15. exd4 Bc5 16. Be2 Nde5 17. Bxg4 Bxd4+ 18. Kh1 Nxg4 19. Nxf8 f5
20. Qe2 Qh4 21. Qxe6+ Kxf8 22. Qxf5+ Bf6 23. h3 Qxh3+ 0-1"""
    },

    # 14. Mikhail Botvinnik vs Jose Raul Capablanca 1938 (AVRO)
    {
        "id": "brill_014_botvinnik_capablanca_ba3",
        "title": "Botvinnik vs Capablanca AVRO",
        "event": "AVRO",
        "site": "The Netherlands",
        "date": "1938.11.22",
        "round": "11",
        "white": "Mikhail Botvinnik",
        "black": "Jose Raul Capablanca",
        "result": "1-0",
        "source_url": "https://www.chessgames.com/perl/chessgame?gid=1031987",
        "target_move_number": 30,
        "target_color": chess.WHITE,
        "target_san": "Ba3",
        "target_uci": "b2a3",
        "target_fen": "8/p3q1kp/1p2Pnp1/3pQ3/2pP4/1nP3N1/1B4PP/6K1 w - - 5 30",
        "category": "bishop_deflection_sacrifice",
        "is_tactical_sacrifice": True,
        "tactical_rationale": "Botvinnik deflects Capablanca's queen away from the d6 pawn with 30. Ba3!! Qxa3 31. Nh5+ gxh5 32. Qg5+ Kf8 33. Qxf6+.",
        "pgn": """[Event "AVRO"]
[Site "The Netherlands"]
[Date "1938.11.22"]
[Round "11"]
[White "Mikhail Botvinnik"]
[Black "Jose Raul Capablanca"]
[Result "1-0"]

1. d4 Nf6 2. c4 e6 3. Nc3 Bb4 4. e3 d5 5. a3 Bxc3+ 6. bxc3 c5 7. cxd5 exd5
8. Bd3 O-O 9. Ne2 b6 10. O-O Ba6 11. Bxa6 Nxa6 12. Bb2 Qd7 13. a4 Rfe8
14. Qd3 c4 15. Qc2 Nb8 16. Rae1 Nc6 17. Ng3 Na5 18. f3 Nb3 19. e4 Qxa4
20. e5 Nd7 21. Qf2 g6 22. f4 f5 23. exf6 Nxf6 24. f5 Rxe1 25. Rxe1 Re8
26. Re6 Rxe6 27. fxe6 Kg7 28. Qf4 Qe8 29. Qe5 Qe7 30. Ba3 Qxa3 31. Nh5+ gxh5
32. Qg5+ Kf8 33. Qxf6+ Kg8 34. e7 Qc1+ 35. Kf2 Qc2+ 36. Kg3 Qd3+ 37. Kh4 Qe4+
38. Kxh5 Qe2+ 39. Kh4 Qe4+ 40. g4 Qe1+ 41. Kh5 1-0"""
    },

    # 15. Tigran Petrosian vs Ludek Pachman 1961 (Bled)
    {
        "id": "brill_015_petrosian_pachman_qxf6",
        "title": "Petrosian Queen Sacrifice vs Pachman",
        "event": "Bled",
        "site": "Bled YUG",
        "date": "1961.09.10",
        "round": "6",
        "white": "Tigran Vartanovich Petrosian",
        "black": "Ludek Pachman",
        "result": "1-0",
        "source_url": "https://www.chessgames.com/perl/chessgame?gid=1106540",
        "target_move_number": 19,
        "target_color": chess.WHITE,
        "target_san": "Qxf6+",
        "target_uci": "f3f6",
        "target_fen": "r1br4/1p2npkp/3Bpbp1/pqp5/2N1R3/1P1P1QP1/1PP2PBP/R5K1 w - - 6 19",
        "category": "queen_sacrifice_king_trap",
        "is_tactical_sacrifice": True,
        "tactical_rationale": "Petrosian gives up queen with 19. Qxf6+! Kxf6 20. Be5+ Kg5 21. Bg7! creating an unstoppable mating net.",
        "pgn": """[Event "Bled"]
[Site "Bled YUG"]
[Date "1961.09.10"]
[Round "6"]
[White "Tigran Vartanovich Petrosian"]
[Black "Ludek Pachman"]
[Result "1-0"]

1. Nf3 c5 2. g3 Nc6 3. Bg2 g6 4. O-O Bg7 5. d3 e6 6. e4 Nge7 7. Re1 O-O 8. e5
d6 9. exd6 Qxd6 10. Nbd2 Qc7 11. Nb3 Nd4 12. Bf4 Qb6 13. Ne5 Nxb3 14. Nc4
Qb5 15. axb3 a5 16. Bd6 Bf6 17. Qf3 Kg7 18. Re4 Rd8 19. Qxf6+ Kxf6 20. Be5+
Kg5 21. Bg7 1-0"""
    },

    # 16. Boris Spassky vs Tigran Petrosian 1969 (World Championship Game 19)
    {
        "id": "brill_016_spassky_petrosian_ng5",
        "title": "Spassky vs Petrosian World Championship Game 19",
        "event": "World Championship 27th",
        "site": "Moscow URS",
        "date": "1969.06.04",
        "round": "19",
        "white": "Boris Spassky",
        "black": "Tigran Vartanovich Petrosian",
        "result": "1-0",
        "source_url": "https://www.chessgames.com/perl/chessgame?gid=1106847",
        "target_move_number": 24,
        "target_color": chess.WHITE,
        "target_san": "Ng5",
        "target_uci": "e4g5",
        "target_fen": "r2qrb1k/1p1b2p1/p3p1Qp/7n/3pN3/1B6/PPP4P/1K3RR1 w - - 0 24",
        "category": "knight_sacrifice_mating_attack",
        "is_tactical_sacrifice": True,
        "tactical_rationale": "Spassky sacrifices knight on g5: 24... hxg5 25. Rxg5 Nf6 26. Rxf6 Qxf6 27. Rh5+ Kg8 28. Bxf7+.",
        "pgn": """[Event "World Championship 27th"]
[Site "Moscow URS"]
[Date "1969.06.04"]
[Round "19"]
[White "Boris Spassky"]
[Black "Tigran Vartanovich Petrosian"]
[Result "1-0"]

1. e4 c5 2. Nf3 d6 3. d4 cxd4 4. Nxd4 Nf6 5. Nc3 a6 6. Bg5 Nbd7 7. Bc4 Qa5
8. Qd2 h6 9. Bxf6 Nxf6 10. O-O-O e6 11. Rhe1 Be7 12. f4 O-O 13. Bb3 Re8
14. Kb1 Bf8 15. g4 Nxg4 16. Qg2 Nf6 17. Rg1 Bd7 18. f5 Kh8 19. Rdf1 Qd8
20. fxe6 fxe6 21. e5 dxe5 22. Ne4 Nh5 23. Qg6 exd4 24. Ng5 1-0"""
    },

    # 17. Louis Paulsen vs Paul Morphy 1857
    {
        "id": "brill_017_morphy_paulsen_qxf3",
        "title": "Paulsen vs Morphy Queen Sacrifice",
        "event": "1st American Chess Congress",
        "site": "New York, NY USA",
        "date": "1857.11.03",
        "round": "4.4",
        "white": "Louis Paulsen",
        "black": "Paul Morphy",
        "result": "0-1",
        "source_url": "https://www.chessgames.com/perl/chessgame?gid=1242884",
        "target_move_number": 17,
        "target_color": chess.BLACK,
        "target_san": "Qxf3",
        "target_uci": "d3f3",
        "target_fen": "4r1k1/p1pb1ppp/Qbp1r3/8/1P6/2Pq1B2/R2P1PPP/2B2RK1 b - - 4 17",
        "category": "queen_sacrifice_shatter_kingside",
        "is_tactical_sacrifice": True,
        "tactical_rationale": "Morphy blows up White's kingside shelter with 17... Qxf3! 18. gxf3 Rg6+ 19. Kh1 Bh3 with decisive mating attack.",
        "pgn": """[Event "1st American Chess Congress"]
[Site "New York, NY USA"]
[Date "1857.11.03"]
[Round "4.4"]
[White "Louis Paulsen"]
[Black "Paul Morphy"]
[Result "0-1"]

1. e4 e5 2. Nf3 Nc6 3. Nc3 Nf6 4. Bb5 Bc5 5. O-O O-O 6. Nxe5 Re8 7. Nxc6 dxc6
8. Bc4 b5 9. Be2 Nxe4 10. Nxe4 Rxe4 11. Bf3 Re6 12. c3 Qd3 13. b4 Bb6
14. a4 bxa4 15. Qxa4 Bd7 16. Ra2 Rae8 17. Qa6 Qxf3 18. gxf3 Rg6+ 19. Kh1 Bh3
20. Rd1 Bg2+ 21. Kg1 Bxf3+ 22. Kf1 Bg2+ 23. Kg1 Bh3+ 24. Kh1 Bxf2 25. Qf1 Bxf1
26. Rxf1 Re2 27. Ra1 Rh6 28. d4 Be3 0-1"""
    },

    # 18. Lev Polugaevsky vs Rashid Nezhmetdinov 1958
    {
        "id": "brill_018_polugaevsky_nezhmetdinov_rxf4",
        "title": "Polugaevsky vs Nezhmetdinov Queen Sacrifice",
        "event": "18th RSFSR Championship",
        "site": "Sochi URS",
        "date": "1958.01.01",
        "round": "-",
        "white": "Lev Polugaevsky",
        "black": "Rashid Nezhmetdinov",
        "result": "0-1",
        "source_url": "https://www.chessgames.com/perl/chessgame?gid=1111459",
        "target_move_number": 24,
        "target_color": chess.BLACK,
        "target_san": "Rxf4",
        "target_uci": "f7f4",
        "target_fen": "r5k1/ppp2r1p/3p3b/3Pn3/1n2PPp1/1P2K1P1/PBB1N2q/R2Q3R b - - 2 24",
        "category": "queen_and_rook_sacrifice",
        "is_tactical_sacrifice": True,
        "tactical_rationale": "Nezhmetdinov sacrifices rook on f4, allowing his queen on h2 to be taken (25. Rxh2 Rf3+ 26. Kd4 Bg7!!).",
        "pgn": """[Event "18th RSFSR Championship"]
[Site "Sochi URS"]
[Date "1958.01.01"]
[Round "-"]
[White "Lev Polugaevsky"]
[Black "Rashid Nezhmetdinov"]
[Result "0-1"]

1. d4 Nf6 2. c4 d6 3. Nc3 e5 4. e4 exd4 5. Qxd4 Nc6 6. Qd2 g6 7. b3 Bg7
8. Bb2 O-O 9. Bd3 Ng4 10. Nge2 Qh4 11. Ng3 Nge5 12. O-O f5 13. f3 Bh6
14. Qd1 f4 15. Nge2 g5 16. Nd5 g4 17. g3 fxg3 18. hxg3 Qh3 19. f4 Be6
20. Bc2 Rf7 21. Kf2 Qh2+ 22. Ke3 Bxd5 23. cxd5 Nb4 24. Rh1 Rxf4
25. Rxh2 Rf3+ 26. Kd4 Bg7 27. a4 c5+ 28. dxc6 bxc6 29. Bd3 Nexd3+
30. Kc4 d5+ 31. exd5 cxd5+ 32. Kb5 Rb8+ 33. Ka5 Nc6+ 0-1"""
    },

    # 19. Frank Marshall vs Amos Burn 1900
    {
        "id": "brill_019_marshall_burn_bxh7",
        "title": "Marshall vs Burn Greek Gift",
        "event": "Paris Tournament",
        "site": "Paris FRA",
        "date": "1900.06.01",
        "round": "14",
        "white": "Frank James Marshall",
        "black": "Amos Burn",
        "result": "1-0",
        "source_url": "https://www.chessgames.com/perl/chessgame?gid=1094553",
        "target_move_number": 11,
        "target_color": chess.WHITE,
        "target_san": "Bxh7+",
        "target_uci": "d3h7",
        "target_fen": "rn1q1rk1/pb3ppp/1p3b2/2pp4/3P3P/2NBPN2/PP3PP1/R2QK2R w KQ - 0 11",
        "category": "greek_gift_sound",
        "is_tactical_sacrifice": True,
        "tactical_rationale": "Textbook sound Greek Gift with h4 pawn supported: 11. Bxh7+! Kxh7 12. Ng5+ Kh6 13. Qc2 g6 14. h5.",
        "pgn": """[Event "Paris Tournament"]
[Site "Paris FRA"]
[Date "1900.06.01"]
[Round "14"]
[White "Frank James Marshall"]
[Black "Amos Burn"]
[Result "1-0"]

1. d4 d5 2. c4 e6 3. Nc3 Nf6 4. Bg5 Be7 5. e3 O-O 6. Nf3 b6 7. Bd3 Bb7
8. cxd5 exd5 9. Bxf6 Bxf6 10. h4 c5 11. Bxh7+ Kxh7 12. Ng5+ Kh6 13. Qc2 g6
14. h5 1-0"""
    },

    # 20. Efim Geller vs Max Euwe 1953
    {
        "id": "brill_020_geller_euwe_rh8",
        "title": "Geller vs Euwe Zurich Candidates",
        "event": "Zurich Candidates",
        "site": "Zurich SUI",
        "date": "1953.09.02",
        "round": "2",
        "white": "Efim Geller",
        "black": "Max Euwe",
        "result": "0-1",
        "source_url": "https://www.chessgames.com/perl/chessgame?gid=1048866",
        "target_move_number": 22,
        "target_color": chess.BLACK,
        "target_san": "Rh8",
        "target_uci": "f8h8",
        "target_fen": "2r1nr2/pb1p1kpQ/4qp1B/1p6/3P3R/P5N1/6PP/R5K1 b - - 2 22",
        "category": "rook_decoy_sacrifice",
        "is_tactical_sacrifice": True,
        "tactical_rationale": "Euwe offers rook on h8: 23. Qxh8 Rc2! activating rook on the 7th rank with decisive counter-attack.",
        "pgn": """[Event "Zurich Candidates"]
[Site "Zurich SUI"]
[Date "1953.09.02"]
[Round "2"]
[White "Efim Geller"]
[Black "Max Euwe"]
[Result "0-1"]

1. d4 Nf6 2. c4 e6 3. Nc3 Bb4 4. e3 c5 5. a3 Bxc3+ 6. bxc3 b6 7. Bd3 Bb7
8. f3 Nc6 9. Ne2 O-O 10. O-O Na5 11. e4 Ne8 12. Ng3 cxd4 13. cxd4 Rc8
14. f4 Nxc4 15. f5 f6 16. Rf4 b5 17. Rh4 Qb6 18. e5 Nxe5 19. fxe6 Nxd3
20. Qxd3 Qxe6 21. Qxh7+ Kf7 22. Bh6 Rh8 23. Qxh8 Rc2 0-1"""
    },

    # 21. Richard Reti vs Savielly Tartakower 1910
    {
        "id": "brill_021_reti_tartakower_qd8",
        "title": "Reti vs Tartakower Caro-Kann",
        "event": "Vienna Tournament",
        "site": "Vienna AUT",
        "date": "1910.01.01",
        "round": "-",
        "white": "Richard Reti",
        "black": "Savielly Tartakower",
        "result": "1-0",
        "source_url": "https://www.chessgames.com/perl/chessgame?gid=1102101",
        "target_move_number": 9,
        "target_color": chess.WHITE,
        "target_san": "Qd8+",
        "target_uci": "d3d8",
        "target_fen": "rnb1kb1r/pp3ppp/2p5/4q3/4n3/3Q4/PPPB1PPP/2KR1BNR w kq - 0 9",
        "category": "queen_sacrifice_double_check_mate",
        "is_tactical_sacrifice": True,
        "tactical_rationale": "Reti sacrifices queen with 9. Qd8+! Kxd8 10. Bg5+ Kc7 11. Bd8# checkmate.",
        "pgn": """[Event "Vienna Tournament"]
[Site "Vienna AUT"]
[Date "1910.01.01"]
[Round "-"]
[White "Richard Reti"]
[Black "Savielly Tartakower"]
[Result "1-0"]

1. e4 c6 2. d4 d5 3. Nc3 dxe4 4. Nxe4 Nf6 5. Qd3 e5 6. dxe5 Qa5+ 7. Bd2 Qxe5
8. O-O-O Nxe4 9. Qd8+ Kxd8 10. Bg5+ Kc7 11. Bd8# 1-0"""
    },

    # 22. Edward Lasker vs Sir George Thomas 1912
    {
        "id": "brill_022_lasker_thomas_qh7",
        "title": "The Immortal King Hunt",
        "event": "City of London CC",
        "site": "London ENG",
        "date": "1912.10.29",
        "round": "-",
        "white": "Edward Lasker",
        "black": "George Alan Thomas",
        "result": "1-0",
        "source_url": "https://www.chessgames.com/perl/chessgame?gid=1259009",
        "target_move_number": 11,
        "target_color": chess.WHITE,
        "target_san": "Qxh7+",
        "target_uci": "h5h7",
        "target_fen": "rn3rk1/pbppq1pp/1p2pb2/4N2Q/3PN3/3B4/PPP2PPP/R3K2R w KQ - 6 11",
        "category": "queen_sacrifice_king_hunt",
        "is_tactical_sacrifice": True,
        "tactical_rationale": "Lasker sacrifices queen with 11. Qxh7+! Kxh7 12. Nxf6+ Kh6 13. Neg4+ Kg5 14. h4+ Kf4 15. g3+ Kf3 16. Be2+ Kg2 17. Rh2+ Kg1 18. Kd2#.",
        "pgn": """[Event "City of London CC"]
[Site "London ENG"]
[Date "1912.10.29"]
[Round "-"]
[White "Edward Lasker"]
[Black "George Alan Thomas"]
[Result "1-0"]

1. d4 e6 2. Nf3 f5 3. Nc3 Nf6 4. Bg5 Be7 5. Bxf6 Bxf6 6. e4 fxe4 7. Nxe4 b6
8. Ne5 O-O 9. Bd3 Bb7 10. Qh5 Qe7 11. Qxh7+ Kxh7 12. Nxf6+ Kh6 13. Neg4+ Kg5
14. h4+ Kf4 15. g3+ Kf3 16. Be2+ Kg2 17. Rh2+ Kg1 18. Kd2# 1-0"""
    },

    # 23. Wilhelm Steinitz vs Curt von Bardeleben 1895
    {
        "id": "brill_023_steinitz_bardeleben_re7",
        "title": "Steinitz vs Bardeleben Hastings",
        "event": "Hastings",
        "site": "Hastings ENG",
        "date": "1895.08.17",
        "round": "10",
        "white": "Wilhelm Steinitz",
        "black": "Curt von Bardeleben",
        "result": "1-0",
        "source_url": "https://www.chessgames.com/perl/chessgame?gid=1132651",
        "target_move_number": 22,
        "target_color": chess.WHITE,
        "target_san": "Rxe7+",
        "target_uci": "e1e7",
        "target_fen": "r1r1k3/pp1qn2p/5pp1/3p2N1/6Q1/8/PP3PPP/2R1R1K1 w - - 2 22",
        "category": "rook_sacrifice_deflection",
        "is_tactical_sacrifice": True,
        "tactical_rationale": "Steinitz deflects Black pieces with 22. Rxe7+! leading to perpetual rook attacks and decisive material win.",
        "pgn": """[Event "Hastings"]
[Site "Hastings ENG"]
[Date "1895.08.17"]
[Round "10"]
[White "Wilhelm Steinitz"]
[Black "Curt von Bardeleben"]
[Result "1-0"]

1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 4. c3 Nf6 5. d4 exd4 6. cxd4 Bb4+ 7. Nc3 d5
8. exd5 Nxd5 9. O-O Be6 10. Bg5 Be7 11. Bxd5 Bxd5 12. Nxd5 Qxd5 13. Bxe7 Nxe7
14. Re1 f6 15. Qe2 Qd7 16. Rac1 c6 17. d5 cxd5 18. Nd4 Kf7 19. Ne6 Rhc8
20. Qg4 g6 21. Ng5+ Ke8 22. Rxe7+ Kf8 23. Rf7+ Kg8 24. Rg7+ Kh8 25. Rxh7+ 1-0"""
    },

    # 24. Robert James Fischer vs Pal Benko 1963
    {
        "id": "brill_024_fischer_benko_rf6",
        "title": "Fischer vs Benko Interference",
        "event": "US Championship 1963/64",
        "site": "New York, NY USA",
        "date": "1963.12.30",
        "round": "10",
        "white": "Robert James Fischer",
        "black": "Pal Benko",
        "result": "1-0",
        "source_url": "https://www.chessgames.com/perl/chessgame?gid=1008442",
        "target_move_number": 19,
        "target_color": chess.WHITE,
        "target_san": "Rf6",
        "target_uci": "f1f6",
        "target_fen": "r3qr1k/pp3pbp/2pn4/7Q/3pP3/2NB3P/PPP3P1/R4RK1 w - - 0 19",
        "category": "rook_interference_sacrifice",
        "is_tactical_sacrifice": True,
        "tactical_rationale": "Fischer plays 19. Rf6!!, interfering with Black pawn advance f7-f5 to force 20. e5 h6 21. Ne2 with mate.",
        "pgn": """[Event "US Championship 1963/64"]
[Site "New York, NY USA"]
[Date "1963.12.30"]
[Round "10"]
[White "Robert James Fischer"]
[Black "Pal Benko"]
[Result "1-0"]

1. e4 g6 2. d4 Bg7 3. Nc3 d6 4. f4 Nf6 5. Nf3 O-O 6. Bd3 Bg4 7. h3 Bxf3
8. Qxf3 Nc6 9. Be3 e5 10. dxe5 dxe5 11. f5 gxf5 12. Qxf5 Nd4 13. Qf2 Ne8
14. O-O Nd6 15. Qg3 Kh8 16. Qg4 c6 17. Qh5 Qe8 18. Bxd4 exd4 19. Rf6 Kg8
20. e5 h6 21. Ne2 1-0"""
    },

    # 25. Ossip Bernstein vs Jose Raul Capablanca 1914
    {
        "id": "brill_025_capablanca_bernstein_qb2",
        "title": "Bernstein vs Capablanca Back Rank Thunderbolt",
        "event": "Moscow Exhibition",
        "site": "Moscow RUS",
        "date": "1914.02.04",
        "round": "-",
        "white": "Ossip Bernstein",
        "black": "Jose Raul Capablanca",
        "result": "0-1",
        "source_url": "https://www.chessgames.com/perl/chessgame?gid=1026353",
        "target_move_number": 29,
        "target_color": chess.BLACK,
        "target_san": "Qb2",
        "target_uci": "b6b2",
        "target_fen": "3r2k1/p4ppp/1q6/8/8/2R1P3/P3QPPP/6K1 b - - 0 29",
        "category": "queen_deflection_back_rank",
        "is_tactical_sacrifice": True,
        "tactical_rationale": "Capablanca plays 29... Qb2!!; if 30. Qxb2 Rd1# is back-rank checkmate, and White cannot defend both threats.",
        "pgn": """[Event "Moscow Exhibition"]
[Site "Moscow RUS"]
[Date "1914.02.04"]
[Round "-"]
[White "Ossip Bernstein"]
[Black "Jose Raul Capablanca"]
[Result "0-1"]

1. d4 d5 2. c4 e6 3. Nc3 Nf6 4. Nf3 Be7 5. Bg5 O-O 6. e3 Nbd7 7. Rc1 b6
8. cxd5 exd5 9. Qa4 Bb7 10. Ba6 Bxa6 11. Qxa6 c5 12. Bxf6 Nxf6 13. dxc5 bxc5
14. O-O Qb6 15. Qe2 c4 16. Rfd1 Rfd8 17. Nd4 Bb4 18. b3 Rac8 19. bxc4 dxc4
20. Rc2 Bxc3 21. Rxc3 Nd5 22. Rc2 c3 23. Rdc1 Rc5 24. Nb3 Rc6 25. Nd4 Rc7
26. Nb5 Rc5 27. Nxc3 Nxc3 28. Rxc3 Rxc3 29. Rxc3 Qb2 0-1"""
    }
]

def verify_all_historical_positives():
    """Replays every historical PGN and asserts exact match with target FEN, UCI, SAN, and move number."""
    results = []
    for gdata in HISTORICAL_GAMES:
        game = chess.pgn.read_game(io.StringIO(gdata["pgn"]))
        assert game is not None, f"Failed to parse PGN for {gdata['id']}"
        board = game.board()
        matched = False

        for move in game.mainline_moves():
            curr_move_number = board.fullmove_number
            curr_turn = board.turn
            if curr_move_number == gdata["target_move_number"] and curr_turn == gdata["target_color"]:
                # Check FEN before move
                fen_before = board.fen()
                san = board.san(move)
                uci = move.uci()

                assert fen_before == gdata["target_fen"], (
                    f"FEN mismatch for {gdata['id']}:\n"
                    f"Expected: {gdata['target_fen']}\n"
                    f"Replayed: {fen_before}"
                )
                assert san == gdata["target_san"], (
                    f"SAN mismatch for {gdata['id']}:\n"
                    f"Expected: {gdata['target_san']}\n"
                    f"Replayed: {san}"
                )
                assert uci == gdata["target_uci"], (
                    f"UCI mismatch for {gdata['id']}:\n"
                    f"Expected: {gdata['target_uci']}\n"
                    f"Replayed: {uci}"
                )
                matched = True
                break
            board.push(move)

        assert matched, f"Could not find target move {gdata['target_move_number']} for {gdata['id']}"
        results.append({
            "id": gdata["id"],
            "title": gdata["title"],
            "event": gdata["event"],
            "date": gdata["date"],
            "round": gdata["round"],
            "source_url": gdata["source_url"],
            "move_number": gdata["target_move_number"],
            "turn": "white" if gdata["target_color"] == chess.WHITE else "black",
            "fen": gdata["target_fen"],
            "uci": gdata["target_uci"],
            "san": gdata["target_san"],
            "is_tactical_sacrifice": gdata["is_tactical_sacrifice"],
            "tactical_rationale": gdata["tactical_rationale"]
        })
    return results

if __name__ == "__main__":
    res = verify_all_historical_positives()
    print(f"All {len(res)} historical positive positions successfully verified against reconstructed PGNs!")
