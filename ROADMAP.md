# KidSpark — Detailed Execution Roadmap
> **Version:** 1.0 — 1 April 2026  
> **Constraint:** Developed alongside a full-time integration engineer role at Euronext  
> **Total horizon:** 12 months (April 2026 → March 2027)  
> **YouTube channel:** «KidSpark Dev Log» — weekly progress videos

---

## Table of Contents

1. [Time & Energy Reality Check](#1-time--energy-reality-check)
2. [Phase Structure Overview](#2-phase-structure-overview)
3. [Phase 0 — Foundation (Weeks 1–4, April 2026)](#3-phase-0--foundation-weeks-14-april-2026)
4. [Phase 1 — Voice MVP (Weeks 5–16, May–July 2026)](#4-phase-1--voice-mvp-weeks-516-mayjuly-2026)
5. [Phase 2 — Enriched Experience (Weeks 17–28, Aug–Oct 2026)](#5-phase-2--enriched-experience-weeks-1728-augoct-2026)
6. [Phase 3 — Full Platform (Weeks 29–40, Nov 2026–Jan 2027)](#6-phase-3--full-platform-weeks-2940-nov-2026jan-2027)
7. [Phase 4 — Polish & Ship (Weeks 41–48, Feb–Mar 2027)](#7-phase-4--polish--ship-weeks-4148-febmar-2027)
8. [YouTube Channel Strategy](#8-youtube-channel-strategy)
9. [Weekly KPI Dashboard Template](#9-weekly-kpi-dashboard-template)
10. [Risk Register](#10-risk-register)
11. [Tooling & Workflow Decisions](#11-tooling--workflow-decisions)

---

## 1. Time & Energy Reality Check

Working at Euronext as an integration team member means:

| Block | Available time |
|---|---|
| Weekday mornings (before work) | 1 h/day × 5 = **5 h/week** |
| Weekday evenings (after work) | 1–1.5 h/day × 4 = **4–6 h/week** |
| Saturday | **4–5 h** |
| Sunday (reserved: rest, family, errands) | 0–1 h buffer only |
| **Total sustainable** | **~14–16 h / week** |

### Rules to protect this budget

1. **No scope creep mid-phase.** A feature not planned in a phase goes on the backlog.
2. **Euronext incidents take priority.** On-call weeks → cut personal dev to 6 h, pick it up the following week.
3. **YouTube is a discipline tool, not a burden.** Videos are recorded while working, not extra time — screen-record + narrate as you code.
4. **Each week has one primary deliverable.** Avoid splitting focus across three half-finished things.

---

## 2. Phase Structure Overview

```
APRIL 2026     MAY─JUL 2026      AUG─OCT 2026      NOV─JAN 2027     FEB─MAR 2027
│              │                  │                  │                │
▼              ▼                  ▼                  ▼                ▼
Phase 0        Phase 1            Phase 2            Phase 3          Phase 4
Foundation     Voice MVP          Enriched           Full Platform    Polish & Ship
4 weeks        12 weeks           12 weeks           12 weeks         8 weeks
│              │                  │                  │                │
└── Dev env    └── ASR ✓          └── Vision/Emotion └── Touch        └── Perf tuning
    CI/CD          LLM core           3D scenes          Parent dash      Beta users
    Riva up        TTS                Mini-games         Multilingual     YouTube finale
    YouTube #1     Mascot MVP         Curriculum         OTA updates      v1.0 tag
                   YouTube #2–13      YouTube #14–25     YouTube #26–37   YouTube #38–48
```

### Cumulative KPI targets at end of each phase

| Phase | End date | Primary KPI |
|---|---|---|
| Phase 0 | 30 Apr 2026 | Full dev stack boots, ASR transcribes voice, YouTube ch. live |
| Phase 1 | 31 Jul 2026 | Complete voice conversation loop < 1 s latency, mascot visible |
| Phase 2 | 31 Oct 2026 | 3D scenes + mini-games + emotion adaptation working |
| Phase 3 | 31 Jan 2027 | Parent dashboard, FR+EN+AR, 6 learning modules |
| Phase 4 | 31 Mar 2027 | 3 real children tested, v1.0 released, 500+ YouTube subscribers |

---

## 3. Phase 0 — Foundation (Weeks 1–4, April 2026)

**Goal:** Reproducible dev environment, all services booting, YouTube channel live.

### Week 1 (Apr 1–6) — Dev infrastructure

| Task | Est. time | Done? |
|---|---|---|
| Fix `setup_riva.sh` → tegra NGC download path | 2 h | ✅ done |
| Fix `start_riva.sh` image tag | 15 min | ✅ done |
| Run `setup_riva.sh` end-to-end, confirm models in `~/riva_model_repo/models` | 1 h | ☐ |
| Run `start_riva.sh`, verify gRPC health at `:50051` | 30 min | ☐ |
| Smoke-test ASR: `python gstreamer.py` + `python speech_recognizer.py` | 1 h | ☐ |
| Create GitHub repo `kidspark` with MIT licence, `README.md`, `.gitignore` | 1 h | ☐ |
| Set up GitHub Actions CI: lint (ruff), shellcheck on bash scripts | 2 h | ☐ |

**Week 1 KPIs:**
- [ ] `setup_riva.sh` exits 0 without errors
- [ ] `speech_recognizer.py` prints a French transcription of a test phrase
- [ ] GitHub repo public with first commit

---

### Week 2 (Apr 7–13) — LLM baseline

| Task | Est. time |
|---|---|
| Install `llama.cpp` with CUDA backend on Orin | 2 h |
| Download Phi-3 Mini Q4_K_M (GGUF) | 1 h |
| Write `src/brain/llm_client.py`: `generate(prompt) → str` with streaming | 3 h |
| Benchmark: tokens/sec, first-token latency, VRAM at rest vs loaded | 1 h |
| Write unit test: `test_llm_client.py` (mocked output check) | 1 h |

**Week 2 KPIs:**
- [ ] LLM generates a child-appropriate answer in < 600 ms first token
- [ ] VRAM usage ≤ 3 GB with model loaded
- [ ] Unit test passes in CI

---

### Week 3 (Apr 14–20) — TTS baseline

| Task | Est. time |
|---|---|
| Install Piper TTS + French voice model | 1.5 h |
| Write `src/rendering/tts/tts_client.py`: `synthesize(text) → wav bytes` | 2 h |
| Measure TTS latency for a 10-word sentence | 30 min |
| Wire ASR → LLM → TTS in a single `pipeline_test.py` CLI script | 2 h |
| Record latency: full loop from speech end to audio start | 30 min |

**Week 3 KPIs:**
- [ ] End-to-end pipeline (voice-in → voice-out) works in CLI
- [ ] Total loop latency ≤ 1 500 ms (stretch: ≤ 1 000 ms)
- [ ] TTS audio is intelligible in French

---

### Week 4 (Apr 21–30) — YouTube launch + architecture doc review

| Task | Est. time |
|---|---|
| Create YouTube channel «KidSpark Dev Log», banner, description | 2 h |
| Record **Episode 1**: "What is KidSpark? Architecture walkthrough" (10–15 min) | 2 h |
| Edit + upload Ep 1, write description with links to GitHub | 1 h |
| Update `README.md` with Phase 0 results and performance numbers | 1 h |
| Tag `v0.1.0-foundation` in git | 15 min |

**Week 4 KPIs:**
- [ ] YouTube channel live, Ep 1 uploaded
- [ ] ≥ 50 views in first week (organic, no paid promotion)
- [ ] Git tag `v0.1.0-foundation` pushed

---

### Phase 0 Exit Gate

All of the following must be true before moving to Phase 1:

- [ ] ASR → LLM → TTS pipeline functional from CLI
- [ ] Latency measured and documented
- [ ] GitHub repo live with CI green
- [ ] YouTube Ep 1 published

---

## 4. Phase 1 — Voice MVP (Weeks 5–16, May–July 2026)

**Goal:** A child can have a real guided conversation with KidSpark in French. No 3D yet — voice + mascot image only.

### Weeks 5–6 — Dialogue Manager v1

| Task | Est. time |
|---|---|
| Design state machine: `GREETING → ASSESS → TEACH → QUIZ → REWARD` | 2 h |
| Implement `src/brain/dialogue_manager.py` with state transitions | 4 h |
| Write prompt templates per state (child age 5–7 target) | 3 h |
| Write `src/brain/learner_profile.py`: load/save JSON profile | 2 h |
| Integration test: 3-turn conversation loop | 1 h |

**KPIs (end of W6):**
- [ ] State machine transitions correctly on correct/wrong answer
- [ ] Child profile loads and level field is updated after a session
- [ ] 3-turn conversation logged to stdout, no crashes

---

### Weeks 7–8 — Mascot MVP (static image + lipsync stub)

| Task | Est. time |
|---|---|
| Choose mascot design: draw or use CC0 robot character | 2 h |
| Set up Pygame window (1080p) with mascot sprite + speech bubble | 3 h |
| Integrate TTS: play audio while showing "talking" frame | 2 h |
| Basic lipsync: alternate mouth-open/closed at syllable rate | 2 h |
| Test: mascot speaks a greeting with animation | 1 h |

**KPIs (end of W8):**
- [ ] Mascot visible at bottom-right of a 1080p window
- [ ] Lipsync plays during TTS output
- [ ] No dropped frames (60 fps measured with `pygame.time.Clock`)

---

### Weeks 9–10 — Curriculum Engine v1 (Math + Language)

| Task | Est. time |
|---|---|
| Define YAML curriculum graph: 5 Math nodes + 5 Language nodes | 2 h |
| Implement `src/brain/curriculum_manager.py`: traverse DAG, pick next node | 3 h |
| Generate lesson prompt templates for each node | 3 h |
| Wire Dialogue Manager → Curriculum Manager: advance on correct streak | 2 h |
| End-to-end test: full lesson (greeting → 3 questions → reward) | 1 h |

**KPIs (end of W10):**
- [ ] System can deliver a complete 3-question math lesson without human intervention
- [ ] Correct answers advance the learner level; wrong answers trigger re-teach
- [ ] Lesson content is age-appropriate (manual review)

---

### Weeks 11–12 — Full Integration & Stability

| Task | Est. time |
|---|---|
| Replace CLI pipeline with async event loop (`asyncio`) | 3 h |
| Add ZMQ pub/sub: ASR → brain, brain → TTS/mascot | 3 h |
| Systemd service: `kidspark-brain.service` | 1 h |
| Run 30-minute soak test: no memory leak, no crash | 1 h |
| Fix top 3 bugs found in soak test | 2 h |

**KPIs (end of W12):**
- [ ] System runs 30 min unattended without crash or memory growth > 200 MB
- [ ] ZMQ latency ASR→brain < 5 ms (measured)
- [ ] Systemd service restarts cleanly after `systemctl restart kidspark-brain`

---

### Weeks 13–14 — Voice latency optimization

| Task | Est. time |
|---|---|
| Profile the full pipeline: identify top bottleneck | 1 h |
| If LLM: try `n_threads` tuning, batch size, GPU layers | 2 h |
| If ASR: try smaller Whisper variant or Riva streaming instead of batch | 2 h |
| If TTS: pre-generate common phrases (greetings, praise) | 1 h |
| Re-measure end-to-end latency | 1 h |

**KPIs (end of W14):**
- [ ] End-to-end latency (speech end → audio start) ≤ **800 ms** (p50)
- [ ] ≤ **1 200 ms** p95
- [ ] Profiling data committed as `docs/latency_report_w14.md`

---

### Weeks 15–16 — Phase 1 review, demo video, user test

| Task | Est. time |
|---|---|
| Conduct first real-child test with one volunteer (age 5–8, parent present) | 2 h |
| Write `docs/user_test_1.md`: observations, bugs, improvements | 1 h |
| Record **Ep 9**: "First real child test — what worked, what didn't" | 2 h |
| Tag `v0.2.0-voice-mvp` | 15 min |

**KPIs (end of W16 / Phase 1 exit gate):**
- [ ] ≥ 1 real child completes a full 5-minute session
- [ ] Child responds to at least 3 questions in a single session
- [ ] ≥ 200 YouTube subscribers
- [ ] Git tag `v0.2.0-voice-mvp`

---

### Phase 1 YouTube schedule (one video/week)

| Ep | Week | Topic |
|---|---|---|
| 2 | W5 | "Building the Dialogue Manager state machine" |
| 3 | W6 | "Learner profiles — tracking a child's progress in JSON" |
| 4 | W7 | "Designing the KidSpark mascot" |
| 5 | W8 | "Adding lipsync to the mascot in Pygame" |
| 6 | W9 | "Curriculum graph — how the AI decides what to teach next" |
| 7 | W10 | "First full math lesson end-to-end" |
| 8 | W11 | "Making it robust: async, ZMQ, systemd" |
| 9 | W12 | "30-minute soak test — what broke and how I fixed it" |
| 10 | W13 | "Profiling the voice pipeline — where is the latency?" |
| 11 | W14 | "Breaking the 800 ms barrier" |
| 12 | W15 | "Preparing the first real child demo" |
| 13 | W16 | "First real child test — honest results 🎉" |

---

## 5. Phase 2 — Enriched Experience (Weeks 17–28, Aug–Oct 2026)

**Goal:** 3D interactive scenes, mini-games, emotion-based adaptation, 4 additional subjects.

### Weeks 17–18 — Vision perception (face + emotion)

| Task | Est. time |
|---|---|
| Compile YOLOv8-face → TensorRT engine for DLA on Orin | 3 h |
| Write `src/perception/vision/face_detector.py`: bounding box + presence | 2 h |
| Compile MobileNetV3 emotion model → TensorRT | 2 h |
| Write `src/perception/vision/emotion_recognizer.py`: 5-class emotion | 2 h |
| Publish emotion score via ZMQ to Dialogue Manager | 1 h |

**KPIs (end of W18):**
- [ ] Face detection at ≥ 25 fps on DLA (measured with `nvpmodel` monitor)
- [ ] Emotion classification on 10-image test set: ≥ 70% accuracy (bored/engaged/confused)
- [ ] DLA usage ≥ 50% (not falling back to GPU)

---

### Weeks 19–20 — Adaptive modality switching

| Task | Est. time |
|---|---|
| Implement `AdaptiveSelector` in `src/brain/adaptive_engine.py` | 3 h |
| Hook emotion score: bored → switch modality, confused → lower difficulty | 2 h |
| Unit tests: 5 scenarios (bored after 3 correct, confused twice, etc.) | 2 h |
| Integration test: live emotion changes modality mid-lesson | 1 h |

**KPIs (end of W20):**
- [ ] System switches modality within 2 turns when emotion = bored (3 consecutive reads)
- [ ] Difficulty drops correctly after 2 consecutive wrong answers
- [ ] All 5 unit test scenarios pass in CI

---

### Weeks 21–23 — Godot 4 scene engine

| Task | Est. time |
|---|---|
| Install Godot 4 headless on Orin (GLES3 backend) | 1 h |
| Create `scenes/math/counting/` scene: 3D apples, tap to count | 6 h |
| Write `src/rendering/scene_router.py`: launch/close Godot subprocess, send IPC commands | 3 h |
| IPC protocol (ZMQ/WebSocket): brain→Godot: spawn N apples; Godot→brain: answer tapped | 2 h |
| Performance test: Godot at 60 fps while LLM runs inference simultaneously | 1 h |

**KPIs (end of W23):**
- [ ] 3D counting scene renders at ≥ 55 fps during LLM inference
- [ ] Brain successfully receives correct tap answer from Godot
- [ ] Total GPU VRAM ≤ 6 GB with Godot + LLM simultaneously

---

### Weeks 24–25 — Mini-game engine (Math quiz game)

| Task | Est. time |
|---|---|
| Build Godot mini-game: addition quiz with timer and stars | 4 h |
| Wire mini-game result → `curriculum_manager.py` (level update) | 2 h |
| Add sound effects on correct/wrong answer | 1 h |
| Playtest with an adult acting as a child | 1 h |

**KPIs (end of W25):**
- [ ] Mini-game completes a full round (5 questions) without crash
- [ ] Stars awarded and persisted in learner profile
- [ ] Sound plays within 50 ms of correct answer event

---

### Weeks 26–28 — 4 additional subjects + Phase 2 review

| Task | Est. time |
|---|---|
| Create curriculum YAML + prompt templates for: Science, World, Creativity, Music (2 nodes each) | 4 h |
| Add one visual asset per subject (Godot scene or Pygame screen) | 4 h |
| Second real-child test (different child, age 7) | 2 h |
| Write `docs/user_test_2.md` | 1 h |
| Record **Ep 25**: "Phase 2 recap — emotion AI, 3D scenes, 6 subjects" | 2 h |
| Tag `v0.3.0-enriched` | 15 min |

**KPIs (end of W28 / Phase 2 exit gate):**
- [ ] ≥ 6 subjects available with at least 3 lesson nodes each
- [ ] Emotion-based switching demonstrated live (video proof)
- [ ] ≥ 2 real children have each completed a full 10-minute session
- [ ] ≥ 400 YouTube subscribers
- [ ] Git tag `v0.3.0-enriched`

---

### Phase 2 YouTube schedule

| Ep | Week | Topic |
|---|---|---|
| 14 | W17 | "Adding eyes to KidSpark — face and emotion detection" |
| 15 | W18 | "Running YOLOv8 on the DLA accelerator" |
| 16 | W19 | "Adaptive AI: changing teaching style based on emotion" |
| 17 | W20 | "Testing the adaptive engine — bored kid simulation" |
| 18 | W21 | "Integrating Godot 4 as a 3D lesson renderer" |
| 19 | W22 | "Building the 3D counting scene from scratch" |
| 20 | W23 | "Performance test: LLM + 3D at 60fps on Jetson Orin" |
| 21 | W24 | "Building the first mini-game" |
| 22 | W25 | "Sound design for a children's AI — small details matter" |
| 23 | W26 | "Adding Science, World, Creativity and Music modules" |
| 24 | W27 | "Second real child test — a 7-year-old meets KidSpark" |
| 25 | W28 | "Phase 2 retrospective — what I'd do differently" |

---

## 6. Phase 3 — Full Platform (Weeks 29–40, Nov 2026–Jan 2027)

**Goal:** Parent dashboard, multilingual (FR/EN/AR), touchscreen, OTA content, Drawing Pad.

### Weeks 29–31 — Parent dashboard (local web UI)

| Task | Est. time |
|---|---|
| Build FastAPI backend: `/api/profile`, `/api/sessions`, `/api/settings` | 4 h |
| Build React (or simple HTML/CSS) frontend: progress charts, session history | 5 h |
| PIN-protected settings: session time limit, subject enable/disable | 2 h |
| Serve on LAN (port 8080), accessible from phone/tablet on same WiFi | 1 h |

**KPIs (end of W31):**
- [ ] Dashboard shows last 5 sessions with subject, duration, score
- [ ] Parent can set daily session limit via UI
- [ ] UI loads in < 2 s on a mobile browser over LAN WiFi

---

### Weeks 32–34 — Multilingual support (EN + AR)

| Task | Est. time |
|---|---|
| Add English Piper TTS voice, test latency parity | 1 h |
| Add Arabic TTS voice (XTTS-v2 or Piper if available) | 2 h |
| Translate 10 core prompt templates to EN + AR | 3 h |
| Add language selector to parent dashboard | 1 h |
| Test AR right-to-left text rendering in speech bubble | 1 h |
| Integration test: switch language mid-account, verify profile updates | 1 h |

**KPIs (end of W34):**
- [ ] Complete voice session (greeting → lesson → reward) in English: works
- [ ] Same in Arabic: works (even if 1–2 prompts have rough phrasing — note in backlog)
- [ ] TTS latency for EN/AR ≤ 150 ms per sentence

---

### Weeks 35–37 — Drawing Pad + Touchscreen

| Task | Est. time |
|---|---|
| Implement Drawing Pad in Pygame: canvas, color picker, save PNG | 4 h |
| Add letter-tracing mode: show letter outline, child traces it | 3 h |
| Wire tracing score to learner profile (Language module) | 2 h |
| Test with USB touchscreen overlay (or mouse as proxy) | 1 h |

**KPIs (end of W37):**
- [ ] Child can draw freely and save image to disk
- [ ] Letter tracing detects ≥ 80% overlap → "correct" event fires
- [ ] Drawing Pad accessible from Language module curriculum node

---

### Weeks 38–40 — OTA content + Phase 3 review

| Task | Est. time |
|---|---|
| Implement content updater: pulls new YAML curriculum bundles from a LAN server | 3 h |
| Write `docs/curriculum_bundle_format.md` (spec for custom content) | 1 h |
| Third real-child test session (age 4 — youngest target) | 2 h |
| Record **Ep 37**: "Phase 3 done — parents love the dashboard" | 2 h |
| Tag `v0.4.0-full-platform` | 15 min |

**KPIs (end of W40 / Phase 3 exit gate):**
- [ ] ≥ 3 real children tested across age range 4–8
- [ ] Parent dashboard used by at least 1 parent independently (no assistance)
- [ ] At least FR and EN fully functional; AR acceptable (documented limitations)
- [ ] ≥ 500 YouTube subscribers
- [ ] Git tag `v0.4.0-full-platform`

---

### Phase 3 YouTube schedule

| Ep | Week | Topic |
|---|---|---|
| 26 | W29 | "Building the parent dashboard with FastAPI" |
| 27 | W30 | "Visualizing a child's learning progress in the UI" |
| 28 | W31 | "Parental controls — why this matters for an AI for kids" |
| 29 | W32 | "Adding English support in 3 hours" |
| 30 | W33 | "Arabic TTS on Jetson — challenges and solutions" |
| 31 | W34 | "Multilingual demo — FR, EN, AR" |
| 32 | W35 | "Building the Drawing Pad in Pygame" |
| 33 | W36 | "Letter-tracing AI — how I score a child's drawing" |
| 34 | W37 | "Touchscreen on Jetson Orin — setup and gotchas" |
| 35 | W38 | "OTA curriculum updates — teachable AI" |
| 36 | W39 | "Testing with a 4-year-old — lessons from the youngest user" |
| 37 | W40 | "Phase 3 retrospective — 9 months in" |

---

## 7. Phase 4 — Polish & Ship (Weeks 41–48, Feb–Mar 2027)

**Goal:** Performance tuning, real-world beta (3 families), v1.0 release, YouTube channel wrap-up episode.

### Weeks 41–43 — Performance audit & hardening

| Task | Est. time |
|---|---|
| Full system profiling: GPU/DLA utilization, RAM, latency under load | 2 h |
| Optimize top 3 bottlenecks found | 4 h |
| Memory leak hunt: 2-hour soak test with valgrind/tracemalloc | 2 h |
| Error handling audit: every ZMQ/Docker failure has a recovery path | 2 h |
| Write `docs/performance_report_v1.md` | 1 h |

**KPIs (end of W43):**
- [ ] End-to-end latency p50 ≤ 700 ms, p95 ≤ 1 100 ms (final target)
- [ ] 2-hour soak test: zero crashes, memory growth < 100 MB
- [ ] All critical services restart automatically on failure (systemd + watchdog)

---

### Weeks 44–46 — Beta with 3 families

| Task | Est. time |
|---|---|
| Set up 3 Jetson units for beta (or remote session with 1 unit) | 2 h |
| 3 × 30-minute supervised sessions (different ages: 4, 6, 9) | 4 h |
| Collect feedback form (parent + child drawing feedback) | 1 h |
| Fix top 5 UX issues from beta | 4 h |
| Record **Ep 45**: "Beta test — 3 families, honest feedback" | 2 h |

**KPIs (end of W46):**
- [ ] ≥ 3 children complete a 30-minute session
- [ ] ≥ 2 parents rate the experience ≥ 4/5 on "would use again"
- [ ] ≤ 3 critical bugs remaining after fix pass

---

### Weeks 47–48 — v1.0 release + YouTube finale

| Task | Est. time |
|---|---|
| Final documentation pass: README, install guide, `CONTRIBUTING.md` | 3 h |
| Tag `v1.0.0`, publish GitHub release with changelog | 1 h |
| Record **Ep 48**: "KidSpark v1.0 — 12 months solo, full-time job, what I learned" | 3 h |
| Write Medium post / LinkedIn article: project summary + lessons | 2 h |

**KPIs (end of W48 / Project v1.0):**
- [ ] GitHub `v1.0.0` tag published with release notes
- [ ] ≥ 500 YouTube subscribers (target: 750+)
- [ ] ≥ 48 YouTube videos published
- [ ] Install guide tested on a fresh Jetson by a third party
- [ ] ≥ 20 GitHub stars

---

## 8. YouTube Channel Strategy

### Channel: «KidSpark Dev Log»

**Positioning:** Honest embedded AI dev diary from a solo developer with a day job. No hype, real code, real failures.

**Consistent format (every episode):**

```
[0:00 – 0:30]  "Last week's KPI check — what I committed, what I shipped"
[0:30 – 2:00]  Quick demo: what changed visually
[2:00 – 10:00] Deep-dive: code walkthrough or hardware problem
[10:00 – 12:00] What I'm building next week
[12:00 – end]  "KPI for this week" card on screen
```

**Upload cadence:** Every Sunday, regardless of progress (showing failures is content too).

**Thumbnail formula:** `[WEEK #] + [One-line result] + photo of Jetson/screen`  
Example: *"WEEK 11 · First 800ms voice loop 🎤"*

**SEO keywords to target:**
- `jetson orin embedded AI`
- `AI for kids open source`
- `llama.cpp jetson`
- `NVIDIA Riva ASR tutorial`
- `solo developer project vlog`

**Community tab:** Post weekly KPI cards as images — forces accountability and drives repeat viewers.

### Subscriber KPI milestones

| Milestone | Target date | Trigger action if missed |
|---|---|---|
| 100 subscribers | End Phase 0 (Apr 30) | Post in r/SelfHosted, r/MachineLearning |
| 250 subscribers | End Phase 1 (Jul 31) | Cross-post to r/Jetson, r/LearnProgramming |
| 500 subscribers | End Phase 3 (Jan 31) | LinkedIn article + HackerNews Show HN |
| 750 subscribers | End Phase 4 (Mar 31) | Product Hunt launch |

---

## 9. Weekly KPI Dashboard Template

Every Sunday, fill in this table before recording the YouTube episode:

```markdown
## Week N — KPI Check (DD MMM YYYY)

### Commitments from last week
- [ ] Task 1 — ✅/❌ + note
- [ ] Task 2 — ✅/❌ + note

### Technical KPIs
| Metric                          | Target    | Actual   | Δ vs last week |
|---|---|---|---|
| ASR latency (p50, ms)           | < 300     |          |                |
| LLM first-token latency (ms)    | < 600     |          |                |
| TTS latency (ms)                | < 150     |          |                |
| End-to-end loop latency p50 (ms)| < 800     |          |                |
| End-to-end loop latency p95 (ms)| < 1200    |          |                |
| GPU VRAM used (GB)              | < 6       |          |                |
| RAM used (GB)                   | < 12      |          |                |
| Soak test crash count           | 0         |          |                |
| CI green                        | ✅        |          |                |

### Content KPIs
| Metric                     | Target | Actual |
|---|---|---|
| YouTube views (this video) | > 50   |        |
| Total subscribers          |        |        |
| GitHub stars               |        |        |
| GitHub commits this week   | ≥ 3    |        |

### Commitments for next week
- [ ] Task 1 (est. X h)
- [ ] Task 2 (est. X h)

### Blockers / Notes
-
```

Store one file per week in `docs/weekly_kpis/week_NN.md`.

---

## 10. Risk Register

| Risk | Probability | Impact | Mitigation |
|---|---|---|---|
| Euronext on-call incident eating a full week | High | Medium | Accept: skip one YouTube ep, catch up next week. Never skip 2 in a row. |
| Riva model download fails (NGC key, network) | Medium | High | Already fixed in `setup_riva.sh`. Keep local copy of downloaded `.tar.gz`. |
| CUDA 11.4 blocks servicemaker RMIR conversion | High (known) | Low | Already mitigated: use pre-built tegra path (no RMIR conversion needed). |
| Godot 4 headless unstable on L4T | Medium | High | Fallback: Pygame-based 2D scene for same lesson content. |
| LLM quality too poor for children's content at Q4 | Medium | Medium | Test Gemma 2 2B as drop-in alternative. Keep prompts tight. |
| Child data privacy concern from parents | Low | High | Architecture is local-only. Document clearly in README + parent guide. |
| Scope creep (adding features mid-phase) | High | Medium | Strict backlog. Features not in phase plan go to next phase, no exceptions. |
| Burnout from 14 h/week sustained over 12 months | Medium | Critical | Drop to 8 h/week for 2 weeks every quarter. YouTube skip is allowed. |

---

## 11. Tooling & Workflow Decisions

### Development machine

All dev happens **on the Jetson AGX Orin itself** (SSH from laptop). No x86 dev/cross-compile complexity.

### Git workflow

```
main         ← always green, tagged releases only
dev          ← weekly integration target
feature/xxx  ← short-lived feature branches (< 1 week)
```

### CI (GitHub Actions with self-hosted runner on Orin)

```yaml
on: [push, pull_request]
jobs:
  lint:    ruff check src/
  shell:   shellcheck models/**/*.sh src/**/*.sh
  test:    pytest tests/ -x --timeout=30
```

### Python environment

```
Python 3.11 (system or venv)
pip-tools for reproducible requirements
```

### Docker services (managed by systemd)

| Service | systemd unit | Port |
|---|---|---|
| Riva ASR | `riva-speech.service` | 50051 |
| KidSpark brain | `kidspark-brain.service` | internal ZMQ |
| Parent dashboard API | `kidspark-dashboard.service` | 8080 |

### Weekly time-boxing (Euronext schedule)

```
Mon  07:00–08:00  Code (morning focus block)
Tue  07:00–08:00  Code
Wed  07:00–08:00  Code
Thu  07:00–08:00  Code
Fri  07:00–08:00  Code (or YouTube prep)
Sat  09:00–13:00  Deep work (4 h) — main feature sprint
Sun  10:00–12:00  Record + upload YouTube ep, fill KPI template
```

---

*Last updated: 1 April 2026*  
*Next review: end of Phase 0 (30 April 2026)*
