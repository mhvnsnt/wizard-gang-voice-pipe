# Wizard Gang Voice Pipe

Private voice render pipeline. Runs Chatterbox TTS on GitHub Actions free runners
(7GB RAM) because the local VM doesn't have enough memory for inference.

## How to render a voice line

1. Go to the repo on GitHub → **Actions** → **Voice Render** → **Run workflow**.
2. Fill in:
   - **character**: `static`, `cipher`, or `aaron-ruben`
   - **text**: the line to speak (e.g. `STEP UP!!!`)
   - **exaggeration** / **cfg_weight**: blank = character default
   - **label**: short name for this take (e.g. `ep02-l1`)
3. Wait for the run to finish (~15-30 min on CPU).
4. Download the **voice-\<character\>-\<label\>** artifact — contains WAV + MP3.

## Character defaults

| Character | Voice basis | Exaggeration | CFG weight |
|-----------|-------------|--------------|------------|
| static | Enzo Amore (gruff) | 0.70 | 0.5 |
| cipher | Lio Rush (feral) | 0.85 | 0.5 |
| aaron-ruben | William Carlin (deadpan) | 0.50 | 0.5 |

## Adding a character

1. Drop the reference WAV in `refs/<name>-ref.wav`.
2. Add an entry to `CHARACTER_REFS` and `CHARACTER_DEFAULTS` in `scripts/render_voice.py`.
3. Add the name to the workflow's `character` choice list.

## Local testing

```bash
pip install -r requirements.txt
python scripts/render_voice.py --character static --text "STEP UP!!!" --out /tmp/test.wav
```

Model weights (~3.5GB) download from HuggingFace `ResembleAI/chatterbox` on first run.
