# Pre-publish QC gate — Wizard Gang page

`tools/ai-qc/publish_gate.py` (+ `publish_gate.sh` launcher) runs the
applicable `ai-qc` checks on a candidate publish asset **before** it reaches
the Facebook page. Gate slot in the runner playbook: **between media
selection and draft creation** (playbook "Each run" steps 4–5). Nothing that
fails the gate gets drafted.

## Usage

```bash
# one-time setup (this VM only — MediaPipe needs EGL/GLES libs apt can't give us)
./tools/ai-qc/setup-egl-shim.sh

# build a python with the deps (system python already has mediapipe + opencv)
python3 -m venv --system-site-packages /path/to/aiqc-venv
/path/to/aiqc-venv/bin/pip install librosa==0.11.0 webrtcvad scikit-learn soundfile

# gate an asset (AIQC_PYTHON points at that venv; the wrapper sets LD_LIBRARY_PATH)
AIQC_PYTHON=/path/to/aiqc-venv/bin/python ./tools/ai-qc/publish_gate.sh \
  --audio voice-cipher-c1-v3.mp3 --expect-voice cipher
AIQC_PYTHON=/path/to/aiqc-venv/bin/python ./tools/ai-qc/publish_gate.sh \
  --video static-heyyo-final.mp4 --expect-voice static
AIQC_PYTHON=/path/to/aiqc-venv/bin/python ./tools/ai-qc/publish_gate.sh \
  --image wizard-gang-council-studio.png
AIQC_PYTHON=/path/to/aiqc-venv/bin/python ./tools/ai-qc/publish_gate.sh \
  --mesh model.glb
```

Output: JSON report on stdout (+ `--out report.json` to save it) and a
`VERDICT: PASS|FAIL (n pass, n warn, n fail, n skip)` line on stderr.
Exit code: **0 = PASS** (no FAILs; WARNs/SKIPs listed), **1 = FAIL**,
**2 = usage / input error**.

## What it checks

| Asset | Checks |
|---|---|
| Audio (mp3/wav/m4a) | duration, VAD speech coverage, silence gaps ≥2s, clipping (≥0.99 for 5ms+), volume anomalies (12 dB drops / 10 dB spikes), overlap regions, voice identity vs `--expect-voice` (MFCC centroids built from `--ref-dir`, default `~/workspace/voice-delivery`) |
| Video (mp4) | MP4/h264 format (page rule — anything else FAILs), audio stream present, duration warning >90s, then the full audio gate on its soundtrack, frozen frames ≥3s, glitch/blocky frames, grading jumps, still regions ≥4s, camera shake, talking regions (face landmarker), OCR subtitle + watermark scan |
| Image (png/jpg) | page-accepted format (webp FAILs on purpose — playbook rule: webp→png first), decode + dimensions, face presence (INFO only — see below) |
| Mesh (glb/obj) | `mesh_qc` audit — major issues FAIL, minor WARN |

SHA-256 of every input is recorded in the report. Every check reports
PASS, WARN, FAIL, or SKIP — and a SKIP always carries a reason.

## Rules (never fake a pass)

- **A SKIP is never a PASS.** Missing dep, missing model, missing reference,
  or no signal in the asset → SKIP with the reason in the report.
- **Face/mouth checks on cartoon art are INCONCLUSIVE, never pass/fail.**
  MediaPipe is trained on real faces; on Wizard Gang cartoon art it usually
  detects 0 faces (verified: council still 2048×877 → 0 faces). The gate
  leans on audio + OpenCV visual checks for its verdicts.
- **OCR checks SKIP when the tesseract binary is absent** (it is absent on
  this VM; `ocr.py` would otherwise degrade silently to `("", 0.0)`).
  Burned-in subtitle / watermark text is therefore **not** checked until
  tesseract is installed — logged as a gap, not a pass.
- **Voice-match SKIPs** when the reference dir has no usable refs, or fewer
  than 2 voices to compare against.

## Dependencies & setup notes

- `audio_qc`: librosa + webrtcvad + scikit-learn (lazy imports).
- `video_qc`: cv2 + mediapipe; needs `tools/ai-qc/models/face_landmarker.task`
  (and `pose_landmarker_lite.task` for pose checks). Both are the official
  free Google MediaPipe model files, committed in this repo under
  `tools/ai-qc/models/` (face 3,758,596 B sha256 `64184e22…`,
  pose-lite 5,777,746 B sha256 `59929e1d…`).
- **EGL shim:** MediaPipe Tasks' native lib needs `libEGL.so.1` +
  `libGLESv2.so.2`, which are not installed on this VM and apt can't fetch
  (apt lists broken). `setup-egl-shim.sh` downloads the official Ubuntu
  24.04 (noble) .debs from archive.ubuntu.com, sha256-verifies them, and
  extracts only the libraries into `tools/ai-qc/egl-libs/` (local only —
  gitignored, never committed; re-run setup on any fresh checkout).
  `publish_gate.sh` puts that dir on `LD_LIBRARY_PATH` automatically.
- `audio_deep` / `visual_deep` / `motion` / `mesh_qc` / `music`:
  cv2 + numpy (+ librosa for audio_deep/music). `director`: pure python.
  `surgery`: ffmpeg.

## Proof (2026-11-13, phase 3a)

| Asset | Result |
|---|---|
| `voice-cipher-c1-v3.mp3` (`--expect-voice cipher`) | **PASS** — 6 pass, 1 warn (volume drops at 1.0s/5.0s), 0 fail. Voice-match: expected cipher, predicted cipher. Report: `tools/ai-qc/proof/proof-gate-audio-cipher-20261113.json` (reproduced byte-identically by a second run through `publish_gate.sh`) |
| `cipher_pose_comparison.png` (`--image`) | **PASS** — 3 pass, 0 fail. `image-faces`: 0 real-face detections — normal for cartoon art, INFO only. Report: `tools/ai-qc/proof/proof-gate-image-cipher-20261113.json` |
| `static-heyyo-final.mp4` (`--expect-voice static`) | **PASS** — 11 pass, 3 warn, 0 fail, 3 skip. Voice-match: expected static, predicted static. Skips (by design): talking-regions (cartoon, no real face), OCR subtitle + watermark (tesseract missing). Report: `tools/ai-qc/proof/proof-gate-video-static-heyyo-20261113.json` |
| `static-heyyo-glitch.mp4` (`--expect-voice static`, the pocket-studio glitch render) | **FAIL** — 6 pass, 1 warn, 1 fail, 3 skip. The single FAIL is `audio-load`: `No usable temporary directory found in ['/tmp', '/var/tmp', '/usr/tmp', '/home/hatch']` — the disk quota wall made every temp dir unwritable, so the audio track could not be extracted for checking. **Not a clip defect:** format, frozen-frames, glitch-scan, grading-shifts and still-regions all PASS; camera-shake WARNs as on the source. Two earlier runs of this same gate died with zero output for the same reason (writes swallowed at the report stage). Report: `tools/ai-qc/proof/proof-gate-video-static-heyyo-glitch-20261113.json` |

Calibration notes from the video proof (2026-11-13):
- `glitch-scan` WARNs on the clean source clip (blocky 2.65–2.88 at
  0.5–3.0s): the detector trips on flat-colour cartoon blocks, so a
  glitch-scan WARN on cartoon footage is a **review flag, not a defect** —
  judge it against the frame, don't auto-fail on it.
- `camera-shake` WARNs on the same clip: the promo has intentional motion.
  Same rule — WARN means "look", not "bad".

## Known gaps (logged, not hidden)

1. **tesseract not installed** — OCR subtitle/watermark checks always SKIP.
   Fix: install tesseract (`apt install tesseract-ocr`, currently blocked by
   broken apt) or point the gate at a static tesseract build.
2. **MediaPipe face checks inconclusive on cartoon art** — by design (see
   rules above); audio + OpenCV checks carry the verdict.
3. **Voice refs are local** — `--ref-dir` defaults to the operator's
   `~/workspace/voice-delivery`; on another machine pass `--ref-dir` with
   the voice reference files, or voice-match SKIPs.
4. **Disk quota wall vs temp files** — the gate extracts video audio via
   a temp file (`audio_qc.extract_audio`). When the VM's quota wall is
   up, `/tmp` (and every other temp dir) becomes unwritable and the gate
   FAILs on `audio-load: No usable temporary directory found`. That FAIL
   means the environment, not the asset — retry when the wall clears, or
   set `TMPDIR` to a writable location. (Proven 2026-11-13: the glitch
   clip's gate FAILed this way while all its visual checks passed, and a
   3 KB test write landed 0 bytes at the same hour despite 36 GB free.)
