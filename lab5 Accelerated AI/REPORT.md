# Lab 5 — High-Load ML Cybersecurity Testbed — Experiment Report

> **Break it, see it, fix it, prove it.** I overloaded an AI-assisted SOC detection pipeline with Locust, watched it fail inside the observability stack (ClickStack), then repaired it one configuration change at a time and proved each fix with measurements. All evidence below comes from my own runs; the raw data for every table is in `exports/lab5_comparison.csv`.

## 1. Environment

| Item | Value |
|---|---|
| OS | Windows 11 Pro |
| CPU | 12th Gen Intel Core i7-12700F — 12 cores / 20 threads |
| RAM | 32 GB |
| Tooling | uv 0.13.16, Docker Desktop (WSL2): `lab5-redpanda` + `lab5-clickstack` |
| Model | IsolationForest trained locally — Test F1 = 1.0000 (P = 1.0000, R = 1.0000); Treeline export verified against sklearn, max_abs_diff = 2.98e-09 |
| Course SLA (all runs) | p95 end-to-end latency ≤ 1,000 ms **and** peak consumer lag ≤ 500 events |

**Offline CPU benchmark on this machine** (from `uv run lab5-train`, median): `sklearn-single` (batch 1) 41.7 EPS · `sklearn-batch` (64) 6,655 EPS · `treelite 1T` (64) 30,702.8 EPS · `treelite auto` (64) 71,532.4 EPS. A high offline F1 says nothing about timely detection under load — the rest of this report is about the second part.

**Run-ID honesty note:** `exp5_dynbatch_v3` aggregates two identical-configuration executions (66,680 events) because the test was started twice under the same Run Id and ClickHouse aggregates matching IDs; every Stage-5 repetition I observed was stable (p95 191–208 ms, always PASS). A misconfigured attempt (`exp5_dynbatch_v2`, run on the 1-partition topic with produce-batch 1) was excluded from the final CSV and is referenced only as evidence for Question 6.

## 2. Tools warm-up (Part 1 answers)

**1.1 — Streamlit offline benchmark.** `sklearn-single` (batch 1) processes **41.7 EPS**; `treelite (1T)` (batch 64) processes **30,702.8 EPS** — a ~736× gap. Decomposing it: batching alone takes sklearn to 6,655 EPS (batch 64), and compilation multiplies that by ~4.6×. Most of the "AI is slow" problem is really a batching problem.

**1.2 — Locust load.** 5 users ≈ **25 RPS**, HTTP p95 14 ms; 40 users ≈ **200 RPS**, HTTP p95 23 ms; failures 0% at both levels. The end-to-end p95 in ClickStack can be higher because Locust's stopwatch stops the moment Pandaproxy returns `201 Accepted` — at that point the event is only *stored* in the broker. The worker's end-to-end clock also counts the queue wait, feature encoding and inference. Measured on my warm-up run: HTTP p95 23 ms vs E2E p95 48.4 ms — exactly a 2× gap for a healthy pipeline; under overload the gap explodes (Stage 0).

**1.3 — ClickStack dashboard.** Highest worker utilization during the warm-up: **Busy ≈ 2.4% steady, CPU spikes to 7.1%**. Produced and processed lines tracked each other; queue depth stayed near zero (bumps 6–40 events).

**1.4 — SIEM alert log.** Picked alert: host **`win-01`**, user **`user_005`**, MITRE technique **`T1110:BruteForce`**, anomaly score **`0.02893`** (in this pipeline higher = more anomalous; 0 is the decision boundary, so this is a low-confidence but genuine signal), `lab5.label = attack` → **true positive**, `lab5.late = false` (detected in under 1 s).

**1.5 — Trace waterfall.** Worker span `worker.process_batch`: batch of **25 events**, `lab5.max_queue_wait_ms` = **27.14**, inference **2.174 ms** + preprocessing 0.116 ms for the whole batch (≈ **0.087 ms/event**); 7 of the 25 events were attacks. Practical observation on trace sampling: at a 0.10 sample rate most traced POSTs end at the producer, because the worker continues only **one trace per batch** (the first traced event it finds); searching `ServiceName:"lab5-ai-worker"` is the reliable way to find full waterfalls.

**1.6 — Streamlit run comparison.** `warmup` SLA status: **PASS**, decided by **p95 E2E = 48.37 ms** against the 1,000 ms limit (peak lag 45 against the 500-event limit). Produced 286,700 / scored 286,720; precision 100%, recall 99.5% on scored events. Detection quality was never the problem in this lab — delivery time was.

## 3. Reference experiments (Part 2)

All runs use the course defaults: 5 requests/s per user, 30% compromised users, trace sample rate 0.10, drain window 15 s. Source: `exports/lab5_comparison.csv`.

| run_id | The one change per stage | SLA | produced/scored | peak EPS | max lag | max util % | mean queue wait | mean inf /event | p95 E2E |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| `exp0_baseline` | naive start: sklearn-single, batch 1, 1 worker, burst | ❌ FAIL | 3,790 / 1,920 (51%) | 35 | 2,504 | 99.4 | 17,853 ms | 28.04 ms | **41,651 ms** |
| `exp1_batch` | → sklearn-batch, batch 64 | ✅ PASS | 3,791 / 3,791 (100%) | 203 | 35 | 14.4 | 31.9 ms | 4.47 ms | 89.8 ms |
| `exp2_treelite` | → treelite (compiled C++), batch 64 | ✅ PASS | 3,791 / 3,794 (100%) | 205 | 28 | **2.4** | 31.7 ms | 0.17 ms | 49.2 ms |
| `exp3_one_worker` | attack_surge, 4p topic, 5 events/post, treelite bsz 16, **enrich 2 ms**, 1 worker | ❌ FAIL | 33,350 / 21,634 (65%) | 448 | 16,506 | 95.1 | 12,759 ms | 0.07 ms | **28,530 ms** |
| `exp4_scaled` | → workers 1 → 4 | ✅ PASS | 33,350 / 33,350 (100%) | 1,014 | 130 | 55.6 | 51.0 ms | 0.11 ms | 159.5 ms |
| `exp5_dynbatch_v3` | → engine `remote`: shared dynamic-batching server | ✅ PASS | 66,680 / 66,680 (100%) | 1,016 | 174 | 71.9 | 57.6 ms | 3.18 ms | 203.4 ms |

### Stage 0 — naive baseline (FAIL)

One worker scoring one event per Python call (24.93 ms/event measured live, matching the 23.7 ms offline median) against a 40-user burst (~200 EPS arriving vs ~35 EPS capacity). The queue exploded to 2,504 events, p95 E2E reached **59.7 s on the live chart (41.65 s in the CSV)**, and the drain window timed out with a backlog. Utilization pinned at 99.4%. Locust, meanwhile, reported **0% HTTP failures with 26 ms p95** — the async blind spot in its purest form. Security impact: only **604 of ~1,137 injected attacks were ever scored (53%)** in the run window.

![Stage 0 — the overloaded SOC dashboard](report_assets/clickstack_dashboard.png)

### Stage 1 — micro-batching (PASS)

One change: the same model now scores up to 64 events per vectorized call. Everything the burst produced was scored (3,791/3,791), lag collapsed to 35, utilization fell from 99.4% to 14.4%, p95 fell 464× to 89.8 ms. Same model, same worker, same CPU — batching alone.

### Stage 2 — compiled model (PASS)

One change: the same trees execute in C++ via Treeline. Latency improved further (p95 49.2 ms), but the striking effect was **utilization: 14.4% → 2.4%** with inference at 0.17 ms/event live. The gain is not speed for its own sake — it is **spare capacity**, which is exactly what the next stages spend.

### Stage 3 — a new bottleneck: one worker with a per-event dependency (FAIL)

The model is now fast, so a realistic cost was added: a **2 ms threat-intelligence lookup per event** (`enrich_ms=2`, a wait, not CPU work), under the heavier `attack_surge` (40 users × 30 s × 5 events/post ≈ 1,000 EPS on the 4-partition topic). One worker can never exceed ~500 EPS no matter how fast the model is. Result: lag 16,506, mean queue wait 12.76 s, p95 28.5 s, 35% of events unscored at drain timeout. The tell-tale signature: **Busy 95% while CPU was only 8.6%** — the worker was "fully occupied" waiting on an external service, not computing. Inference per event was 0.07 ms; the queue, not the model, was the bottleneck.

### Stage 4 — horizontal scaling (PASS)

One change: 4 workers on the 4-partition topic. Everything was scored (33,350/33,350), lag fell to 130, p95 to 159.5 ms. Theory check that came out beautifully: 1,000 EPS ÷ 4 workers = 250 EPS each; each worker is capped at ~500 EPS by the enrich wait → predicted busy ≈ 50%; measured **55.6%**. Note the unequal per-worker totals (11,033 / 7,754 / 7,742 / 6,821): events are keyed by host, so partitions carry unequal shares — real-world partition skew, visible in my own data.

### Stage 5 — shared model server with dynamic batching (PASS, but taxed)

One change vs Stage 4: workers no longer load the model; they POST features to a shared server (port 8095) that coalesces concurrent requests into one batch (max 64 rows / max 15 ms wait) — the mini-Triton pattern. The server's own counters (sampled mid-peak from one server instance) prove merging worked: **1,549 requests coalesced into 1,167 batches, avg 15.6 rows per dynamic batch**. But every event now paid the HTTP hop plus the batching-window wait: mean inference per event rose **0.11 → 3.18 ms (~29×)**, p95 159.5 → 203.4 ms (+27%), lag 130 → 174. `peak_health` reported `OVERLOADED` on one 4-second window even though the course SLA passed — the internal health heuristic is stricter than the SLA, a useful reminder that they measure different things.

![Stage 5 — 3-service trace waterfall: producer → AI worker → inference server](report_assets/trace_waterfall.png)

**The arc in one sentence:** one configuration line at a time, detection went from **59 seconds of blindness to 49 ms** on the burst profile, and from **28.5 seconds to 159.5 ms** on the heavy surge — and the "fancy" shared-server architecture cost 27% more latency than the boring in-process one.

## 4. Own experiment (Part 3)

> **Question:** how many workers does the `attack_surge` (≈1,000 EPS peak with a 2 ms/event threat-intel wait) actually need to keep the SLA?
>
> **Hypothesis (with a reason):** one worker caps at ~500 EPS because of the 2 ms lookup per event (measured in `exp3_one_worker`: lag 16,506 at 65% scored). The surge peaks at ~1,000 EPS, so **2 workers (1,000 EPS) should sit exactly at the knife's edge**, and **3 workers (1,500 EPS) should pass comfortably**.
>
> **Load (identical for both sides):** `attack_surge` · `secops.raw.4p` · produce batch 5 · treelite · batch size 16 · enrich 2 ms · 4 reference stages' defaults; each configuration repeated twice with fresh Run Ids.
>
> **Before (from Part 2):** 1 worker → FAIL (lag 16,506, p95 28,530 ms, 65% scored); 4 workers → PASS (lag 130, p95 159.5 ms, util 55.6% ≈ theory's 50%).
>
> **Change:** workers 2 → 3 (2 runs each).

| run_id | workers | busiest worker's share | produced/scored | max lag | max util % | p95 E2E | SLA |
|---|---|---|---|---:|---:|---:|---|
| `custom_w2_1` | 2 | 56% | 33,325 / 33,325 | 3,745 | 96.4 | 8,929 ms | ❌ FAIL |
| `custom_w2_2` | 2 | 57% | 33,330 / 33,330 | 3,457 | 96.0 | 8,113 ms | ❌ FAIL |
| `custom_w3_1` | 3 | 57% | 33,330 / 33,340 | 3,444 | 64.9 | 8,353 ms | ❌ FAIL |
| `custom_w3_2` | 3 | 56% | 33,330 / 33,350 | 3,374 | 65.5 | 8,040 ms | ❌ FAIL |

![My experiment — 2 workers drowning at the knife's edge](report_assets/custom_experiment.png)

> **Conclusion: hypothesis partially REJECTED — and the reason is more interesting than the prediction.** The naive arithmetic ("3 × 500 EPS = 1,500 > 1,000 → pass") fails because **workers do not share a pool; each owns whole Kafka partitions.** With 4 partitions and 3 workers, the assignor forces one worker to own **two** partitions (~500 EPS at peak) — exactly its enrich-limited cap — so that lane saturates and drags the whole run to FAIL. With 2 workers each owns two lanes and both drown. Supporting evidence: the busiest worker always carried ~57% of all events regardless of worker count (2 or 3); `w2` ≈ `w3` within noise (both bottlenecked by the same two-lane owner: lag 3,374–3,745, p95 8,040–8,929 ms); and the verdict brackets cleanly with 1 worker (lag 16,506) and 4 workers (lag 130). **The measured answer to the question is 4 workers** — not because total capacity demands it, but because partition ownership does. Reproducibility: two runs per configuration, peaks within ~15%.

## 5. Answers to the analysis questions

**1. Async blind spot.** In `exp0_baseline`, Locust reported 0% failures and HTTP p95 = 26 ms for all 3,790 requests, while the detection side recorded p95 E2E of 41.65 s, a peak lag of 2,504 and only 1,920 of 3,790 events scored (51%). Ingestion succeeds while detection falls behind because the architecture is deliberately asynchronous: Pandaproxy's `201 Accepted` means "stored in the broker", not "analyzed", and Redpanda's buffer absorbs the difference. The producer's clock and the consumer's clock are two different stopwatches, and no HTTP error is ever raised when the consumer drowns — the failure is only visible in queue depth and E2E latency. Security translation: during that burst, ~533 injected attacks produced no verdict in the window; a real SOC would have been blind for the duration of the backlog.

**2. Little's Law.** Taking a stable stretch of the warm-up at 40 users: scored EPS ≈ 209, queue depth hovering around 10–25 events → estimated mean queue delay L/λ ≈ 10–25 / 209 ≈ **50–120 ms**, versus the measured `mean_queue_wait_ms` = 24.77 — the same order of magnitude, with the estimate overshooting because the lag readings were brief transient bumps (the queue drained between polls) rather than steady-state inventory; Little's Law is only exact in steady state. Dividing **peak** lag by **average** throughput is a poor p95 estimator for two further reasons: (a) it produces a *mean* delay, not a 95th percentile; (b) bursts are non-stationary — lag peaks at the end of the ramp while the average throughput dilutes the peak with ramp-up and tail phases. Concretely in `exp0_baseline`: 2,504 / 32.2 EPS "predicts" ~78 s, while the actual p95 was 41.65 s — a ~2× overestimate.

**3. Batching vs compilation.** Which reduced `mean_inference_ms` more? From the offline benchmark, per event: `exp0 → exp1` (single → batched) took inference from 23.98 ms to 0.150 ms — a **160× reduction**; `exp1 → exp2` (sklearn → treelite) took it from 0.1503 to 0.0326 ms — a further **4.6×**. **Batching reduced inference time the most;** compilation's live win showed up elsewhere: utilization 14.4% → 2.4% and p95 89.8 → 49.2 ms. (The streaming CSV means 28.04 → 4.47 → 0.17 ms/event mix in small ramp-phase batches, which is why the offline per-event comparison is the cleaner isolation of the two effects.)

**4. Amdahl's Law.** `treelite (auto)` at batch 64, offline: preprocessing 0.20 ms + inference 0.69 ms ≈ 0.89 ms per batch → **preprocessing is ≈ 22% of the batch**. If inference took zero time the batch could get at most 0.89/0.20 ≈ **4.4× faster** (Amdahl: the 22% non-inference share caps the speedup at ~1/0.22). The bottleneck in `exp3_one_worker` is not the model at all: per event, service time ≈ 0.07 ms inference + 2.03 ms enrich ≈ 2.1 ms, so inference is ~3% of service time — a 100× faster model would buy ~3% capacity and leave the 12.76 s queue waits untouched. The fix that worked (Stage 4) added parallel consumers, not FLOPS.

**5. Model server.** `mean_inference_ms` rose from 0.11 (Stage 4, in-process) to 3.18 ms per event (Stage 5, remote) — **~29×** — because each event now pays an HTTP round-trip, the ≤15 ms dynamic-batching accumulation window, and server-side scoring; p95 rose 159.5 → 203.4 ms (+27%) and lag 130 → 174. The server itself worked exactly as designed (1,549 requests coalesced into 1,167 batches, avg 15.6 rows). A separate model server is still the right choice when the model is large or GPU-bound (one copy serving many consumers), when consumers and model must be upgraded independently, or when merging requests *across* clients is the only way to keep an expensive accelerator saturated. For a tiny CPU forest, the hop costs more than it buys.

**6. Partitions and threads.** With `--workers 4` on `secops.raw.1p` there is only one partition, so only one consumer can hold it: three workers idle, and total capacity stays that of a single worker (~500 EPS with the enrich wait). I accidentally verified this live: a misconfigured Stage-5 attempt ran the remote engine on the 1-partition topic, and its `/health` counters showed `total_requests == total_batches` (277 = 277) — with only one worker ever calling the server, no two requests could collide inside the 15 ms window, so no dynamic merging was possible; `max_util_pct` ≈ 18.7 ≈ one busy worker (75%) averaged over four. My custom experiment is the mirror image: 3 workers on 4 partitions forced one worker to own two partitions and drown. `--threads 1` with several workers: the parallelism comes from processes owning partitions, and extra Treelite threads per worker would oversubscribe the same CPU cores — in `exp3` the worker was 95% busy on 8.6% CPU, proving the constraint is waiting, not compute, so more threads would add contention without adding capacity.

**7. My experiment — surprise and the 10× question.** The biggest surprise was that **capacity is not additive**: "3 workers × 500 EPS = 1,500 EPS" was false comfort, because one worker inherited two partitions (~500 EPS at peak = exactly its enrich cap) and dragged the whole run to FAIL at only ~65% aggregate utilization. Lesson: in a partitioned pipeline, *who owns which lane* sets the ceiling, not the sum of the workers. If traffic grew 10× (≈10,000 EPS), I would first add **partitions and workers together** so that no single lane exceeds each worker's enrich-limited cap (~500 EPS → at least ~20–25 partitions with a worker per lane), and second — more importantly — attack the serial 2 ms threat-intel wait itself (async or per-batch lookups, caching), because at that scale the dependency wait dominates everything while inference (0.07–0.17 ms/event) is nowhere near the limit. The model was never the bottleneck; the queue and the dependency were.

---

## Security impact of overload (summary)

Across every run, the model's precision on scored events was **100%** with recall **98.8–99.5%** — the detector itself was essentially perfect. What overload destroyed was **coverage and timeliness**: `exp0_baseline` scored only 53% of injected attacks and `exp3_one_worker` only 66% within their windows, and their p95 detection delays were 41.7 s and 28.5 s respectively. Events still sitting in the queue have no model verdict at all; queue depth converts directly into detection blind time — free time for an attacker. The tuned pipeline (Stages 4–5) scored 100% of events with p95 under 210 ms: **timeliness is part of security, not an afterthought.**

---
