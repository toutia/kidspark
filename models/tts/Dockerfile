# =============================================================================
# Dockerfile — KidSpark TTS (XTTSv2 on Triton Python backend)
#
# Base: NVIDIA Riva 2.17.0 speech container (JetPack 6.1 / L4T 36.x aarch64)
#
# Build:
#   bash models/tts/setup_tts.sh
# =============================================================================

FROM nvcr.io/nvidia/riva/riva-speech:2.17.0-l4t-aarch64



# ── System dependencies ───────────────────────────────────────────────────────
RUN apt-get update && apt-get install -y --no-install-recommends \
        git \
        curl \
        build-essential \
        ninja-build \
        libopenmpi-dev \
    && rm -rf /var/lib/apt/lists/*

# ── Rust (required by some Coqui TTS dependencies) ───────────────────────────
RUN curl https://sh.rustup.rs -sSf | sh -s -- -y
ENV PATH="/root/.cargo/bin:${PATH}"

# ── Python build toolchain ────────────────────────────────────────────────────
RUN pip install --no-cache-dir --upgrade pip setuptools wheel build

# ── Install Jetson torch wheels FIRST ────────────────────────────────────────
# Must happen before TTS so TTS cannot pull a CPU PyPI torch that
# mismatches the Jetson CUDA-enabled binaries.
COPY ./wheels/*.whl /wheels/
RUN pip install /wheels/*.whl

# ── Pin torch/torchaudio to prevent TTS from replacing them ──────────────────
RUN pip show torch torchaudio 2>/dev/null \
    | awk '/^Name:/{n=$2} /^Version:/{print n "==" $2}' \
    > /tmp/jetson-pins.txt && \
    echo "[pin] frozen:" && cat /tmp/jetson-pins.txt

# ── blinker workaround ────────────────────────────────────────────────────────
# blinker 1.4 in the base image is distutils-managed so pip cannot uninstall it.
RUN pip install --no-cache-dir --ignore-installed blinker

# ── Install patched Coqui TTS (respecting torch pins) ────────────────────────
RUN pip install --no-cache-dir \
    -c /tmp/jetson-pins.txt \
    git+https://github.com/toutia/TTS.git

RUN pip install cmake==3.30.5
ENV TORCH_CUDA_ARCH_LIST="8.7;8.9"

# ── Register cuDNN/CUDA lib paths permanently ─────────────────────────────────
# Triton's Python stub spawns a subprocess that won't inherit LD_LIBRARY_PATH,
# so we also register via ldconfig.
RUN echo "/usr/lib/aarch64-linux-gnu" > /etc/ld.so.conf.d/jetson-cuda.conf && \
    echo "/usr/local/cuda/lib64" >> /etc/ld.so.conf.d/jetson-cuda.conf && \
    ldconfig
ENV LD_LIBRARY_PATH=/usr/lib/aarch64-linux-gnu:/usr/local/cuda/lib64:${LD_LIBRARY_PATH}

# ── Fix transformers GPT2InferenceModel regression (>= 4.50.0) ───────────────
RUN pip install --no-cache-dir "transformers==4.49.0"

# NOTE: Build-time import checks for TTS/torch are not possible here.
# libcudnn.so.9 is injected at runtime by nvidia-container-runtime.
# Startup validation happens in model.py.


# 2.5 UNAVAILABLE: Internal: ImportError: libcudnn.so.9: cannot open shared object file: No such file or directory 
# 2.4.07 UNAVAILABLE: Internal: ImportError: /usr/local/lib/python3.10/dist-packages/torch/lib/libtorch_python.so: undefined symbol: _ZNK3c105Error4whatEv 
# 2.4.05  UNAVAILABLE: Internal: ImportError: /usr/local/lib/python3.10/dist-packages/torch/lib/libtorch_python.so: undefined symbol: _ZN2at8autocast10is_enabledE
# 2.4.06  UNAVAILABLE: Internal: OSError: libcudart.so.13: cannot open shared object file: No such file or directory 
#2.3   24 02 UNAVAILABLE: Internal: ImportError: /usr/local/lib/python3.10/dist-packages/torch/lib/libtorch_python.so: undefined symbol: _ZN5torch4cuda22_record_memory_historyESt8optionalINSt7__cxx1112basic_s
# 2.2 23 11  UNAVAILABLE: Internal: ImportError: /usr/local/lib/python3.10/dist-packages/torch/lib/libtorch_python.so: undefined symbol: _ZTIN4c10d4WorkE
