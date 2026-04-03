
# KidSpark — Component Architecture

## Top-Level Folder Structure

explanation/
├── README.md                        # Full architecture document
├── architecture/
│   ├── system_overview.md           # This file
│   ├── hardware.md
│   ├── ai_core.md
│   ├── rendering.md
│   └── data_model.md
├── src/
│   ├── core/
│   │   ├── orchestrator.py          # Main async event loop
│   │   ├── dialogue_manager.py      # Conversation state machine
│   │   ├── learner_profile.py       # Profile load/save/update
│   │   └── curriculum_engine.py     # Lesson graph traversal
│   ├── perception/
│   │   ├── asr.py                   # Whisper.cpp wrapper
│   │   ├── face_detector.py         # YOLOv8-face TensorRT
│   │   └── emotion_recognizer.py    # MobileNetV3 TensorRT
│   ├── generation/
│   │   ├── llm_client.py            # llama.cpp CUDA wrapper
│   │   ├── tts_client.py            # Piper/XTTS wrapper
│   │   └── content_generator.py     # Prompt builder → scene commands
│   ├── rendering/
│   │   ├── scene_router.py          # Decides which renderer to activate
│   │   ├── mascot_controller.py     # Rive/Spine2D animation driver
│   │   ├── godot_bridge.py          # IPC to Godot subprocess
│   │   └── webview_bridge.py        # CEF/WebView controller
│   ├── games/
│   │   ├── game_engine.py           # Pygame/Godot mini-game launcher
│   │   └── games/                   # Individual game modules
│   └── ui/
│       ├── shell.py                 # Qt6 main window + compositor
│       ├── hud.py                   # Stars, progress bar, mascot overlay
│       └── input_handler.py         # Keyboard/mouse/touch events
├── data/
│   ├── curriculum/
│   │   ├── math.yaml
│   │   ├── language.yaml
│   │   └── science.yaml
│   ├── profiles/                    # Per-child SQLite DBs
│   └── assets/
│       ├── mascot/                  # Rive/Spine2D animation files
│       ├── 3d_models/               # GLTF assets for Godot
│       ├── audio/                   # Sound effects, music
│       └── images/                  # UI graphics
├── models/
│   ├── llm/                         # Quantized GGUF models
│   ├── asr/                         # Whisper GGML weights
│   ├── tts/                         # Piper voice models
│   └── vision/                      # TensorRT engine files
└── godot_project/                   # Godot 4 project (3D scenes + games)
    ├── project.godot
    ├── scenes/
    └── scripts/
