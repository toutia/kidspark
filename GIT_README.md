# KidSpark — AI Instructor for Children (3–10)

**Embedded AI learning companion** running on NVIDIA Jetson AGX Orin.  
Voice-first interaction, adaptive curriculum, game-based learning.

> **Status:** Phase 0 (Foundation) — Dev in progress  
> **GitHub:** github.com/touti-dev/kidspark  
> **YouTube:** @KidSparkDevLog

---

## Quick Start

### Prerequisites

- NVIDIA Jetson AGX Orin (64 GB RAM, 64 GB SSD+)
- Ubuntu 22.04 LAN (JetPack 6.0+, CUDA 12.x)
- Docker with NVIDIA container runtime
- NGC API key (for model downloads)

### Setup (3 steps)

```bash
# 1. Download and initialize ASR models (first run only, ~30 min)
export NGC_API_KEY="your-ngc-api-key"
bash models/asr/setup_riva.sh

# 2. Start the Riva Speech backend
bash models/asr/start_riva.sh
# Waits until gRPC health check passes (~2–3 min)

# 3. Run the ASR pipeline in a new terminal
cd src/perception/asr
pip install -r requirements.txt
python gstreamer.py &
python speech_recognizer.py
```

When you speak, you should see transcribed text printed (French by default).

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────┐
│               KidSpark System                       │
│                                                     │
│  🎤 Voice Input      🖥️  Screen           📷 Camera │
│       │                  │                  │      │
│  ┌────┴──────────────────┴──────────────────┴──┐   │
│  │          INSTRUCTOR BRAIN (AI)              │   │
│  │  • Dialogue Manager (LLM)                   │   │
│  │  • Learner Profile Tracker                  │   │
│  │  • Adaptive Curriculum Engine               │   │
│  └────┬──────────────────┬──────────────────────┘   │
│       │                  │                          │
│    🔊 TTS Audio      🎮 Scenes + Mascot             │
│                                                     │
└─────────────────────────────────────────────────────┘
```

For full architecture, see `README.md` in root.

---

## Technology Stack

| Layer | Tech | Notes |
|---|---|---|
| **LLM** | Llama 3.2 3B Q4 via `llama.cpp` | ~2.5 GB VRAM, 400ms/token on Orin GPU |
| **ASR** | NVIDIA Riva 2.17.0 (streaming gRPC) | Deployed in Docker container + models |
| **TTS** | Piper TTS (multilingual) | ~100ms per sentence |
| **Vision** | YOLOv8-face + MobileNetV3 emotion (TensorRT on DLA) | Face + emotion detection |
| **Rendering** | Godot 4 (3D scenes), Pygame (2D), Rive (mascot) | 60 fps target |
| **UI** | Qt6 or SDL2 compositor | Layers: scenes + HUD mascot |
| **IPC** | ZeroMQ pub/sub | Loose coupling between services |
| **DB** | SQLite3 | Learner profiles, session logs |
| **OS** | Ubuntu 22.04 L4T (JetPack 6) | Jetson-optimized |

---

## Project Structure

```
kidspark/
├── README.md                          # This file
├── ROADMAP.md                         # 12-month execution plan + KPIs
├── LICENSE                            # MIT
│
├── architecture/
│   └── system_overview.md             # Folder structure rationale
│
├── models/
│   └── asr/
│       ├── setup_riva.sh              # Download + initialize ASR models (NGC CLI)
│       ├── start_riva.sh              # Launch Riva container
│       ├── README.env                 # Environment documentation
│       └── model_repository/          # (created by setup_riva.sh, git-ignored)
│
├── src/
│   ├── perception/
│   │   ├── asr/
│   │   │   ├── config.py              # ASR + Riva config constants
│   │   │   ├── gstreamer.py           # GStreamer audio capture → ZMQ
│   │   │   ├── speech_recognizer.py   # ZMQ PULL → Riva gRPC → transcription
│   │   │   ├── requirements.txt       # Python deps (riva.client, pyaudio, zmq)
│   │   │   ├── systemd/
│   │   │   │   ├── asr.service        # systemd unit for ASR
│   │   │   │   └── install_service.sh # Service installer
│   │   │   └── README.md              # ASR module documentation
│   │   │
│   │   └── vision/
│   │       └── (TBD: face + emotion models)
│   │
│   ├── brain/
│   │   ├── llm_client.py              # (TBD: llama.cpp integration)
│   │   ├── dialogue_manager.py        # (TBD: state machine)
│   │   ├── learner_profile.py         # (TBD: profile load/save)
│   │   └── curriculum_manager.py      # (TBD: lesson graph)
│   │
│   └── rendering/
│       ├── tts/
│       │   └── tts_client.py          # (TBD: Piper TTS wrapper)
│       ├── godot/                     # (TBD: 3D scene exports)
│       └── ui/
│           └── (TBD: Qt/SDL2 compositor)
│
├── tests/
│   └── (TBD: pytest suite)
│
├── docs/
│   ├── weekly_kpis/
│   │   └── week_01.md                 # KPI template (filled weekly)
│   ├── performance_report.md          # (TBD: latency profiling)
│   └── user_tests/
│       └── (TBD: child user session notes)
│
├── .github/
│   └── workflows/
│       ├── lint.yml                   # ruff + shellcheck CI
│       └── test.yml                   # pytest CI
│
├── .gitignore                         # Excludes models, venv, __pycache__
└── requirements.txt                   # Top-level Python dependencies
```

---

## Getting Started

### 1. Clone

```bash
git clone https://github.com/touti-dev/kidspark.git
cd kidspark
```

### 2. Environment

```bash
# Python 3.11 venv (optional but recommended)
python3.11 -m venv venv
source venv/bin/activate

# Install top-level deps
pip install -r requirements.txt
```

### 3. ASR Setup (first time only)

```bash
cd models/asr

# Export your NGC API key
export NGC_API_KEY="nvapi-..."

# Download and initialize models
bash setup_riva.sh
# This pulls the Riva container, downloads ASR models from NGC,
# and extracts them into ~/riva_model_repo/models/
# On Jetson Orin, this takes 20–40 minutes (dependent on internet).

# Start the Riva container
bash start_riva.sh
# Waits for gRPC health check. Once "ready", Ctrl+C is safe.
```

### 4. Test the ASR

In a **new terminal**:

```bash
cd src/perception/asr
python gstreamer.py &
python speech_recognizer.py
```

Speak into the microphone. You should see transcribed text (French by default).

---

## Development Workflow

### Code style

- **Python:** `ruff check`, `ruff format`
- **Bash:** `shellcheck models/**/*.sh`

### Run linters locally

```bash
ruff check src/ models/
shellcheck models/asr/*.sh
```

### Run tests

```bash
pytest tests/ -v --timeout=30
```

### CI/CD

GitHub Actions runs on every push:
- `ruff check` (lint)
- `shellcheck` (shell scripts)
- `pytest` (unit tests)

### Git workflow

```
main          ← stable, tagged releases only
dev           ← weekly integration
feature/xxx   ← short-lived feature branches
```

---

## Roadmap

**Phase 0 — Foundation** (Apr 2026, 4 weeks)
- ✅ ASR baseline working
- ✅ Riva setup scripts fixed
- ✅ CI pipeline
- ✅ YouTube channel launched
- ⬜ LLM baseline, TTS baseline

**Phase 1 — Voice MVP** (May–Jul 2026, 12 weeks)
- Full voice conversation loop < 800 ms
- Animated mascot with lipsync
- Curriculum engine (Math + Language)
- First real-child test

**Phase 2 — Enriched** (Aug–Oct 2026, 12 weeks)
- Emotion detection + adaptive modality switching
- 3D interactive scenes (Godot)
- Mini-games
- 6 learning subjects total

**Phase 3 — Full Platform** (Nov–Jan 2027, 12 weeks)
- Parent dashboard (local web UI)
- Multilingual (FR/EN/AR)
- Drawing Pad + touchscreen
- OTA curriculum updates

**Phase 4 — Polish & Ship** (Feb–Mar 2027, 8 weeks)
- Performance tuning
- Beta testing (3 families)
- v1.0 release

See `ROADMAP.md` for full details, weekly KPI targets, and YouTube episode schedule.

---

## Contributing

We welcome contributions! Please:

1. Read `CONTRIBUTING.md` (TBD)
2. Fork the repo
3. Create a feature branch: `git checkout -b feature/my-feature`
4. Commit with clear messages
5. Push and open a Pull Request

All code must:
- Pass linters (`ruff`, `shellcheck`)
- Include tests if modifying core logic
- Have comments for non-obvious decisions

---

## License

MIT License — see `LICENSE` file.

---

## Contact & Community

- **GitHub Issues:** Report bugs or request features
- **YouTube:** [@KidSparkDevLog](https://www.youtube.com/@KidSparkDevLog) — weekly dev vlogs
- **Email:** (TBD)

---

## Acknowledgments

- NVIDIA Riva ASR team (streaming speech API)
- Llama & Meta AI (LLM models)
- Godot Foundation (free 3D engine)
- Jetson community (AGX Orin setup guides)

---

*KidSpark — Making learning feel like play, one conversation at a time.* 🌟

Last updated: 3 April 2026
