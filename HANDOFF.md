# HANDOFF — wizard-gang-voice-pipe

**Last updated: 2026-11-23 (America/New_York).**
**Repo:** `mhvnsnt/wizard-gang-voice-pipe` (PRIVATE), default branch `main`, main tip 8030efc (#8, 2026-11-22).
**Purpose of this file:** any agent that picks up work here reads this FIRST, then the linked docs. It states what we've done, where we're at, and what we're working toward — so the owner can say "go to this repo, pick up the work" and you just know. Update this file in the same PR whenever the state changes (add, don't delete).

## 1. What this repo is

The private voice render pipeline for Wizard Gang. It runs Chatterbox TTS on GitHub Actions free runners (7 GB RAM) because the local VM doesn't have enough memory for inference. You pick a character and a line, the workflow renders it, you download the WAV + MP3 artifact.

Characters and their voice basis: `static` — Enzo Amore (gruff), exaggeration 0.70; `cipher` — Lio Rush (feral), 0.85; `aaron-ruben` — William Carlin (deadpan), 0.50. CFG weight 0.5 for all. Reference WAVs live in `refs/`.

## 2. Where we're at

### DONE
- **This HANDOFF.md landed (2026-11-22, PR #8 merged, 8030efc — main tip).** The repo pickup doc is on main. (CORRECTION: the "voice-pipe tip 8030efc is PR #8, not #7" note — #7 was the Phase 3a QC gate, ee38091; #8 is the handoff landing on top of it.)
- **Pipeline working (since 2026-10-09):** README runbook, `scripts/render_voice.py`, `requirements.txt`, GitHub Actions workflow (`.github/`), `render-queue.json`. Model weights (~3.5 GB) download from HuggingFace `ResembleAI/chatterbox` on first run.
- **Queue work (2026-10-11):** "Queue Onyx H1 TEMP line" — Onyx lines were being queued here.
- **No-data-loss rules (2026-10-14):** merged as PR #4.
- **Phase 3a pre-publish QC gate (2026-11-15, PR #7 merged, `ee38091`).** (This bullet previously said it was the last commit on main — superseded by PR #8, 8030efc, above.)

### IN PROGRESS
- **Open PR #5 (2026-10-17, unmerged):** "law: ANTI-CLOBBER LAW (owner 2026-10-17)", branch `law/anti-clobber-20261017`.
- **Open PR #6 (2026-10-17, unmerged):** "ANTI-CLOBBER LAWS (owner 2026-10-17 — the DXMMII 54k-file wipe)", branch `anti-clobber-laws`.
- Both are stale law-doc PRs, same as the ones sitting open across the other repos. Not mine to merge — owner decision. No voice work is in flight in this repo right now.

### BLOCKED
- Nothing blocked. The pipeline runs on demand; nothing is waiting on it right now.

## 3. What we're working toward

Voices for Wizard Gang on demand: the owner (or a lane) queues a line, the pipe renders it, the take lands in the episode. Wizard Gang canon is the owner's own — Echo copies Cipher, Kiko is the dry observational detective, and the Bill $aber voice references (All 9, Creepin N Lurkin, Hallelujah) are all fine to use. New characters get added by dropping a reference WAV in `refs/`, adding an entry to `CHARACTER_REFS` / `CHARACTER_DEFAULTS` in `scripts/render_voice.py`, and adding the name to the workflow's character choice list.

Note the standing split: Wizard Gang keeps Pipeline One as its base layer with whole-figure motion through video generation, silent clips with voices laid in post. This pipe is the voice half of that.

## 4. Standing rules that apply here

- **Branch → PR → merge, always.** Never push to main directly. Add-only, zero-conflict PRs, no force pushes.
- **Checkpoint-and-save law:** CHECKPOINT.md first, update after every step; the repo is the save; resume, never restart.
- **No-temp-storage law:** nothing in /tmp or any wipeable location, ever. Everything goes straight into the repo or a durable folder the second it exists.
- **Real-source-only:** voices render from the real reference WAVs in `refs/`, never from a fresh prompt or a guess at the voice.
- **Owner's word on permission stands:** the voice bases here are his confirmed references. Never make him re-prove consent per character or per ask.
- **Never kill in-progress work.** A render run takes 15–30 min on CPU — never cancel a running workflow without his say-so.

## 5. Key files and paths

| What | Where |
|---|---|
| How to render a line | `README.md` (Actions → Voice Render → Run workflow) |
| Render script + character defaults | `scripts/render_voice.py` (`CHARACTER_REFS`, `CHARACTER_DEFAULTS`) |
| Reference voices | `refs/` |
| Render queue | `render-queue.json` |
| Agent rules | `AGENTS.md`, `WORKING-METHOD.md`, `docs/` |
| Workflow | `.github/` |

## 6. Open decisions needing the owner

- **Open PRs #5 and #6 (anti-clobber laws):** merge, close, or leave? His call.
- **New characters:** any new voice (beyond static / cipher / aaron-ruben) needs his reference audio and his say-so on the voice basis — never pick one in a lane.

## 7. How to pick up

1. Read this HANDOFF.md first, then `README.md`.
2. To render a line: GitHub → Actions → Voice Render → Run workflow; fill in `character` (static / cipher / aaron-ruben), `text`, leave exaggeration / cfg_weight blank for the character default, `label` for the take name. Wait ~15–30 min, download the `voice-<character>-<label>` artifact (WAV + MP3).
3. Local test only: `pip install -r requirements.txt`, then `python scripts/render_voice.py --character static --text "STEP UP!!!" --out /tmp/test.wav` — local is for testing, Actions is for real renders (the VM can't hold the model).
4. Land work branch → PR → merge, add-only.
5. Update this HANDOFF.md in the same PR when the state changes.
