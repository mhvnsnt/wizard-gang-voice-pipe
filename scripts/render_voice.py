#!/usr/bin/env python3
"""Generic Chatterbox TTS voice render for Wizard Gang.

Usage:
    python scripts/render_voice.py \
        --character static \
        --text "Ayo! You see that fire?" \
        --exaggeration 0.7 \
        --cfg-weight 0.5 \
        --out /tmp/static-line.wav

Characters and their reference audio:
    static      - Enzo Amore gruff ref (refs/static-ref.wav)
    cipher      - Lio Rush feral ref (refs/cipher-ref.wav)
    aaron-ruben - William Carlin podcast ref (refs/aaron-ruben-ref.m4a)
    narrator    - Bill $aber VO ref (refs/billsaber-ref.wav)
    onyx        - TEMP soft-spoken young woman ref (refs/onyx-ref.wav, CREMA-D 1073)

Model weights download automatically from HuggingFace (ResembleAI/chatterbox)
on first run (~3.5GB). Cached in ~/.cache/huggingface for subsequent runs.
"""
import argparse
import sys
from pathlib import Path

import torch
import torchaudio as ta

REPO_ROOT = Path(__file__).resolve().parent.parent

CHARACTER_REFS = {
    "static": REPO_ROOT / "refs" / "static-ref.wav",
    "cipher": REPO_ROOT / "refs" / "cipher-ref.wav",
    "aaron-ruben": REPO_ROOT / "refs" / "aaron-ruben-ref.m4a",
    "narrator": REPO_ROOT / "refs" / "billsaber-ref.wav",
    "onyx": REPO_ROOT / "refs" / "onyx-ref.wav",
    "jerome": REPO_ROOT / "refs" / "jerome-ref.wav",
}

# Default render params per character (tuned by owner)
CHARACTER_DEFAULTS = {
    "static": {"exaggeration": 0.70, "cfg_weight": 0.5},
    "cipher": {"exaggeration": 0.85, "cfg_weight": 0.5},
    "aaron-ruben": {"exaggeration": 0.50, "cfg_weight": 0.5},
    "narrator": {"exaggeration": 0.50, "cfg_weight": 0.7},
    "onyx": {"exaggeration": 0.35, "cfg_weight": 0.5},
    "jerome": {"exaggeration": 0.70, "cfg_weight": 0.5},
}


def main():
    parser = argparse.ArgumentParser(description="Render Wizard Gang voice line")
    parser.add_argument("--character", required=True, choices=list(CHARACTER_REFS),
                        help="Character to render")
    parser.add_argument("--text", required=True, help="Line to speak")
    parser.add_argument("--exaggeration", type=float, default=None,
                        help="Exaggeration factor (default per character)")
    parser.add_argument("--cfg-weight", type=float, default=None,
                        help="CFG weight (default per character)")
    parser.add_argument("--out", required=True, help="Output WAV path")
    args = parser.parse_args()

    defaults = CHARACTER_DEFAULTS[args.character]
    exaggeration = args.exaggeration if args.exaggeration is not None else defaults["exaggeration"]
    cfg_weight = args.cfg_weight if args.cfg_weight is not None else defaults["cfg_weight"]

    ref = CHARACTER_REFS[args.character]
    if not ref.exists():
        print(f"FATAL: missing reference audio: {ref}", file=sys.stderr)
        sys.exit(1)

    # Workaround: perth watermarker is broken in some versions
    # Mock it with a no-op that has apply_watermark method
    import sys
    from unittest.mock import MagicMock
    mock_wm = MagicMock()
    mock_wm.apply_watermark.side_effect = lambda wav, sample_rate=None, **kw: wav
    mock_perth = MagicMock()
    mock_perth.PerthImplicitWatermarker.return_value = mock_wm
    sys.modules['perth'] = mock_perth
    
    from chatterbox.tts import ChatterboxTTS

    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"Loading ChatterboxTTS (ResembleAI/chatterbox) on {device}...", flush=True)
    model = ChatterboxTTS.from_pretrained(device=device)

    print(f"=== {args.character}: {args.text!r}", flush=True)
    print(f"    exaggeration={exaggeration}, cfg_weight={cfg_weight}", flush=True)
    wav = model.generate(
        args.text,
        audio_prompt_path=str(ref),
        exaggeration=exaggeration,
        cfg_weight=cfg_weight,
    )

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    ta.save(str(out_path), wav, model.sr, encoding="PCM_S", bits_per_sample=16)

    duration = wav.shape[-1] / model.sr
    peak = float(wav.abs().max())
    print(f"Wrote {out_path} ({duration:.2f}s, {model.sr} Hz, peak {peak:.3f})", flush=True)

    if peak < 0.01:
        print("WARNING: output is nearly silent!", file=sys.stderr)


if __name__ == "__main__":
    main()
