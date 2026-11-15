#!/usr/bin/env python3
"""
publish_gate.py — Pre-publish QC gate for the Wizard Gang page.

Runs the applicable ai-qc checks on a candidate publish asset BEFORE it
reaches the Facebook page (runner playbook: media is picked, then a draft
is created — this gate sits between those two steps).

    publish_gate.py --audio voice-cipher-c1-v3.mp3 --expect-voice cipher
    publish_gate.py --video static-heyyo-final.mp4 --expect-voice static
    publish_gate.py --image wizard-gang-council-studio.png
    publish_gate.py --mesh model.glb

Output: JSON report on stdout + a human verdict line on stderr.
Exit codes: 0 = PASS (no FAILs; WARNs/SKIPs listed), 1 = FAIL,
            2 = usage / input error.

Rules of this gate (never fake a pass):
- Every check reports PASS, WARN, FAIL, or SKIP.
- SKIP always carries a reason (missing dep, missing model, missing
  reference, no signal in the asset). A SKIP is never a PASS.
- Face/mouth checks on cartoon art usually find no real face
  (MediaPipe is trained on real faces) — that is SKIP/INCONCLUSIVE,
  never evidence the clip is good or bad.
- OCR checks SKIP when the tesseract binary is absent.
- Voice-match SKIP when the reference dir has no usable refs.

Deps: run under the ai-qc venv (see README.md) or any python with
librosa, webrtcvad, scikit-learn, opencv, mediapipe. Face/pose checks
also need the MediaPipe .task models in tools/ai-qc/models/ (see
setup-egl-shim.sh — this VM also needs the EGL shim libs on
LD_LIBRARY_PATH; the publish_gate.sh wrapper handles that).
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

CHECKS = []  # (name, status, detail)


def record(name, status, detail=""):
    assert status in ("PASS", "WARN", "FAIL", "SKIP")
    CHECKS.append({"check": name, "status": status, "detail": str(detail)})


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def ffprobe(path):
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "stream=codec_type,codec_name,width,height,r_frame_rate",
         "-show_entries", "format=duration,size",
         "-of", "json", path],
        capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"ffprobe failed: {r.stderr.strip()}")
    return json.loads(r.stdout)


# ---------------------------------------------------------------- audio
def gate_audio(path, expect_voice=None, ref_dir=None):
    import numpy as np
    try:
        import audio_qc
        import audio_deep
    except ImportError as e:
        record("audio-qc-import", "SKIP", f"missing dep: {e}")
        return
    # video containers: pull the audio track out first (librosa can't
    # reliably read mp4 directly; extract_audio uses ffmpeg)
    if os.path.splitext(path)[1].lower() in (".mp4", ".mov", ".mkv", ".webm"):
        try:
            path = audio_qc.extract_audio(path)
        except Exception as e:
            record("audio-load", "FAIL", f"ffmpeg audio extract failed: {e}")
            return
    try:
        y = audio_qc.load_audio(path, sr=16000)
    except Exception as e:
        record("audio-load", "FAIL", f"could not load audio: {e}")
        return
    sr = 16000
    dur = len(y) / sr
    record("audio-duration", "PASS", f"{dur:.1f}s")

    # speech coverage (VAD) — a voice render with almost no speech is dead
    try:
        vad = audio_qc.speech_activity(y, sr)
        cov = float(vad.mean()) if len(vad) else 0.0
        if cov < 0.10:
            record("speech-coverage", "FAIL",
                   f"VAD speech only {cov:.0%} of {dur:.1f}s — dead/empty render?")
        elif cov < 0.30:
            record("speech-coverage", "WARN", f"VAD speech {cov:.0%}")
        else:
            record("speech-coverage", "PASS", f"VAD speech {cov:.0%}")
    except Exception as e:
        record("speech-coverage", "SKIP", f"VAD failed: {e}")

    # silence gaps
    try:
        gaps = audio_qc.find_silence_gaps(y, sr)
        total_sil = sum(b - a for a, b in gaps)
        if dur > 0 and total_sil / dur > 0.50:
            record("silence-gaps", "FAIL",
                   f"silent {total_sil:.1f}s of {dur:.1f}s ({total_sil / dur:.0%}); gaps={gaps}")
        elif any(b - a >= 5.0 for a, b in gaps):
            record("silence-gaps", "WARN", f"long pause in gaps={gaps}")
        else:
            record("silence-gaps", "PASS", f"{len(gaps)} gaps >=2s: {gaps}")
    except Exception as e:
        record("silence-gaps", "SKIP", f"failed: {e}")

    # clipping / volume (deep audio)
    try:
        clip = audio_deep.find_clipping(y, sr)
        if clip:
            record("clipping", "FAIL", f"clipping regions: {clip}")
        else:
            record("clipping", "PASS", "no clipping >=0.99 for 5ms+")
    except Exception as e:
        record("clipping", "SKIP", f"failed: {e}")
    try:
        vol = audio_deep.volume_anomalies(y, sr)
        if vol:
            record("volume-anomalies", "WARN", f"{vol}")
        else:
            record("volume-anomalies", "PASS", "no 12dB drops / 10dB spikes")
    except Exception as e:
        record("volume-anomalies", "SKIP", f"failed: {e}")
    try:
        ov = audio_deep.overlap_regions(y, sr)
        if ov:
            record("overlap-regions", "WARN", f"{ov}")
        else:
            record("overlap-regions", "PASS", "no overlapping-speech regions")
    except Exception as e:
        record("overlap-regions", "SKIP", f"failed: {e}")

    # voice identity
    if expect_voice:
        if not ref_dir or not os.path.isdir(ref_dir):
            record("voice-match", "SKIP",
                   f"no reference dir ({ref_dir}) — cannot verify voice")
        else:
            try:
                vm = audio_qc.VoiceModel.build(ref_dir, sr)
                if len(vm.centroids) < 2:
                    record("voice-match", "SKIP",
                           f"only {len(vm.centroids)} voice(s) in refs — need >=2")
                else:
                    verdict, pred, d = vm.check(y, expect_voice, sr)
                    d = {k: round(v, 2) for k, v in d.items()}
                    if verdict == "MATCH":
                        record("voice-match", "PASS",
                               f"expected {expect_voice}, predicted {pred} {d}")
                    elif verdict == "MISMATCH":
                        record("voice-match", "FAIL",
                               f"expected {expect_voice}, predicted {pred} {d}")
                    else:
                        record("voice-match", "WARN",
                               f"UNCERTAIN: expected {expect_voice}, predicted {pred} {d}")
            except Exception as e:
                record("voice-match", "SKIP", f"voice model failed: {e}")


# ---------------------------------------------------------------- video
def gate_video(path, expect_voice=None, ref_dir=None):
    try:
        probe = ffprobe(path)
    except Exception as e:
        record("format-probe", "FAIL", str(e))
        return
    streams = probe.get("streams", [])
    v = [s for s in streams if s.get("codec_type") == "video"]
    a = [s for s in streams if s.get("codec_type") == "audio"]
    fmt = probe.get("format", {})
    dur = float(fmt.get("duration", 0) or 0)
    if not v:
        record("format-video", "FAIL", "no video stream")
        return
    codec = v[0].get("codec_name")
    w, h = v[0].get("width"), v[0].get("height")
    # Playbook media rule: MP4 only for video on the page.
    if path.lower().endswith(".mp4") and codec == "h264":
        record("format-video", "PASS", f"mp4/h264 {w}x{h} {dur:.1f}s")
    else:
        record("format-video", "FAIL",
               f"page needs MP4/h264, got {os.path.splitext(path)[1]}/{codec} — convert first")
    if a:
        record("format-audio", "PASS", f"audio: {a[0].get('codec_name')}")
    else:
        record("format-audio", "WARN", "no audio stream (silent clip — ok only if intended)")
    if dur > 90:
        record("duration", "WARN", f"{dur:.1f}s — long for a page reel/drop")

    if a:
        gate_audio(path, expect_voice=expect_voice, ref_dir=ref_dir)

    # OpenCV-only visual checks (always available with cv2)
    try:
        import visual_deep
        frozen = visual_deep.frozen_regions(path)
        if frozen:
            record("frozen-frames", "FAIL", f"frozen >=3s: {frozen}")
        else:
            record("frozen-frames", "PASS", "no frozen region >=3s")
    except Exception as e:
        record("frozen-frames", "SKIP", f"failed: {e}")
    try:
        import visual_deep
        gl = visual_deep.glitch_scan(path)
        if gl:
            record("glitch-scan", "WARN", f"blocky/glitch frames: {gl}")
        else:
            record("glitch-scan", "PASS", "no glitch frames")
    except Exception as e:
        record("glitch-scan", "SKIP", f"failed: {e}")
    try:
        import visual_deep
        gs = visual_deep.grading_shifts(path)
        if gs:
            record("grading-shifts", "WARN", f"colour/grade jumps: {gs}")
        else:
            record("grading-shifts", "PASS", "no grade jumps")
    except Exception as e:
        record("grading-shifts", "SKIP", f"failed: {e}")
    try:
        import motion
        still = motion.still_regions(path)
        if still:
            record("still-regions", "WARN", f"no optical flow >=4s: {still}")
        else:
            record("still-regions", "PASS", "motion throughout")
        shake = motion.camera_shake(path)
        if shake:
            record("camera-shake", "WARN", f"shaky windows: {shake}")
        else:
            record("camera-shake", "PASS", "no shake windows")
    except Exception as e:
        record("still-regions", "SKIP", f"motion failed: {e}")
        record("camera-shake", "SKIP", f"motion failed: {e}")

    # Face/mouth checks — need MediaPipe landmarker; inconclusive on cartoons
    try:
        import video_qc
        talking = video_qc.talking_regions(path)
        faces = video_qc.face_count_at(path, max(0.0, dur / 2))
        if faces == 0 and not talking:
            record("talking-regions", "SKIP",
                   "no face detected (cartoon art — MediaPipe is trained on real "
                   "faces; mouth check inconclusive, not a pass/fail)")
        else:
            record("talking-regions", "PASS",
                   f"{len(talking)} talking regions, {faces} face(s) mid-clip: {talking}")
    except Exception as e:
        record("talking-regions", "SKIP", f"face landmarker unavailable: {e}")

    # OCR / burned-in text — needs tesseract binary
    try:
        import shutil
        if shutil.which("tesseract") is None:
            record("ocr-subtitles", "SKIP", "tesseract binary not installed")
            record("ocr-watermark", "SKIP", "tesseract binary not installed")
        else:
            import ocr
            subs = ocr.subtitle_scan(path)
            record("ocr-subtitles", "PASS" if not subs else "WARN",
                   f"burned-in text hits: {subs[:5]}" if subs else "no burned-in subtitles found")
            wm = ocr.watermark_scan(path)
            if wm:
                record("ocr-watermark", "WARN", f"persistent corner text: {wm}")
            else:
                record("ocr-watermark", "PASS", "no persistent corner watermark text")
    except Exception as e:
        record("ocr-subtitles", "SKIP", f"OCR failed: {e}")


# ---------------------------------------------------------------- image
def gate_image(path):
    ext = os.path.splitext(path)[1].lower()
    if ext in (".png", ".jpg", ".jpeg"):
        record("format-image", "PASS", f"{ext} — page-accepted format")
    elif ext == ".webp":
        record("format-image", "FAIL",
               "webp is NOT page-accepted — convert webp->png first (playbook rule)")
        return
    else:
        record("format-image", "FAIL", f"{ext} is not a page-accepted image format (PNG/JPEG only)")
        return
    try:
        import cv2
        img = cv2.imread(path)
        if img is None:
            record("image-decode", "FAIL", "cv2 could not decode the file")
            return
        h, w = img.shape[:2]
        record("image-decode", "PASS", f"{w}x{h}")
        # face presence is INFO only on cartoon art
        try:
            import video_qc
            import mediapipe as mp
            from mediapipe.tasks.python import vision as mp_vision
            lm = video_qc._landmarker(running_mode=mp_vision.RunningMode.IMAGE)
            mpi = mp.Image(image_format=mp.ImageFormat.SRGB,
                           data=cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
            res = lm.detect(mpi)
            lm.close()
            record("image-faces", "PASS",
                   f"{len(res.face_landmarks)} real-face detection(s) "
                   f"(0 is normal for cartoon art — INFO only)")
        except Exception as e:
            record("image-faces", "SKIP", f"face landmarker unavailable: {e}")
    except ImportError as e:
        record("image-decode", "SKIP", f"missing dep: {e}")


# ---------------------------------------------------------------- mesh
def gate_mesh(path):
    try:
        import mesh_qc
    except ImportError as e:
        record("mesh-qc-import", "SKIP", f"missing dep: {e}")
        return
    try:
        if path.lower().endswith(".glb"):
            r = mesh_qc.audit_glb(path)
        else:
            r = {"file": path, "issues": mesh_qc.audit_obj(path), "stats": {}}
        majors = [m for sev, m in r["issues"] if sev == "major"]
        minors = [m for sev, m in r["issues"] if sev == "minor"]
        if majors:
            record("mesh-audit", "FAIL", f"{len(majors)} major: {majors[:5]}")
        elif minors:
            record("mesh-audit", "WARN", f"{len(minors)} minor: {minors[:5]}")
        else:
            record("mesh-audit", "PASS", f"clean; stats={r['stats']}")
    except Exception as e:
        record("mesh-audit", "FAIL", f"audit crashed: {e}")


def main():
    ap = argparse.ArgumentParser(description="Wizard Gang pre-publish QC gate")
    ap.add_argument("--audio", help="voice render / audio file (.mp3/.wav/.m4a)")
    ap.add_argument("--video", help="clip / reel (.mp4)")
    ap.add_argument("--image", help="still / cover (.png/.jpg; .webp fails on purpose)")
    ap.add_argument("--mesh", help="3D asset (.glb/.obj)")
    ap.add_argument("--expect-voice", default=None,
                    help="expected character voice: static|cipher|sombra|ashes|onyx|kiko|narrator|...")
    ap.add_argument("--ref-dir", default="/home/hatch/workspace/voice-delivery",
                    help="voice reference dir (voice-<char>-*.mp3)")
    ap.add_argument("--out", default=None, help="write JSON report to this path")
    args = ap.parse_args()

    targets = [t for t in (args.audio, args.video, args.image, args.mesh) if t]
    if not targets:
        ap.print_usage(sys.stderr)
        print("need one of --audio/--video/--image/--mesh", file=sys.stderr)
        return 2
    for t in targets:
        if not os.path.exists(t):
            print(f"input not found: {t}", file=sys.stderr)
            return 2

    report = {"gate": "wizard-gang-publish-qc", "inputs": targets,
              "sha256": {t: sha256(t) for t in targets}}
    if args.audio:
        gate_audio(args.audio, args.expect_voice, args.ref_dir)
    if args.video:
        gate_video(args.video, args.expect_voice, args.ref_dir)
    if args.image:
        gate_image(args.image)
    if args.mesh:
        gate_mesh(args.mesh)

    fails = [c for c in CHECKS if c["status"] == "FAIL"]
    warns = [c for c in CHECKS if c["status"] == "WARN"]
    skips = [c for c in CHECKS if c["status"] == "SKIP"]
    report["checks"] = CHECKS
    report["summary"] = {"pass": sum(1 for c in CHECKS if c["status"] == "PASS"),
                         "warn": len(warns), "fail": len(fails),
                         "skip": len(skips)}
    report["verdict"] = "FAIL" if fails else "PASS"
    print(json.dumps(report, indent=1))
    if args.out:
        with open(args.out, "w") as f:
            json.dump(report, f, indent=1)
    print(f"\nVERDICT: {report['verdict']} "
          f"({report['summary']['pass']} pass, {len(warns)} warn, "
          f"{len(fails)} fail, {len(skips)} skip)", file=sys.stderr)
    if skips:
        print("SKIPPED (not passes — see reasons in report): "
              + ", ".join(c["check"] for c in skips), file=sys.stderr)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
