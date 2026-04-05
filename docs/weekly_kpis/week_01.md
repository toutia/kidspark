# Week 01 KPIs (31 March – 6 April 2026)

## Summary
This document tracks the key performance indicators (KPIs) and deliverables for Week 01 of the project.

---

## Objectives
- Setup Riva ASR and verify basic transcription
- Ensure repo and CI for linting are live
- Measure initial ASR latency and VRAM usage

---

## KPIs
| KPI                              | Target/Goal         | Actual      | Status    |
|-----------------------------------|---------------------|-------------|-----------|
| Riva ASR setup                    | Yes                 | Yes         | ✅        |
| Transcribe test phrase            | Yes                 | Yes         | ✅        |
| ASR latency p50 (ms)              | < 300               | < 400 ms    |           |
| End-to-end loop latency p50 (ms)  | < 1500              |             |           |
| GPU VRAM used (GB)                | < 4                 | Ok          |           |
| GitHub repo live                  | Yes                 | Yes         | ✅        |
| Linting in CI                     | Yes                 | Yes         | ✅        |
| GitHub commits                    | ≥ 3                 |             |           |
| YouTube ep scheduled              | Ep 1                |             |           |

---

## Notes
- Tests: write unit & integration tests locally (pytest); skip CI for now since models not available in GitHub Actions
- Latency measurements: record PARTIAL→FINAL times with `time.perf_counter()` in `speech_recognizer.py`
- VRAM: use `nvidia-smi` polling or `nvidia-ml-py` wrapper

---

## Progress Log
- 31 March: Project kickoff, repo created.
- 6 April: Riva ASR setup, basic KPIs measured.
