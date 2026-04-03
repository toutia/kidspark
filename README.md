# 🤖 KidSpark AI Instructor — Architecture & Design Document

> **Version:** 0.1 — Draft  
> **Date:** 28 March 2026  
> **Target Platform:** NVIDIA Jetson AGX Orin  
> **Target Audience:** Children under 10 years old  

---

## 📌 Table of Contents

1. [Vision & Goals](#1-vision--goals)
2. [System Overview](#2-system-overview)
3. [Hardware Architecture](#3-hardware-architecture)
4. [Software Architecture](#4-software-architecture)
5. [AI Core — The Instructor Brain](#5-ai-core--the-instructor-brain)
6. [Adaptive Learning Engine](#6-adaptive-learning-engine)
7. [Interaction Modalities](#7-interaction-modalities)
8. [Learning Modules](#8-learning-modules)
9. [Rendering & Display Pipeline](#9-rendering--display-pipeline)
10. [Data Flow Diagram](#10-data-flow-diagram)
11. [Component Interaction Matrix](#11-component-interaction-matrix)
12. [Technology Stack Summary](#12-technology-stack-summary)
13. [Cost & Performance Strategy](#13-cost--performance-strategy)
14. [Roadmap](#14-roadmap)

---

## 1. Vision & Goals

**KidSpark** is a standalone, embedded AI instructor designed to teach children (ages 3–10) through natural conversation, animated explanations, interactive 3D scenes, and game-like challenges — all running **on-device** on the Jetson AGX Orin with no mandatory cloud dependency.

### Core Principles

| Principle         | Description |
|-------------------|-------------|
| 🧠 **Adaptive**   | Continuously models the child's age, personality, mood, and knowledge progress |
| 🎮 **Engaging**   | Game mechanics, rewards, humor, animated characters |
| ⚡ **Fast**        | Sub-second response latency, smooth 60fps animations |
| 💸 **Low Cost**   | Quantized local models, open-source stack, no cloud API bills |
| 🗣️ **Natural**    | Full dialogue in natural language + touch/mouse/keyboard input |
| 🔒 **Safe**       | All data stays on-device; child-safe content filtering |

---

## 2. System Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                        KidSpark System                          │
│                                                                 │
│  ┌──────────┐  ┌──────────┐  ┌───────────┐  ┌──────────────┐  │
│  │  Camera  │  │   Mic    │  │ Keyboard/ │  │   Screen     │  │
│  │ (Vision) │  │ (Voice)  │  │  Touch    │  │  (Display)   │  │
│  └────┬─────┘  └────┬─────┘  └─────┬─────┘  └──────┬───────┘  │
│       │              │              │                │           │
│  ─────┴──────────────┴──────────────┴────────────────┴──────    │
│                    INPUT / OUTPUT BUS                            │
│  ───────────────────────────┬─────────────────────────────────  │
│                             │                                    │
│              ┌──────────────▼──────────────┐                    │
│              │     INSTRUCTOR BRAIN (AI)    │                    │
│              │  ┌──────────────────────┐   │                    │
│              │  │  Dialogue Manager    │   │                    │
│              │  │  Learner Model       │   │                    │
│              │  │  Curriculum Engine   │   │                    │
│              │  │  Content Generator   │   │                    │
│              │  └──────────────────────┘   │                    │
│              └──────────────┬──────────────┘                    │
│                             │                                    │
│   ┌──────────┬──────────────┼────────────┬──────────────┐       │
│   │          │              │            │              │       │
│   ▼          ▼              ▼            ▼              ▼       │
│  TTS      Animated       3D Scene     Browser       Game        │
│  Engine   Mascot         Renderer     Explainer     Engine      │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

---

## 3. Hardware Architecture

```
┌───────────────────────────────────────────────────────────┐
│                   JETSON AGX ORIN (64GB)                   │
│                                                            │
│   CPU: 12-core ARM Cortex-A78AE                           │
│   GPU: Ampere 2048 CUDA cores + 64 Tensor cores           │
│   DLA: 2× Deep Learning Accelerators                      │
│   RAM: 64 GB LPDDR5 unified memory                        │
│   Storage: NVMe SSD 512GB+                                │
│                                                            │
│  ┌──────────────────────────────────────────────────────┐ │
│  │                   PERIPHERALS                         │ │
│  │                                                       │ │
│  │  📷 Camera                                            │ │
│  │    └─ USB3/MIPI CSI — 1080p@30fps                    │ │
│  │       Used for: face detection, emotion recognition, │ │
│  │       engagement tracking, gaze detection            │ │
│  │                                                       │ │
│  │  🖥️  Screen                                           │ │
│  │    └─ HDMI/DP — 1920×1080 or 2K touchscreen          │ │
│  │       Used for: all visual output                    │ │
│  │                                                       │ │
│  │  🎤 Microphone Array                                  │ │
│  │    └─ USB — far-field, noise cancellation            │ │
│  │       Used for: speech recognition (ASR)             │ │
│  │                                                       │ │
│  │  🔊 Speakers / Headphones                             │ │
│  │    └─ USB Audio / 3.5mm                              │ │
│  │       Used for: TTS, sound effects, music            │ │
│  │                                                       │ │
│  │  ⌨️  Keyboard                                         │ │
│  │    └─ USB HID — for typing activities                │ │
│  │                                                       │ │
│  │  🖱️  Mouse / Touch overlay (future)                   │ │
│  │    └─ USB HID / I2C capacitive touch                 │ │
│  └──────────────────────────────────────────────────────┘ │
└───────────────────────────────────────────────────────────┘
```

### Hardware Rationale

| Component | Choice | Why |
|-----------|--------|-----|
| Jetson AGX Orin | Embedded AI SoC | Runs LLMs, vision, TTS, 3D — all locally |
| Unified RAM 64GB | Shared CPU/GPU memory | No data copy overhead; fits quantized LLM + 3D renderer |
| DLA Accelerators | Two dedicated accelerators | Offload perception tasks (face, emotion) freeing GPU for rendering |
| Camera | Wide-angle USB3 | Face tracking, engagement monitoring |
| Mic Array | Far-field USB | Natural conversation from 1–2m distance |

---

## 4. Software Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                        SOFTWARE LAYERS                               │
│                                                                      │
│  ┌────────────────────────────────────────────────────────────────┐ │
│  │  PRESENTATION LAYER (UI Shell)                                  │ │
│  │  • Qt6 / Electron / Pygame — windowed app                      │ │
│  │  • Scene router: decides which renderer to activate            │ │
│  │  • Handles keyboard/mouse/touch HID events                     │ │
│  └─────────────────────────────┬──────────────────────────────────┘ │
│                                │                                      │
│  ┌─────────────────────────────▼──────────────────────────────────┐ │
│  │  INSTRUCTOR CORE (Python / C++ hybrid)                          │ │
│  │                                                                  │ │
│  │  ┌─────────────────┐  ┌─────────────────┐  ┌────────────────┐  │ │
│  │  │ Dialogue Manager│  │ Learner Profile │  │Curriculum Mgr  │  │ │
│  │  │  (LLM-powered)  │  │  (JSON/SQLite)  │  │ (lesson graph) │  │ │
│  │  └────────┬────────┘  └────────┬────────┘  └───────┬────────┘  │ │
│  │           └───────────────────┬┘                   │           │ │
│  │                               ▼                    │           │ │
│  │                    ┌─────────────────────┐         │           │ │
│  │                    │  Content Generator  │◄────────┘           │ │
│  │                    │  (prompt → action)  │                      │ │
│  │                    └──────────┬──────────┘                      │ │
│  └───────────────────────────────┼──────────────────────────────────┘ │
│                                  │                                      │
│  ┌───────────────────────────────▼──────────────────────────────────┐  │
│  │  RENDERING & MEDIA SERVICES                                       │  │
│  │                                                                   │  │
│  │  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌───────┐  │  │
│  │  │ Animated │ │  3D      │ │ Browser  │ │  Game    │ │  TTS  │  │  │
│  │  │ Mascot   │ │ Scenes   │ │Explainer │ │ Engine   │ │ Audio │  │  │
│  │  │(Spine2D/ │ │(Godot/   │ │(WebView/ │ │(Godot/  │ │(Piper/│  │  │
│  │  │ Rive)    │ │ Three.js)│ │ HTMX)    │ │ Pygame) │ │ XTTS) │  │  │
│  │  └──────────┘ └──────────┘ └──────────┘ └──────────┘ └───────┘  │  │
│  └───────────────────────────────────────────────────────────────────┘  │
│                                                                           │
│  ┌────────────────────────────────────────────────────────────────────┐  │
│  │  PERCEPTION SERVICES (runs on DLA + GPU)                           │  │
│  │  • ASR: Whisper.cpp (quantized) — speech to text                  │  │
│  │  • Face Detection: TensorRT YOLOv8-face                           │  │
│  │  • Emotion Recognition: MobileNetV3 / EfficientNet (TensorRT)    │  │
│  │  • Gaze / Engagement: OpenCV + custom model                       │  │
│  └────────────────────────────────────────────────────────────────────┘  │
│                                                                           │
│  ┌────────────────────────────────────────────────────────────────────┐  │
│  │  DATA LAYER                                                        │  │
│  │  • SQLite: learner profiles, session logs, progress               │  │
│  │  • JSON/YAML: curriculum graph, lesson content                    │  │
│  │  • File system: assets (3D models, textures, audio clips)         │  │
│  └────────────────────────────────────────────────────────────────────┘  │
└───────────────────────────────────────────────────────────────────────────┘
```

---

## 5. AI Core — The Instructor Brain

### 5.1 LLM — Local Quantized Model

```
Model: Llama 3.2 3B / Phi-3 Mini (Q4_K_M quantized)
Runtime: llama.cpp (CUDA backend on Orin GPU)
VRAM usage: ~2–3 GB (leaves room for 3D + perception)
Latency: ~200–400ms first token on Orin GPU

System prompt is dynamically constructed from:
  ├── child's age          → vocabulary level, sentence complexity
  ├── personality profile  → humor style, patience, encouragement style
  ├── current subject      → physics, math, language, nature...
  ├── progress state       → what's mastered, what's struggling
  └── current mood (vision) → detected from face: bored/excited/confused
```

### 5.2 Dialogue Manager

```
States:
  GREETING → ASSESS → TEACH → QUIZ → REWARD → NEXT_LESSON

Transitions triggered by:
  • Child's spoken/typed answer
  • Detected emotion (bored → change modality)
  • Timer (no response → gentle nudge)
  • Correct answer → praise + advance
  • Wrong answer (×N) → simplify + reteach via different medium
```

### 5.3 Learner Profile Schema

```json
{
  "child_id": "uuid",
  "name": "Lina",
  "age": 6,
  "language": "fr",
  "personality": {
    "humor_receptive": 0.9,
    "patience_level": 0.4,
    "competitive": 0.7
  },
  "subjects": {
    "math": { "level": 2, "mastered": ["counting", "addition_10"], "weak": ["subtraction"] },
    "reading": { "level": 1, "mastered": ["alphabet"], "weak": ["syllables"] }
  },
  "preferred_modality": "3d_game",
  "session_history": [...],
  "total_stars": 142
}
```

---

## 6. Adaptive Learning Engine

```
                    ┌─────────────────┐
                    │  Lesson Graph   │
                    │  (DAG of topics)│
                    └────────┬────────┘
                             │
             ┌───────────────▼────────────────┐
             │        Adaptive Selector        │
             │                                 │
             │  Inputs:                        │
             │   • current skill level         │
             │   • recent errors / confusion   │
             │   • engagement score (vision)   │
             │   • time since last success     │
             │   • preferred modality history  │
             │                                 │
             │  Outputs:                       │
             │   • next topic node             │
             │   • difficulty delta (+1/0/-1)  │
             │   • modality to use             │
             │   • estimated session length    │
             └────────────────┬────────────────┘
                              │
         ┌────────────────────┼──────────────────────┐
         ▼                    ▼                       ▼
   Easy variation       Same topic           Next topic
   (scaffold down)      different medium     (advance)
```

### Modality Selection Logic

```
if engagement_score < 0.4:
    switch_modality()          # bored → change to game or 3D
if confusion_count > 2:
    lower_difficulty()
    use_animated_explanation()
if correct_streak > 3:
    increase_difficulty()
    add_challenge_badge()
if session_time > 20min:
    trigger_break_game()
```

---

## 7. Interaction Modalities

### 7.1 Voice (Primary)

```
Child speaks → Whisper.cpp ASR → text → Dialogue Manager
             ← TTS response  ← LLM output ←

Languages: French, English, Arabic (configurable)
Whisper model: whisper-small.en or multilingual (Q5)
TTS: Piper TTS (fast, on-device) or XTTS-v2 (more expressive)
Latency target: < 800ms end-to-end
```

### 7.2 Screen Interaction

```
Mouse → Qt event → mapped to answer selection / drag-drop games
Keyboard → typing exercises, spelling, math input
Touch (future) → same as mouse + pinch/zoom for 3D scenes
```

### 7.3 Multimodal Turn

```
[Child sees a 3D apple on screen]
[Child says: "it's red!"]
  → ASR captures "it's red"
  → Dialogue Manager: correct answer detected
  → Mascot jumps + says "Yes! Great job Lina! 🍎"
  → Star added to progress bar
  → Next question spawned in 3D scene
```

---

## 8. Learning Modules

### Module Map

```
┌──────────────────────────────────────────────────────────────┐
│                     LEARNING MODULES                          │
│                                                              │
│  ┌────────────────┐   ┌────────────────┐   ┌─────────────┐  │
│  │  📚 Language   │   │  🔢 Math        │   │ 🔬 Science  │  │
│  │  • Alphabet    │   │  • Counting    │   │ • Animals   │  │
│  │  • Spelling    │   │  • Addition    │   │ • Plants    │  │
│  │  • Reading     │   │  • Geometry    │   │ • Body      │  │
│  │  • Vocabulary  │   │  • Logic       │   │ • Space     │  │
│  └───────┬────────┘   └───────┬────────┘   └──────┬──────┘  │
│          │                    │                    │          │
│  ┌───────▼────────┐   ┌───────▼────────┐   ┌──────▼──────┐  │
│  │ 🎨 Creativity  │   │ 🌍 World       │   │ 🎵 Music    │  │
│  │  • Drawing     │   │  • Countries   │   │ • Rhythm    │  │
│  │  • Colors      │   │  • Cultures    │   │ • Notes     │  │
│  │  • Storytelling│   │  • Maps        │   │ • Singing   │  │
│  └────────────────┘   └────────────────┘   └─────────────┘  │
└──────────────────────────────────────────────────────────────┘
```

### Module Delivery Formats

| Format | Engine | Best For |
|--------|--------|----------|
| **Animated Story** | Spine2D / Rive mascot | Introducing new concepts |
| **3D Interactive** | Godot 4 (GLES3) / Three.js | Spatial concepts, science, geometry |
| **Browser Explainer** | WebView + custom HTML | Maps, diagrams, web content |
| **Mini Game** | Godot 4 / Pygame | Practice, repetition, fun reinforcement |
| **Voice Quiz** | Dialogue only | Quick recall, on-the-go |
| **Drawing Pad** | Qt Canvas / Pygame | Creativity, letter tracing, art |
| **Typing Challenge** | Qt Input widget | Spelling, keyboard fluency |

---

## 9. Rendering & Display Pipeline

```
┌─────────────────────────────────────────────────────────┐
│                   DISPLAY PIPELINE                       │
│                                                          │
│   ┌────────────────────────────────────────────────┐    │
│   │              COMPOSITOR (Qt/SDL2)               │    │
│   │                                                  │    │
│   │  ┌─────────────────────────────────────────┐   │    │
│   │  │  SCENE LAYER (active module renderer)   │   │    │
│   │  │                                          │   │    │
│   │  │  ┌───────────┐  or  ┌────────────────┐  │   │    │
│   │  │  │ Godot 4   │      │ WebView (CEF)  │  │   │    │
│   │  │  │ 3D Scene  │      │ HTML/CSS anim  │  │   │    │
│   │  │  └───────────┘      └────────────────┘  │   │    │
│   │  └─────────────────────────────────────────┘   │    │
│   │                                                  │    │
│   │  ┌─────────────────────────────────────────┐   │    │
│   │  │  HUD LAYER (always visible overlay)     │   │    │
│   │  │  • Mascot character (bottom corner)     │   │    │
│   │  │  • Progress bar / stars                 │   │    │
│   │  │  • Mic indicator / speech bubble        │   │    │
│   │  └─────────────────────────────────────────┘   │    │
│   └────────────────────────────────────────────────┘    │
│                                                          │
│   GPU: Orin Ampere → OpenGL ES 3.1 / Vulkan             │
│   Target: 60fps @ 1080p                                  │
└─────────────────────────────────────────────────────────┘
```

---

## 10. Data Flow Diagram

```
                          ┌──────────────┐
         Voice ──────────►│  Whisper ASR │─────────────┐
                          └──────────────┘             │
                                                        ▼
         Camera ─────────►┌──────────────┐    ┌────────────────┐
                          │  Vision      │───►│  Instructor    │
         Touch/KB ───────►│  Perception  │    │  Core (LLM)    │
                          │  (YOLO+CNN)  │    │                │
                          └──────────────┘    │  Reads:        │
                                              │  • Learner DB  │
                                              │  • Curriculum  │
                                              └───────┬────────┘
                                                      │
                    ┌─────────────────────────────────┤
                    │                                 │
                    ▼                                 ▼
          ┌─────────────────┐               ┌─────────────────┐
          │  TTS + Audio    │               │  Scene Command  │
          │  (Piper/XTTS)   │               │  Router         │
          └────────┬────────┘               └────────┬────────┘
                   │                                  │
                   ▼                                  ▼
             🔊 Speakers                   🖥️  Screen (module)
```

---

## 11. Component Interaction Matrix

| Component | Talks To | Protocol |
|-----------|----------|----------|
| ASR (Whisper) | Dialogue Manager | Python function call / ZMQ |
| Vision (YOLO) | Learner Profile, Dialogue Manager | Shared memory / ZMQ pub |
| LLM (llama.cpp) | Dialogue Manager | C bindings / REST local |
| Dialogue Manager | Content Generator, TTS, Scene Router | Python async |
| Scene Router | Godot, WebView, Pygame | IPC / WebSocket local |
| TTS (Piper) | Audio output | Subprocess pipe |
| Learner DB | All AI components | SQLite direct |

---

## 12. Technology Stack Summary

```
┌────────────────────────────────────────────────────────────┐
│                    TECHNOLOGY STACK                         │
│                                                            │
│  ┌──────────────────────────────────────────────────────┐ │
│  │  LANGUAGE MODELS                                      │ │
│  │  • Llama 3.2 3B Q4 / Phi-3 Mini — llama.cpp CUDA    │ │
│  │  • Optional: Gemma 2 2B for better multilingual      │ │
│  └──────────────────────────────────────────────────────┘ │
│  ┌──────────────────────────────────────────────────────┐ │
│  │  SPEECH                                               │ │
│  │  • ASR: Whisper.cpp (small/medium, TensorRT)         │ │
│  │  • TTS: Piper TTS (fast) / XTTS-v2 (expressive)     │ │
│  └──────────────────────────────────────────────────────┘ │
│  ┌──────────────────────────────────────────────────────┐ │
│  │  VISION                                               │ │
│  │  • Face: YOLOv8-face (TensorRT, DLA)                 │ │
│  │  • Emotion: MobileNetV3 (TensorRT, DLA)              │ │
│  │  • Framework: OpenCV 4 + TensorRT 10                 │ │
│  └──────────────────────────────────────────────────────┘ │
│  ┌──────────────────────────────────────────────────────┐ │
│  │  RENDERING                                            │ │
│  │  • 3D: Godot 4 (headless export, GLES3)              │ │
│  │  • 2D Mascot: Rive runtime (C++) / Spine2D           │ │
│  │  • Web: Chromium Embedded Framework (CEF)            │ │
│  │  • Games: Godot 4 or Pygame                          │ │
│  └──────────────────────────────────────────────────────┘ │
│  ┌──────────────────────────────────────────────────────┐ │
│  │  APP FRAMEWORK                                        │ │
│  │  • Shell: Python 3.11 (asyncio orchestrator)         │ │
│  │  • UI: Qt6 (PyQt6) or SDL2                           │ │
│  │  • IPC: ZeroMQ (pub/sub between services)            │ │
│  │  • DB: SQLite3 (learner data, sessions)              │ │
│  └──────────────────────────────────────────────────────┘ │
│  ┌──────────────────────────────────────────────────────┐ │
│  │  PLATFORM                                             │ │
│  │  • OS: Ubuntu 22.04 JetPack 6 (L4T)                  │ │
│  │  • Containers: Docker / systemd services             │ │
│  │  • CUDA: 12.x, cuDNN 9, TensorRT 10                  │ │
│  └──────────────────────────────────────────────────────┘ │
└────────────────────────────────────────────────────────────┘
```

---

## 13. Cost & Performance Strategy

### On-Device Performance Budget (Jetson AGX Orin)

| Task | Accelerator | Est. Latency | Memory |
|------|-------------|--------------|--------|
| ASR (Whisper small) | GPU/TensorRT | ~300ms | 500 MB |
| LLM inference (Phi-3 mini Q4) | GPU (llama.cpp) | ~400ms/token | 2.5 GB |
| Face + Emotion detection | DLA 0 + DLA 1 | ~15ms | 200 MB |
| TTS (Piper) | CPU | ~100ms | 100 MB |
| 3D rendering (Godot) | GPU | 16ms (60fps) | 1 GB |
| **Total** | | **< 1s response** | **~5 GB** |

> Jetson AGX Orin has 64 GB unified RAM — well within budget.

### Cost Minimization

- ✅ All models open-source (Llama, Whisper, Piper, YOLO, Godot)
- ✅ No cloud API calls — zero ongoing inference cost
- ✅ Quantized models (Q4) — 4× smaller, minimal quality loss for children's content
- ✅ Godot is free and runs efficiently on embedded GPU
- ✅ Content assets: procedurally generated + free CC0 3D assets

---

## 14. Roadmap

```
PHASE 1 — MVP (3 months)
  ├── Core voice dialogue (ASR + LLM + TTS)
  ├── Animated mascot (Rive)
  ├── 2 subjects: Math + Language
  ├── Basic learner profile (age, level)
  └── Mouse/keyboard interaction

PHASE 2 — Enriched Experience (3 months)
  ├── Emotion + engagement detection (camera)
  ├── 3D interactive scenes (Godot)
  ├── Mini-games engine
  ├── 4 more subjects
  ├── Personality adaptation
  └── Multi-child profiles

PHASE 3 — Full Platform (3 months)
  ├── Touchscreen support
  ├── Drawing / tracing pad
  ├── Parent dashboard (local web UI)
  ├── Curriculum editor
  ├── Multilingual (FR/EN/AR)
  └── Over-the-air content updates (LAN)
```

---

## Appendix A — Mascot & UX Philosophy

The mascot (e.g. **"Spark"** — a small glowing robot) is always visible in the HUD corner. It:
- **Animates** in sync with speech (lip-sync via Rive)
- **Reacts** to child's emotions: dances on success, looks worried on confusion
- **Points** at screen elements to guide attention
- **Has a personality** that adapts: more silly with humorous kids, more calm with shy kids

Children aged 3–10 respond to **consistency** — the same character every session builds trust and motivation.

---

## Appendix B — Safety & Parental Controls

- All content filtered for age-appropriateness before LLM generation
- System prompt hard constraints: "Never discuss violence, adult content, politics"
- Session time limits (configurable by parent)
- Local-only data: no telemetry, no cloud sync
- Parent PIN to access settings dashboard

---

*KidSpark — Making learning feel like play, one conversation at a time.* 🌟
