# Demo video

The source of the 1:57 pitch video, made with [HyperFrames](https://hyperframes.heygen.com). `blindspot/template.tpl` holds the scenes and `blindspot/phrases.json` holds the script, with the time each phrase is spoken.

The media is not in git, so a fresh copy needs these in `blindspot/assets/` first:

- `voice-mix.wav` and, if you want music, `music-mix.wav`. Ours were made with ElevenLabs (voice "Nandan").
- `shots/`: with BlindSpot running, `node capture.mjs http://127.0.0.1:8321`. It resolves one item, so point the server at a spare results folder. It expects Chrome on Windows.
- `gsap.min.js`, and the Anek Latin fonts as `fonts/anek.woff2` and `fonts/anek-ext.woff2`.

Then, inside `blindspot/`:

1. `python build.py` writes `index.html` and the subtitles.
2. `npm run check`, then `npm run render`.
