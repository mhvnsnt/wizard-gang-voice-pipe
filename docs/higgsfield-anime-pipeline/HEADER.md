# wizard-gang-voice-pipe — studio-tooling (voice/TTS for Wizard Gang)

Copy this whole `pack/` folder into the show repo. Then replace the two
placeholders above, in this file only:

- `wizard-gang-voice-pipe` — the name of the repo this pack now lives in.
- `studio-tooling (voice/TTS for Wizard Gang)` — the class of that show: `2D-only`, `3D-only`, or `2D + 3D`
  (both versions, kept separate).

Nothing else in the pack names a specific repo or show. Every other file
works as-is in any show repo.

Class reminder:

- **2D-only** — use `ROUTE_2D.md`. Generated video is a 2D-route tool.
- **3D-only** — use `ROUTE_3D.md`. Generated video is previz / reference /
  inserts only. Final shots are real 3D models and rigs.
- **2D + 3D** — use both routes, as two separate versions of the show.
  Never merge them unless the owner says to merge them.

Classification note (2026-12-16, from actual README/tree): Chatterbox TTS pipeline. Video pipeline copy for episode assembly timing/dialogue mapping; audio route unchanged.
