# Chess Brilliant Counter — Product & Engineering Task File

**Purpose:** Turn `whysooraj/chess-brilliant-counter` from a promising local prototype into a trustworthy, usable public product.

**Target branch:** `web-architecture`  
**Primary implementation language:** Python for analysis; JavaScript only for the Cloudflare/static edge adapter and frontend.  
**Implementation style:** Small, reviewable commits. Tests with every behavioural change. Do not claim a task is done because the code was edited; prove it with tests or a reproducible manual check.

---

## 0. Mission and non-negotiable rules

Build a service that lets a person enter a Chess.com username or upload PGN files, scans their games, identifies possible sacrifices, verifies candidates with the real Stockfish engine, and explains the resulting positions.

The product must be honest. A move must never be called engine-verified unless it actually passed the Python/Stockfish verification pipeline. A heuristic must never be presented as a confirmed brilliant move. A progress bar must show actual work. A demo dataset must be labelled as a demo.

### Non-negotiable rules

1. **One analysis implementation.** `src/parser.py`, `src/classifier.py`, `src/see.py`, and `src/engine.py` are the canonical analysis path. Do not reimplement chess logic in `functions/api/analyze.js`.
2. **No fabricated data.** Do not hardcode evaluation scores, continuation lines, percentages, counts, or fake progress.
3. **Do not silently downgrade accuracy.** If Stockfish is unavailable or analysis fails, return an explicit failure/partial result. Do not fall back to SAN prefix matching while keeping the same result labels.
4. **Do not claim equivalence to Chess.com's proprietary brilliant-move classifier.** Describe results as this project's engine-verified sacrifice/brilliant candidates unless an independently validated comparison supports a stronger claim.
5. **Do not add fake accounts.** No password form or localStorage-only sign-in. Public username analysis should work without an account. Add real accounts only when there is a concrete product need and a real authentication backend.
6. **Do not weaken tests to improve the score.** Fix the cause. Keep known difficult chess positions in the regression set.
7. **Do not delete files before checking references.** Audit scripts, build copies, tests and Stockfish assets first. Preserve reproducible research material and required licences.
8. **Do not push directly to the default branch.** Work on a dedicated feature branch or the branch explicitly assigned by the owner. Do not force-push.
9. **Do not run unbounded Stockfish processes.** Engine workers must have explicit CPU, memory, queue and concurrency limits.
10. **Do not expose private job data.** A user's analysis job and result data must not be retrievable by guessing another job identifier or changing a username.

---

## 1. What exists now — baseline from the inspected repository

Repository: `https://github.com/whysooraj/chess-brilliant-counter`  
Branch inspected: `web-architecture`  
Latest inspected commit: `d495309c6f0fc1b2fba35faa9682b191c3b5abc2` — `fix: thread-local sqlite connections, project_root export paths, edge heuristic label`.

The repo has useful foundations:

- Python analysis pipeline using `python-chess` and Stockfish 18.
- Candidate discovery using static exchange evaluation (SEE).
- Deep verification in `src/classifier.py`.
- Engine wrapper and SQLite cache in `src/engine.py`.
- Per-thread SQLite connections were introduced in `src/db.py` in the latest inspected commit.
- Export paths in `src/app.py` were changed to resolve against the project root.
- A FastAPI analysis path exists in `web/server.py`.
- A Cloudflare Pages Function exists in `functions/api/analyze.js`.
- A separate static deployment tree exists under `cloudflare-build/`.
- The public page has a board modal, result table, demo dataset and a username search.

### Findings that still need work

These are based on the inspected files. Recheck each before changing it because the repository may have moved since this baseline.

1. `functions/api/analyze.js` uses SAN prefix heuristics (`Qx`, `Rx`, `Bx`, `Nx`) and game-result/check shortcuts. It sets each row's `classification` to `heuristic_candidate`, but the response still places the count in `confirmed_brilliants`. The endpoint fabricates evaluation values and continuation text. It does not run Stockfish.
2. `cloudflare-build/functions/api/analyze.js` is a second copy of the Cloudflare function and can drift from `functions/api/analyze.js`.
3. `web/server.py` has an in-memory `JOBS` dictionary. Jobs disappear after a process restart. It runs candidate verification sequentially in a request worker.
4. `src/db.py` now uses `threading.local()`, but its `close()` method only closes the connection belonging to the calling thread. Worker lifecycle must close each connection from its owning thread.
5. `src/engine.py` has broad exception handlers around cache reads/writes. Cache failures can disappear without useful logs. Engine failure handling also needs review.
6. `web/server.py` validates usernames, but mode validation, rate limits, resource limits, API failure semantics and user-visible job ownership need stronger contracts.
7. The static frontend interpolates API/dataset values into `innerHTML`. Treat remote player names, SAN, continuation strings and all result fields as untrusted text.
8. The `whysooraj` path loads a fixed JSON dataset. It is useful as a sample, but it must not look like a fresh live scan of any user.
9. The static page has localStorage-only sign-in/sign-up. Any non-empty email/password is accepted. It is not authentication and should be removed.
10. `full` mode in the Cloudflare function truncates archive history when there are more than two archives. This must be fixed in the canonical backend flow.
11. The README is only 34 lines and explains the local CLI, not the deployed product, architecture, setup, deployment, limitations or accuracy validation.
12. The CLI `main.py` has a machine-specific virtual-environment shebang. It will not work on another machine as written.
13. The current PGN export writes a FEN plus one SAN move and a continuation comment. It does not reconstruct and export the original complete game with the move annotated.
14. The `scripts/`, `tests/`, templates and bundled Stockfish files need a full audit. The previous roast reported 77 passing unit tests, but the audit must run the current checked-out suite and inspect the actual test source.

### Correct interpretation of the previous roast

The previous roast's SQLite cross-thread connection finding and CWD export-path finding were addressed in commit `d495309`. Do not reopen them as unfixed without reproducing a regression. The Cloudflare heuristic problem was only partly addressed: individual rows carry `heuristic_candidate`, but the aggregate API field still says `confirmed_brilliants`, and the endpoint still fabricates evaluations. The duplicate build copy and cache exception handling also remain audit items.

---

## 2. Target architecture

Use this as the target direction. Keep the implementation as simple as possible while satisfying it.

```text
Browser
  |
  v
Cloudflare Pages (static frontend)
  |
  v
Cloudflare API adapter / proxy
  |
  v
Python FastAPI analysis service
  |
  +--> Job store (persistent)
  |
  +--> Bounded job queue
          |
          +--> Worker 1: own Stockfish process + own DB connection
          +--> Worker 2: own Stockfish process + own DB connection
          +--> ... fixed maximum worker count
  |
  +--> Game archive cache / analysis cache / result store
```

### Architecture rules

- Cloudflare is the frontend host and a thin API adapter. It must not make up chess results or run a second classifier.
- Python is the single source of truth for parsing, candidate detection, Stockfish evaluation and classification.
- The CLI and web service must call the same application/service functions. Do not fork business logic between CLI and web routes.
- Each worker owns its Stockfish process. Do not share one `chess.engine.SimpleEngine` instance across threads or concurrent jobs.
- Each worker opens and closes its SQLite connection in that same worker thread. Keep `check_same_thread=True` when using one connection per thread; do not use `check_same_thread=False` as a substitute for ownership and locking.
- Use SQLite for local/single-instance development if that is the simplest path. For a multi-instance public service, define a storage interface and use a server-grade shared database/queue. Do not assume local SQLite files are shared between deployed instances.
- Do not introduce Redis, PostgreSQL, Docker, auth or another service just for fashion. Add each only when the actual deployment needs it. A persistent queue and bounded workers are required; the backing technology can be selected based on the deployment target.

### API contract

Use an asynchronous job API. The browser must not hold one request open for a full lifetime scan.

**Create job**

`POST /api/analyze`

Request:

```json
{
  "username": "chesscom_username",
  "mode": "quick"
}
```

Allowed modes: `quick`, `standard`, `full`.

Response: HTTP `202 Accepted`.

```json
{
  "job_id": "opaque-random-id",
  "status": "queued"
}
```

**Read job status**

`GET /api/status/{job_id}`

Response example:

```json
{
  "job_id": "opaque-random-id",
  "status": "running",
  "phase": "stockfish_verification",
  "progress_percent": 42,
  "games_found": 500,
  "games_processed": 210,
  "candidate_count": 83,
  "candidates_processed": 35,
  "verified_count": 8,
  "borderline_count": 4,
  "rejected_count": 23,
  "message": "Verifying candidate 35 of 83"
}
```

Terminal statuses: `completed`, `failed`, `cancelled`, `partial`. A partial result must say which work was not completed and why.

**Read results**

`GET /api/results/{job_id}?page=1&page_size=25`

Return paginated results, counts by classification, analysis metadata and the job's scan scope. Avoid returning thousands of rows in the status polling response.

**Cancel job**

`POST /api/jobs/{job_id}/cancel`

Only the owner/capability holder may cancel it. A cancelled job must persist the completed work and its checkpoint.

The Cloudflare endpoint should proxy these requests to the Python service and pass through HTTP status codes and JSON. It should not return a fake synchronous analysis payload.

---

# 3. Implementation tasks

Tasks are ordered by dependency and risk. Complete Phase 1 before spending time on dashboard polish or growth features.

## Phase 1 — Correctness and one source of truth

### T01 — Replace the Cloudflare heuristic analyzer with a Python backend proxy

**Priority:** P0 / release blocker  
**Files:** `functions/api/analyze.js`, `cloudflare-build/functions/api/analyze.js`, `web/server.py`, frontend scan code.

**Problem**

The Cloudflare function scans SAN strings and uses the game result/check status to decide which moves look promising. It sets made-up values such as `+5.40`, `+3.85` and synthetic continuation text. The response uses `confirmed_brilliants` even though the returned rows are only heuristics. This is the biggest trust failure in the product.

**Implementation**

1. Remove all chess classification logic from the Cloudflare function.
2. Turn the Cloudflare function into a thin adapter to the Python FastAPI service.
3. Add a server-side environment variable such as `ANALYSIS_API_BASE_URL`. Do not hardcode a private backend URL or secrets in frontend JavaScript.
4. Proxy `POST /api/analyze`, `GET /api/status/{job_id}`, results and cancellation routes. Forward request IDs and response status codes.
5. Set upstream request timeouts. Handle unavailable backend with a clear `503` response, not an empty successful report.
6. Do not accept arbitrary upstream URLs from the browser. The only upstream base URL comes from deployment configuration.
7. Remove fake evaluation and continuation generation completely.
8. If the backend is unavailable, show: `Analysis service is temporarily unavailable. No result was generated.`
9. If a heuristic-only diagnostic is kept for development, give it a separate internal endpoint and a visibly different type such as `heuristic_candidate`. Never count it as a verified result.

**Tests**

- Valid request is proxied and returns `202` plus `job_id`.
- Backend `400`, `404`, `429`, `500` and timeout are passed through or mapped consistently.
- Backend offline returns `503` with a useful JSON error.
- No path in the function can produce `confirmed_brilliants` from SAN prefixes.
- Search the function for hardcoded centipawn values and synthetic continuation strings; there must be none.

**Done when**

A public user request always reaches the same Python classifier used by the CLI. If Stockfish cannot run, the user sees a failure/partial status. No fake brilliant count is returned.

### T02 — Define one result vocabulary and honest count semantics

**Priority:** P0  
**Files:** `src/classifier.py`, `src/app.py`, `web/server.py`, API schema, frontend.

**Problem**

The app and API use labels that can imply more certainty than the classifier has demonstrated. The current classifier notes that some engine-supported moves await human review. This product is not proven to reproduce Chess.com's internal classifier.

**Implementation**

1. Define one enum/literal set used throughout Python and serialized API responses:
   - `verified_brilliant_candidate`: passed this project's engine/sacrifice rules.
   - `borderline`: plausible candidate but does not meet all strict rules.
   - `rejected`: evaluated and failed the rules.
   - `unverified`: analysis did not finish or required evidence was unavailable.
2. Decide whether the existing internal `brilliant` value is kept for backwards compatibility. If kept, document the migration and map it to a careful public label. Do not silently reinterpret historical rows.
3. Rename aggregate counts to `verified_candidate_count`, `borderline_count`, `rejected_count`, `unverified_count`. Do not put heuristic or pending rows inside a verified count.
4. Store the rule/classifier version used for each result.
5. Public copy must say `engine-verified by this project's rules`, not `official Chess.com brilliant` or `exactly matches Chess.com`.
6. Explain that a Stockfish evaluation is engine evidence, not a guarantee that Chess.com would assign the same badge.

**Tests**

- Every stored classification maps to exactly one API label.
- Pending, heuristic, failed and partial candidates cannot increase the verified count.
- Historical data migration is tested with old and new rows.
- UI labels and summary counts agree with API values.

**Done when**

There is no response field called `confirmed_brilliants` unless it is backed by the strict verified pipeline and the product copy clearly defines what “confirmed” means. Prefer the more explicit `verified_candidate_count`.

### T03 — Finish the SQLite thread-safety and connection lifecycle work

**Priority:** P0  
**Files:** `src/db.py`, `src/app.py`, `web/server.py`, tests.

**Status:** `threading.local()` was added in commit `d495309`; this task is to validate and complete lifecycle handling, not blindly reapply the old fix.

**Implementation**

1. Keep one SQLite connection per thread using `threading.local()`.
2. Keep SQLite's default thread check enabled. A connection must only be used and closed by its owner thread.
3. Ensure every worker calls `Database.close()` in a `finally` block inside that worker thread.
4. Review the current `BrilliantCounterApp.close()` and all exception paths to make sure engine and DB resources close even if download, parsing or verification fails.
5. Add a configurable SQLite `busy_timeout` and enable foreign keys. Confirm WAL is suitable for the actual deployment.
6. Use explicit transaction boundaries. Avoid leaving a transaction open if an exception occurs.
7. If a pool owns long-lived threads, add worker-thread shutdown that closes each thread's connection from that same thread. Do not attempt to close another thread's connection from the main thread.
8. Add schema migrations with version tracking rather than indefinitely adding ad-hoc `ALTER TABLE` checks.

**Tests**

- Multiple threads each create/use their own connection and execute reads/writes without `ProgrammingError`.
- Simultaneous writes do not corrupt data; expected lock contention is handled.
- A worker exception still closes its own connection and engine process.
- `close()` is safe when called more than once.
- The existing CLI and web flows still work.

**Done when**

A repeatable multi-threaded test passes and worker shutdown leaves no open SQLite connections or Stockfish processes.

### T04 — Make exports correct, portable and playable

**Priority:** P1  
**Files:** `src/app.py`, export tests, README.

**Status:** CWD-independent output paths were fixed in `d495309`. Verify that regression and improve the PGN format.

**Implementation**

1. Keep CSV, JSON and PGN output paths rooted in a configured output directory or project data directory. Do not write to whichever CWD launched the program.
2. Prefer a user-configurable `--output-dir` with a safe default. Create the directory when needed.
3. Export the full original PGN game and annotate the target move with a comment/NAG. A FEN plus one isolated SAN move is not a complete game export.
4. Use `python-chess` to load the stored original PGN, find the exact ply/UCI move, attach the result note, and serialize valid PGN.
5. If the original game cannot be reconstructed, emit a clearly labelled position-study PGN with a valid FEN setup and correct move sequence. Do not pretend it is the full original game.
6. Make file writes atomic: write to a temporary file then replace the destination.
7. Do not export private internal paths or environment variables.

**Tests**

- Run export from the repository root and from an unrelated directory such as `/tmp`.
- Parse the exported PGN again with `python-chess`.
- Confirm the brilliant move appears at the correct ply in the original game.
- Confirm filenames and output directory are deterministic.

**Done when**

CSV/JSON/PGN can be downloaded or opened by standard tools, and PGN contains the actual game with the annotated move.

### T05 — Stop swallowing engine-cache errors

**Priority:** P1  
**Files:** `src/engine.py`, `src/db.py`, tests.

**Problem**

Broad `except Exception: pass` handlers around SQLite cache reads/writes hide schema errors, disk errors, malformed JSON and programming bugs.

**Implementation**

1. Catch `sqlite3.Error` for database operations and `json.JSONDecodeError` for corrupted cached MultiPV JSON.
2. Use the project's logger. Include operation, exception type and a safe cache key prefix; do not log PGNs or private data unnecessarily.
3. On a cache read failure, skip the cache and perform the engine search. Record a cache-read error metric.
4. On a cache write failure, return the real engine result and log that caching failed. Never turn a failed cache write into a failed chess evaluation.
5. On malformed cache data, invalidate/delete the bad row where safe, then recalculate.
6. Do not catch `Exception` around unrelated code just to keep execution going. Catch engine-specific exceptions and restart the engine only when the process is genuinely unhealthy.
7. Add counters for hits, misses, read errors, write errors and engine restarts.

**Tests**

- Simulate locked/read-only DB, missing column, malformed JSON and disk write failure.
- Confirm cache errors do not produce fake engine values.
- Confirm the engine result is returned when only cache persistence fails.
- Confirm unexpected programming exceptions are visible in tests/logs.

**Done when**

No bare `except Exception: pass` remains in the engine cache path.

### T06 — Audit and validate the classifier's chess logic

**Priority:** P0  
**Files:** `src/classifier.py`, `src/see.py`, `src/parser.py`, `src/engine.py`, chess regression tests.

**Goal**

Prove that the classifier's material, evaluation, mate and acceptance calculations use a consistent point of view and do not mark ordinary winning captures as sacrifices.

**Implementation**

1. Write down the score orientation contract for every engine method:
   - `evaluate_position(fen)` returns score from the side-to-move perspective, or clearly document/implement another single convention.
   - `evaluate_specific_move(fen, move)` returns score from the perspective of the player who made the move.
   - Acceptance searches must use the same documented perspective.
2. Audit all sign inversions around `board.push()` and `board.pop()`.
3. Confirm `fen_before`, `fen_after`, player colour, move UCI, SAN, score and continuation all refer to the same move.
4. Test normal winning captures, equal exchanges, poisoned captures, deflection sacrifices, exchange sacrifices, queen sacrifices, en passant, castling, promotion and underpromotion.
5. Ensure an already-hanging piece moved to another attacked square is not automatically counted as a new sacrifice.
6. Ensure a capture that wins more material than it gives up is not labelled as a sacrifice merely because some other piece is attacked.
7. Test forced moves, already-crushing positions and forced mates. Check mate-score sign and missing score handling.
8. Inspect acceptance search: it must test legal opponent captures of the offered material, and it must not report a sacrifice as sound based on an incomplete or failed search.
9. Make search limits configurable. Store actual depth/nodes/time for the result. Do not claim a fixed depth if the time-limited search did not reach it.
10. Keep the current known regression cases, including the queen-sacrifice forced-mate case and previously reviewed brilliant/rejected examples.
11. Return structured evidence fields, not only a classification string: `material_concession`, `is_best_move`, `eval_drop_cp`, `score_after_cp`, `acceptance_score_cp`, `mate_status`, `search_complete`, `notes`.

**Tests**

- Unit tests for every condition above.
- Regression tests for prior false positives and false negatives.
- Test the engine API using controlled/fake engine responses for score orientation, and a smaller real-Stockfish smoke suite for end-to-end validation.
- Run the full test suite repeatedly to catch intermittent cases.

**Done when**

All score perspectives are documented and tested. Known false-positive examples are rejected. A failed/incomplete engine search cannot silently become a brilliant result.

---

## Phase 2 — Tests, audit and maintainability

### T07 — Add tests for every user-facing route and deployment adapter

**Priority:** P0  
**Files:** `tests/`, `web/server.py`, `functions/api/analyze.js`, frontend JS.

**Implementation**

1. Add FastAPI tests using `TestClient` or the current supported test client.
2. Test `POST /api/analyze`, `GET /api/status/{job_id}`, results, cancellation, unknown job, invalid username and invalid mode.
3. Mock Chess.com HTTP responses. Do not depend on live Chess.com for deterministic tests.
4. Test missing player, empty archives, 429, 5xx, timeout, malformed JSON and partial archive failure.
5. Add Cloudflare Function tests using the supported Worker test environment or a lightweight mocked request/context harness.
6. Test the Cloudflare proxy contract: status code, JSON body, headers, timeouts and backend outage.
7. Add frontend smoke tests for loading, failed, partial and completed states. Check that text is rendered safely.
8. Add a small end-to-end test with a fixture PGN and a controlled engine response. Keep one optional real Stockfish smoke test for CI environments that have the binary.
9. Add tests for the actual build output in `cloudflare-build`, not only source modules.

**Done when**

The app's browser-facing path is covered by automated tests. A Python-only unit-test count is not presented as whole-product coverage.

### T08 — Audit every file the first roast did not read

**Priority:** P1  
**Scope:** `scripts/*`, `tests/*`, `web/templates/index.html`, `cloudflare-build/*`, `bin/stockfish/*`, config files, generated data.

**Implementation**

1. Produce a repository inventory with file count, size, file type and purpose.
2. Read the full test suite and identify missing high-risk coverage.
3. Audit all scripts for secrets, destructive operations, stale benchmark assumptions, one-off data edits and code duplicated in production modules.
4. Audit the full web template and JavaScript event flow. Check every API call, empty state and failure state.
5. Inspect generated output files and compare them with source files. Identify which files are canonical and which are generated.
6. Inspect Stockfish binary architecture, executable permission, version output, NNUE files, hash verification and licensing/attribution obligations. Do not replace or modify engine assets without verifying hashes and source.
7. Check `.gitignore` for `.venv`, DBs, user archives, logs, exports, secrets, caches and temporary artifacts.
8. Record each finding with file, line, risk, reproduction, fix and test.

**Done when**

Every production path and every previously unread directory has an owner/purpose and a recorded audit status. No unread path is treated as safe merely because the unit tests pass.

### T09 — Consolidate scripts without deleting useful research

**Priority:** P2  
**Files:** `scripts/*`, docs, package/test configuration.

**Implementation**

1. Classify each script as: production tool, reproducible benchmark, data migration, one-time experiment, obsolete duplicate, or unsafe.
2. Search all imports, workflow references, README references and shell commands before moving/deleting anything.
3. Keep useful reproducible research scripts. Move them into clear areas such as `scripts/benchmarks/`, `scripts/data/` and `scripts/dev/`.
4. Give retained scripts a short README explaining purpose, required input, output, whether it mutates data and how to run it safely.
5. Move shared logic into `src/` rather than copying classifier/engine code into scripts.
6. Delete only proven obsolete duplicates. Preserve raw datasets and research notes needed to reproduce classifier decisions.
7. Use dry-run defaults for scripts that modify or delete data.

**Tests**

- All referenced scripts still run or have a documented replacement.
- No production module imports from a one-off research script.
- Destructive scripts require explicit confirmation/flags and have a dry-run mode.

**Done when**

The scripts directory is understandable and reproducible, not merely smaller.

### T10 — Generate deployment artifacts instead of maintaining duplicate source

**Priority:** P1  
**Files:** `functions/`, `cloudflare-build/`, CI/build config, `.gitignore`.

**Implementation**

1. Identify the actual Cloudflare Pages build root and deployment command before changing layout.
2. Choose one canonical source directory for the static frontend and one canonical source for Cloudflare Functions.
3. Add a deterministic build script that creates `cloudflare-build/` (or the chosen output directory) from canonical sources.
4. Do not hand-edit both `functions/api/analyze.js` and `cloudflare-build/functions/api/analyze.js`.
5. If generated output must be committed for the current deploy setup, CI must regenerate it and fail if the checked-in output differs. Prefer not committing generated output if the hosting setup supports build artifacts.
6. Add a CI check that detects source/build drift.
7. Confirm CSS, JS, assets, manifest and API routes are all present in the final deployed artifact.

**Tests**

- Clean checkout builds successfully.
- Build is deterministic.
- A source change appears in the output without manual copying.
- No stale heuristic endpoint survives in generated output.

**Done when**

There is one source of truth and the deployed build can be recreated from a clean checkout.

### T11 — Fix packaging and first-run setup

**Priority:** P1  
**Files:** `main.py`, dependency files, README, `bin/stockfish/`, setup scripts.

**Implementation**

1. Remove the hardcoded `/home/whysooraj/.../.venv/bin/python` shebang. Use `#!/usr/bin/env python3` or a documented module invocation.
2. Pin or constrain Python dependencies with a reproducible dependency file and lock strategy.
3. Add a startup check for Python version, required packages, Stockfish executable, NNUE assets and supported CPU architecture.
4. If there is no compatible bundled Stockfish binary, provide a clear installation/download path. Do not silently select an incompatible executable.
5. Verify executable permissions and binary checksums at startup or in a packaging test.
6. Document Linux setup first, then supported macOS/Windows status. Do not imply platforms work unless tested.
7. Confirm Stockfish licensing and attribution/source requirements for the exact binary distribution. Include required licence material.
8. Add one clean-install smoke test from a fresh virtual environment.

**Done when**

A user other than the repository owner can clone the repo, install dependencies, run a health check and complete a small sample analysis without editing local absolute paths.

---

## Phase 3 — A reliable multi-user analysis service

### T12 — Add a bounded Stockfish worker pool

**Priority:** P0 for public service  
**Files:** `web/server.py`, new worker/service module, `src/engine.py`, `src/db.py`.

**Problem**

The web path currently processes candidates sequentially within one job and can create one engine per request. Unbounded user requests can overload CPU and RAM. A Stockfish process is stateful and must not be shared unsafely between concurrent tasks.

**Implementation**

1. Separate job orchestration from the analysis logic. Create a worker/service module rather than putting everything inside FastAPI route functions.
2. Add a bounded queue with a configurable maximum number of queued jobs and active workers.
3. Each worker owns one Stockfish process (or a deliberately managed per-job process). Never share one engine object concurrently.
4. Each worker opens its own DB connection in its own thread/process and closes it in the same execution context.
5. Set explicit `Threads` and `Hash` per engine. The total engine thread count must not exceed the server CPU budget.
6. Add a maximum games/candidates per job for each scan mode and reject work when the queue is full.
7. Support graceful shutdown: stop taking new jobs, finish or checkpoint active work, close Stockfish and DB resources.
8. Avoid multiplying concurrency accidentally (for example, 4 web jobs × 4 Stockfish threads × 4 engine workers).
9. Make worker count and engine settings configurable by environment variables with safe defaults.
10. Measure throughput and resource use with representative jobs before increasing defaults.

**Tests**

- Concurrent jobs never share an engine process.
- Maximum active workers is respected.
- Queue-full returns a clear retryable response.
- Engine process exits after worker shutdown.
- One failed job does not crash or corrupt other jobs.

**Done when**

A load test with several simultaneous users stays within configured CPU/RAM/worker limits and returns correct results.

### T13 — Persist jobs and analysis state

**Priority:** P0 for public service  
**Files:** `web/server.py`, `src/db.py`, new job repository/service module, schema migrations.

**Problem**

`JOBS` is process memory. Restarting the service loses job status. Users cannot reliably refresh or return to an unfinished analysis.

**Implementation**

1. Add a persistent job model with job ID, owner/capability, username, mode, status, phase, counters, timestamps, error code and checkpoint.
2. Add a job repository interface. SQLite can implement local single-instance development; use a shared database for multi-instance production.
3. Persist phase/counter changes periodically, not after every tiny operation if that would create excessive writes.
4. Persist candidate processing status and engine metadata so the worker can resume after a crash.
5. On restart, mark interrupted jobs as `interrupted` and either safely requeue from a checkpoint or expose a clear resumable state.
6. Store results by job/run, or include a run identifier so a new scan does not mix with stale results from old scans.
7. Add retention/cleanup policy for old job records and temporary data.
8. Do not rely on username-only database separation as job ownership. Use an opaque capability token or real authenticated owner when retrieving job data.

**Tests**

- Create job, restart application, read job and result state.
- Simulate failure between two candidate batches and resume without duplicate results.
- Ensure one user's job ID cannot read another user's private result.
- Test data retention and cleanup.

**Done when**

Jobs survive app restarts and users can retrieve their existing job status/results safely.

### T14 — Implement cancellation, checkpointing and resume

**Priority:** P1  
**Files:** job service, worker, database schema, frontend.

**Implementation**

1. Check cancellation between archives, games and candidate evaluations.
2. Do not interrupt Stockfish at unsafe points without handling the engine state. Use supported engine stop/timeout behaviour.
3. Persist processed candidate IDs and job checkpoint after each batch.
4. On resume, query only pending/unprocessed candidates for that job.
5. Make retries idempotent: a repeated job step must not duplicate verified records or inflate counts.
6. Preserve partial results after cancellation/failure.
7. Show `Cancel` while a job runs and `Resume` only when a resumable checkpoint exists.

**Tests**

- Cancel during download, parsing and verification.
- Resume after cancellation and after simulated process failure.
- Check no duplicate result rows or inflated counters.

**Done when**

A multi-hour scan can be stopped and resumed without starting from zero or losing finished work.

### T15 — Fix scan modes and incremental Chess.com sync

**Priority:** P0  
**Files:** `src/downloader.py`, `web/server.py`, scan settings and API validation.

**Problem**

The Cloudflare function currently truncates full history when there are more than two archives. Fixed archive counts are also a poor proxy for game counts.

**Implementation**

1. Define documented limits, configurable on the backend:
   - `quick`: latest 50 games.
   - `standard`: latest 500 games.
   - `full`: all available archives/games within explicit service resource limits.
2. Apply game limits after retrieving/reading archive data, not by assuming two archives equal a fixed number of games.
3. For full mode, iterate every archive. Never truncate just because the archive list contains more than two items.
4. Process archives incrementally. Do not load the player's entire lifetime history into RAM when a generator/streaming approach can be used.
5. Reuse the archive cache. Refresh the current month and any stale archive according to a documented policy.
6. Deduplicate games by stable Chess.com game URL/id. Deduplicate moves by game ID + ply + UCI or a stable move primary key.
7. Detect new archives and only parse new/changed games on incremental scans.
8. Report scope exactly: number of archive months requested, games found, games skipped, games parsed and any limits reached.
9. Distinguish `player not found`, `player has no public games`, `Chess.com unavailable`, `rate limited`, and `partial archive failure`. Do not turn every error into an empty archive list.
10. Respect upstream rate limiting, backoff and `Retry-After`. Do not use parallel requests that overload Chess.com.

**Tests**

- Quick/standard/full fixtures with more than two archives.
- Full mode includes old games.
- Standard stops at the configured game count.
- Current month refresh does not redownload every unchanged archive.
- Duplicate archive/game data does not create duplicate moves or candidates.
- 404 differs from 429/5xx/timeout.

**Done when**

The scan scope matches the selected mode and the report says exactly what was scanned.

### T16 — Harden API input, job isolation and upstream fetching

**Priority:** P0  
**Files:** `web/server.py`, Cloudflare adapter, downloader, frontend.

**Implementation**

1. Validate username with the same conservative Chess.com username rule at both the edge and Python API. Reject overlong, malformed or unexpected values before constructing a URL or DB path.
2. Validate `mode` against an enum. Unknown values must be `400`, never silently treated as `quick` or `full`.
3. Set body size limits and request timeouts.
4. Validate every archive URL before fetching it. Require HTTPS and the expected Chess.com API host/path. Do not fetch arbitrary URLs from JSON responses.
5. Use a single HTTP client with configured connect/read/write/pool timeouts and bounded retries.
6. Respect `429` and `Retry-After`; distinguish permanent and retryable errors.
7. Add rate limiting and per-job resource limits. Configure Cloudflare rate limiting or a backend limiter; do not rely only on frontend disabled buttons.
8. Limit active jobs and queued jobs per client/user. Return `429` or `503` with `Retry-After` where appropriate.
9. Use unpredictable job IDs and a job capability/owner check for status, results and cancellation.
10. Do not expose exception stack traces, local filesystem paths, engine command lines or internal server details in public errors.
11. Add security headers and restrictive CORS only for the actual frontend origin(s).
12. Add a privacy/data-retention note explaining that Chess.com game history is public API data and what the service stores.

**Tests**

- Invalid usernames/modes, oversized requests, arbitrary archive URLs, bad job IDs and cross-user job access.
- Rate-limit and queue-limit behaviour.
- No internal path or traceback in public error JSON.

**Done when**

A public user cannot inject a URL/path, consume unbounded engine resources, or read another user's job by changing a request parameter.

### T17 — Add operational logging, health checks and service limits

**Priority:** P1  
**Files:** backend, worker service, deploy config, docs.

**Implementation**

1. Add structured logs with request ID, job ID, phase, elapsed time and error category.
2. Do not log PGN content, full FEN lists, credentials or unnecessary personal data.
3. Add `/health` for process health and `/ready` for backend/engine readiness. Health must not start a full engine scan.
4. Track queue depth, active workers, job duration, games/sec, candidates/sec, cache hit rate, engine restarts and failed upstream requests.
5. Add explicit limits for maximum games, candidates, per-job time, memory/hash and concurrent jobs.
6. Use actual measured throughput for estimates. If there is insufficient sample data, show no estimate rather than a made-up number.
7. Add graceful shutdown and a clear unhealthy state when Stockfish is missing or unusable.

**Done when**

An operator can tell whether the service is healthy, overloaded, waiting on Chess.com or failing inside Stockfish without reading raw source code.

---

## Phase 4 — Prove accuracy and make analysis useful

### T18 — Build a human-reviewed classifier benchmark

**Priority:** P0 for accuracy claims  
**Files:** `tests/fixtures/`, benchmark scripts, classifier docs, CI.

**Problem**

A passing unit suite proves code executes; it does not prove the product finds brilliant sacrifices accurately. A self-curated test set can overfit the classifier.

**Implementation**

1. Create a versioned, deduplicated dataset of positions with move UCI, FEN, side to move, player rating, game link (where distribution is permitted), label and human reviewer notes.
2. Labels should distinguish genuine sacrifice, ordinary capture, sound sacrifice, unsound sacrifice, forced move, already-winning move and uncertain case.
3. Use at least two human reviews for ambiguous/high-impact cases. Keep disagreement visible; do not force an artificial consensus.
4. Split the dataset into development and held-out test sets. Never tune thresholds against held-out results.
5. Track precision, recall, false-positive rate and false-negative rate. Show the confusion matrix and sample size.
6. Report results by rating band and tactic type where the sample supports it.
7. Keep the current hand-picked regression examples, but do not treat them as a representative population.
8. Version classifier thresholds/configuration and benchmark output.
9. Make the benchmark reproducible with recorded Stockfish binary hash, NNUE hashes, threads, hash size, search limits and runtime environment.
10. Set a release threshold based on a labelled test set. Prioritise low false-positive rate: a false “brilliant” claim destroys trust faster than missing a borderline move.

**Tests**

- Dataset has no duplicate FEN+UCI cases unless explicitly marked as repeated contexts.
- Test split membership is fixed and hashed/versioned.
- Benchmark script reproduces stored metrics.
- A threshold change must show before/after metrics and cannot silently worsen held-out precision.

**Done when**

The team can state the measured classifier accuracy on a documented held-out set. Do not advertise precision/recall until there is enough reviewed data.

### T19 — Add a real “why this move?” explanation view

**Priority:** P1 / core user value  
**Files:** `cloudflare-build/index.html` or canonical frontend, result API, classifier output.

**Goal**

Do not only tell someone that a move is brilliant. Show the chess reason in a way a player can inspect.

**Implementation**

For each result, show:

1. The original board position and the move played.
2. The engine's top move(s) before the move.
3. The move's evaluation and evaluation drop, with the score perspective clearly labelled.
4. The opponent's best response.
5. The strongest continuation as replayable legal moves, not a free-form sentence.
6. What happens if the opponent accepts the sacrifice.
7. Material gained/lost and the SEE explanation.
8. Why the classifier accepted or rejected the candidate, with a short human-readable reason.
9. Search metadata and a note that deeper searches can change engine evaluations.
10. A link to the original Chess.com game when available.

Use actual UCI/PV data. Parse and replay PV lines with `python-chess` or a validated chessboard library. Do not concatenate guessed SAN strings.

**Tests**

- Every displayed move can be replayed legally from the supplied FEN.
- Perspective and sign labels match the engine result.
- Missing PV or incomplete search displays a clear unavailable state.
- Board controls work with promotions, castling and en passant.

**Done when**

A player can open a result, replay the key line and understand the sacrifice's point without interpreting raw UCI strings.

### T20 — Add a “why not?” report for mistakes and missed chances

**Priority:** P2  
**Files:** classifier, results API, dashboard.

**Implementation**

1. Preserve rejected candidates with useful rejection reasons. Do not discard all analysis evidence after a move is rejected.
2. Add a separate report section for:
   - sound-looking candidates rejected by deeper analysis;
   - sacrifices that were unsound if accepted;
   - near-best alternatives;
   - missed tactical opportunities, only if an explicit search is implemented.
3. Keep “missed brilliant” distinct from “mistake”. Do not label a move as missed unless the engine search identifies a concrete alternative and the position is validated.
4. Show best line vs played line and the evaluation difference.
5. Add filters by game, date, opening, rating and time control when the data exists.

**Done when**

Users learn from rejected and missed candidates without the app pretending it knows more than its search established.

### T21 — Add PGN upload as a second input path

**Priority:** P1  
**Files:** parser/service/API/frontend.

**Implementation**

1. Accept `.pgn` upload with strict file-size and game-count limits.
2. Parse with `python-chess`; do not split PGN text manually.
3. Support multiple games in one PGN. Handle comments, variations, headers, promotions and malformed games gracefully.
4. Let users choose which side/player to analyse when usernames cannot identify the target.
5. Do not store uploaded files indefinitely by default. Document retention and delete temporary files after parsing unless the user explicitly saves the import.
6. Validate file type by content/parser, not filename extension alone.
7. Reuse the exact same candidate discovery and verification service as Chess.com imports.
8. Return per-game parse errors without failing every valid game in the upload.

**Tests**

- One game, many games, malformed game between valid games, large file, wrong file, no target side and special chess rules.

**Done when**

A user can upload PGN and obtain the same quality of verified results as a Chess.com scan.

### T22 — Make the sample dataset and demo honest

**Priority:** P0  
**Files:** `cloudflare-build/index.html`, `cloudflare-build/brilliants_whysooraj.json`, canonical frontend, data documentation.

**Implementation**

1. Remove the special case that treats `whysooraj` as an instant live result.
2. If the personal dataset is kept, add an explicit `Load sample report` action and visible `Sample data — not a live scan` label.
3. Display the actual dataset generation date, number of games represented, number of rows and engine settings where known.
4. Verify all sample rows before describing them as verified. Rows with missing evaluation/metadata must be labelled incomplete or removed from the verified sample view.
5. Do not hardcode game counts, candidate counts or borderline counts. Derive them from the dataset/API response.
6. Ensure the sample account path and real username path use the same visual result format but different provenance labels.
7. Remove unsupported claims such as “instant full audit”, “entire history” or “verified by Stockfish” when the sample metadata cannot prove them.

**Done when**

A first-time user can clearly tell whether they are viewing sample data or their own fresh analysis.

---

## Phase 5 — Product experience and adoption

### T23 — Rebuild the first-run scan experience and progress UI

**Priority:** P1  
**Files:** frontend HTML/CSS/JS, API status schema.

**Implementation**

1. Make the primary action obvious: enter Chess.com username, choose scan scope, start scan.
2. Remove sign-in/sign-up UI until real authentication exists.
3. Show the scan scope and limits beside each mode.
4. Use real server phases: `queued`, `fetching_archives`, `parsing_games`, `finding_candidates`, `stockfish_verification`, `saving_results`, `completed`.
5. Poll with backoff or use server-sent events if justified. Do not poll every second forever.
6. Show real counters and a real progress value. Use indeterminate progress while total work is unknown.
7. Show helpful states for no games, private/unavailable profile, rate limit, service outage, partial scan and failed engine.
8. Disable duplicate submissions but enforce all limits on the backend too.
9. Preserve job ID across refresh using a safe mechanism. Do not put sensitive data in localStorage.
10. Make the page usable on mobile widths and keyboard accessible.
11. Add loading skeletons only where they represent real pending data.

**Done when**

A person can start a scan, refresh the page, follow actual progress and understand the final status without guessing.

### T24 — Remove fake authentication and secure dynamic rendering

**Priority:** P0  
**Files:** `cloudflare-build/index.html`, canonical frontend and API.

**Implementation**

1. Delete the client-only email/password modal, sign-in and sign-up handlers, fake welcome message and localStorage identity.
2. Keep username analysis public and account-free for the initial product.
3. Replace dynamic `innerHTML` interpolation with DOM creation and `textContent` for usernames, SAN, continuation, dates and other data fields.
4. If a rich continuation requires markup, construct only trusted elements and assign user data through `textContent`.
5. Validate all URL links before setting `href`; allow only HTTPS Chess.com game URLs for the game link.
6. Apply safe escaping to any server-rendered template values.
7. Add tests with hostile values such as `<img onerror=...>`, quotes, ampersands and unusual Unicode in opponent names and result text.
8. Keep CSP and other security headers compatible with the actual frontend dependencies. Avoid broad unsafe-inline allowances where possible; migrate inline handlers/scripts if needed.

**Done when**

There is no fake sign-in flow and untrusted API data cannot execute as HTML/JavaScript.

### T25 — Build a personal chess analytics dashboard

**Priority:** P2  
**Files:** results model, analytics service, frontend.

**Implementation**

Add only metrics supported by stored data:

- Games analysed and scan date range.
- Verified sacrifice candidates per 100 games.
- Verified/borderline/rejected counts.
- Sacrifice type breakdown.
- White vs Black breakdown.
- Time-control breakdown.
- Rating bands over time.
- Best games and best replayable moves.
- Trend over time when multiple scans exist.

Do not infer opening names, rating progression or trends if the corresponding data is missing or unreliable. Display sample size and filters. Ensure a new scan does not double-count old games.

**Done when**

A returning user can see meaningful patterns across their games, with every statistic traceable to stored game/result data.

### T26 — Add shareable result cards and report links

**Priority:** P2  
**Files:** frontend, result API, share-card rendering.

**Implementation**

1. Create a shareable card for a single move and a summary card for a scan.
2. Include username, scan date, game link, move notation and a clear label such as `Engine-verified sacrifice candidate`.
3. Never share a private PGN or full result data by default.
4. Add a stable report URL only after job/result ownership and retention rules are implemented.
5. Allow users to make a report public explicitly. Use an unguessable share token and a revoke action.
6. Include a link back to the interactive board/replay.
7. Add Open Graph metadata for public shared reports.

**Done when**

A user can share a move/report without exposing unrelated game history or overstating the classification.

### T27 — Polish branding, accessibility and mobile behaviour

**Priority:** P2  
**Files:** canonical frontend CSS/HTML.

**Implementation**

1. Keep the current distinct visual identity if desired; redesign only after the product flow and copy are correct.
2. Remove irrelevant environment badges such as a developer's operating system from the public product.
3. Check responsive layouts for 320px, 375px, 768px and desktop widths.
4. Add visible focus states, keyboard navigation, modal focus trap/escape handling and proper labels.
5. Check contrast, reduced-motion preference and accessible status announcements.
6. Make the chessboard responsive without clipping controls or making squares too small.
7. Use real empty/loading/error states; no placeholder numbers that resemble live data.

**Done when**

The main scan and result replay work on mobile, keyboard and screen-reader workflows without breaking the visual design.

---

## 4. Cross-cutting quality gates

These apply to all tasks. A task is not complete until its relevant gates pass.

### Code and correctness

- Type/shape validation at API boundaries.
- No hardcoded local paths.
- No hardcoded production usernames or personal dataset shortcuts in the main scan path.
- No hidden fallback from engine analysis to heuristics.
- No swallowed unexpected exceptions.
- No stale duplicate implementation in the deployment output.
- Idempotent data writes and explicit DB migrations.
- Engine score orientation and mate handling tested.

### Security

- Validate every user-controlled input.
- Treat Chess.com PGN and account metadata as untrusted input.
- Avoid rendering untrusted values as HTML.
- Restrict upstream fetch hosts.
- Rate-limit expensive work.
- Enforce job ownership/capability checks.
- Avoid exposing secrets, tracebacks and filesystem paths.
- Review file upload size, type and retention.

### Reliability

- Bounded queue and worker concurrency.
- Worker-owned engine/DB lifecycle.
- Persisted job state and checkpoints.
- Graceful shutdown.
- Clear failure/partial status.
- Health/readiness endpoints.
- Retry/backoff for upstream errors.

### Performance

- Reuse archive cache and engine cache safely.
- Do not load all lifetime PGNs into RAM unnecessarily.
- Do not launch an engine per candidate.
- Do not multiply engine thread counts beyond CPU budget.
- Measure with realistic archives and concurrent jobs.
- Keep the accurate search settings; never make results faster by quietly lowering accuracy.

### Product honesty

- Sample data says sample data.
- Partial work says partial.
- Heuristics say heuristic.
- Engine failure says failed/unverified.
- Estimates use measured throughput.
- No unproven accuracy or Chess.com-equivalence claims.

---

## 5. Suggested commit sequence

Do not implement all tasks in one giant change. Use this order, with tests in each commit.

1. `fix: make edge API proxy to canonical analysis service` — T01.
2. `fix: standardize verified result labels and counts` — T02.
3. `test: cover database thread ownership and lifecycle` — T03.
4. `fix: make exports portable and emit valid annotated PGN` — T04.
5. `fix: surface engine cache errors without hiding analysis failures` — T05.
6. `test: harden classifier score perspective and sacrifice regressions` — T06.
7. `test: cover FastAPI and Cloudflare API contracts` — T07.
8. `chore: audit unreviewed scripts, tests, templates and engine assets` — T08.
9. `chore: organise reproducible scripts and benchmarks` — T09.
10. `build: generate Cloudflare deployment artifact from canonical sources` — T10.
11. `build: make local installation reproducible` — T11.
12. `feat: add bounded Stockfish worker pool` — T12.
13. `feat: persist analysis jobs and result state` — T13.
14. `feat: support cancellation and resumable analysis` — T14.
15. `fix: implement truthful quick standard full scan scopes` — T15.
16. `security: validate API requests and isolate analysis jobs` — T16.
17. `feat: add health checks and structured operational metrics` — T17.
18. `test: add held-out human-reviewed classifier benchmark` — T18.
19. `feat: explain verified sacrifices with replayable engine lines` — T19.
20. `feat: show rejected sacrifices and missed tactical chances` — T20.
21. `feat: accept PGN uploads through shared analysis pipeline` — T21.
22. `fix: label personal dataset as sample and remove live-scan shortcut` — T22.
23. `feat: show real job progress and recover scan after refresh` — T23.
24. `security: remove fake auth and safely render untrusted result data` — T24.
25. `feat: add player chess analytics dashboard` — T25.
26. `feat: generate shareable move and report cards` — T26.
27. `polish: improve mobile, keyboard and accessibility support` — T27.

The commit order can change if a dependency requires it, but correctness, API honesty, security and bounded engine execution must remain ahead of product polish.

---

## 6. Definition of a release candidate

A release candidate is not ready until all P0 tasks are done and the following are true:

- A username scan reaches the real Python Stockfish pipeline.
- No public API route can manufacture a brilliant result from SAN patterns or game result.
- Quick, standard and full scan scopes are accurate and reported to the user.
- Results have honest labels and correct aggregate counts.
- The user can refresh and still retrieve job status/results.
- Concurrent scans stay within configured CPU, RAM, queue and rate limits.
- A job can fail or be cancelled without corrupting completed results.
- The test suite covers Python core, FastAPI, Cloudflare adapter and frontend result handling.
- Classifier quality is measured against an independent held-out human-reviewed set before accuracy claims are made.
- No fake authentication remains.
- Dynamic Chess.com data is rendered safely.
- The deployed Cloudflare output is reproducibly built from canonical source.
- Fresh install and deployment instructions work from a clean checkout.

---

## 7. Roast-ultra exit criteria

Run `/roast-ultra` after each major phase, not only once at the end.

Target:

- Score: **8/10 or higher**.
- **0 unresolved BUG, LOGIC, SEC or ARCH findings** in production paths.
- No high-severity correctness or security findings in tests/build/deployment paths.
- Every finding has a disposition: fixed with test, accepted with reason, or documented as out of scope.
- Audit coverage includes `src/*`, `web/*`, `functions/*`, generated Cloudflare output, `scripts/*`, `tests/*`, configs and Stockfish assets.
- All tests pass from a clean checkout.
- No flaky tests are hidden or skipped to obtain a green run.

A roast score is a review signal, not proof that software has no bugs. Do not game the score by suppressing warnings, reducing coverage or deleting difficult tests.

---

## 8. Final report required from the coding agent

When implementation is complete, return a report with:

1. Branch and final commit SHA.
2. Tasks completed, partially completed and deferred.
3. Files changed and why.
4. Exact test commands and outputs.
5. Classifier benchmark metrics and held-out sample size.
6. Stockfish/NNUE hashes and search settings used for the benchmark.
7. Web/API integration test results.
8. Clean-build and deployment verification.
9. Concurrency/load-test details: number of simultaneous jobs, engine threads, peak memory and queue behaviour.
10. Known limitations and unresolved risks.
11. Final `/roast-ultra` score and all remaining findings.

Never report “done” based only on successful commits. The release candidate must be demonstrated end to end.
