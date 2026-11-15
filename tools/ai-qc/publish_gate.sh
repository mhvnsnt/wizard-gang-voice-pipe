#!/bin/bash
# publish_gate.sh — launcher for publish_gate.py.
# Adds the EGL shim libs to LD_LIBRARY_PATH when present (this VM has no
# system libEGL.so.1 / libGLESv2.so.2, which MediaPipe's native lib needs;
# see setup-egl-shim.sh). All args pass through to publish_gate.py.
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
if [ -d "$HERE/egl-libs/usr/lib/x86_64-linux-gnu" ]; then
    export LD_LIBRARY_PATH="$HERE/egl-libs/usr/lib/x86_64-linux-gnu${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
fi
PY="${AIQC_PYTHON:-$(command -v python3)}"
# AIQC_PYTHON: path to a python with librosa, webrtcvad, scikit-learn,
# opencv, mediapipe. Build one with:
#   python3 -m venv --system-site-packages /path/to/aiqc-venv
#   /path/to/aiqc-venv/bin/pip install librosa==0.11.0 webrtcvad scikit-learn soundfile
# (--system-site-packages pulls in the system mediapipe/opencv.)
# Then: AIQC_PYTHON=/path/to/aiqc-venv/bin/python ./publish_gate.sh ...
exec "$PY" "$HERE/publish_gate.py" "$@"
