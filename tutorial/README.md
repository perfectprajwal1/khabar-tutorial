# Tutorial system

How a Khabar Minute Excel tutorial is made, and how to add the next formula.

## What it is

A 45-55 second vertical video (1080x1920, 30 fps). Top of the frame is a drawn Excel window; the sheet is HTML, not a screenshot of real Excel. Below it is the caption band, then a reserved face slot. A driver drives Chrome over the DevTools protocol: real clicks, real keystrokes, real fill-handle drags. Frames are captured with timestamps, the voice is placed against those timestamps, and click and typing sounds are synthesised.

Nothing here records a screen, signs into an account, or needs a human at the keyboard.

## Files

| File | What it does |
| --- | --- |
| `ep01.html` | Episode 01 page: CONCATENATE. The sheet, the styling, the captions, the explain card, the end card, and the page API the driver calls. |
| `ep02.html` | Episode 02 page: VLOOKUP. Same page with different data, columns, captions and cards, plus the face slot at 85 percent scale. |
| `driver.mjs` | Launches Chrome, runs a scenario, captures frames, writes `rec/meta.json` (frame timestamps plus the wall-clock mark of every step). |
| `scenarios/ep02.json` | The step list for one episode: sleep, move, click, type, key, drag, eval, each with an optional mark name. |
| `assemble.py` | Turns captured frames into a constant 30 fps video by nearest-frame mapping, upscales to 1080x1920. |
| `make_audio.py` | Synthesises the click and typing track from the marks in `meta.json`. |
| `mux2.py` | Places the voice WAVs at their marks, ducks the effects, writes the final mp4. |
| `shot.mjs` | Single still of a page, for checking a layout change without recording. |
| `fonts/` | Mukta (SIL OFL, see `../licenses/Mukta-OFL.txt`) with a local `@font-face` sheet. |

## Run it

```bash
npm install                      # chrome-remote-interface
node driver.mjs ep02.html scenarios/ep02.json ./rec
python3 assemble.py ./rec vlookup
python3 make_audio.py ./rec vlookup
python3 mux2.py ./rec vlookup      # needs the voice WAVs, see below
```

`rec/meta.json` is the contract between the steps and the voice: every mark is a wall-clock time, and `mux2.py` converts it to video time by subtracting the first frame's timestamp. Never hand-edit the timings in the mux step; move the sleep in the scenario and re-record instead.

## Adding the next formula

Before anything else, read [CARD-SPEC.md](CARD-SPEC.md). It is pk's approved spec for this
lane: the frame and its zones, the card inside the sheet panel, the palette and contrast, the
caption clock, the eight script slots and the language rules, and the list of things that must
not change between episodes. A new episode that does not pass that checklist does not get shown.

1. Copy `ep02.html` to `ep03.html`. Keep the CSS and the script; change four blocks: the `DATA` table, the `COLS` widths, the `CAPTIONS` array, and the two cards (`#anatomy`, `#endcard`). Change the headline and the `TUTORIAL 0N` tag.
2. If the formula is not CONCATENATE or VLOOKUP, add it to the small evaluator: `parseTerm` dispatches function names, `vlookup()` is the model to copy. Absolute references (`$A$2`) are handled by `shiftRefs`, which must not shift them when a formula is filled down.
3. Write `scenarios/ep03.json`: a sleep for the intro, then click and type the formula, a hold while the explain card is up, a drag for the fill, one beat per teaching point, and a hold for the end card. Put a `mark` on every step the voice has to land on.
4. Record, then read the marks out of `rec/meta.json` and write the six voice lines so each fits its slot. Send the lines with the slots; the voice comes back as one WAV per line.
5. Mux, then check two frames by eye: the explain card and the fill step. The card must not spill out of the sheet panel, and no cell text may be clipped.

## Rules that keep it looking right

- Captions are HTML, so `<b>` and `<code>` work; keep a sentence to two lines at 40 px.
- The explain card sits inside the sheet panel. If a card grows, shrink the card, not the sheet.
- Long formulas clip inside their cell (the cell is a flex item with `min-width: 0`); never let a cell widen and push the columns.
- The voice is never time-stretched. If a line does not fit, lengthen the sleep and re-record; the video is cheap, the voice is not.
- The planner sets the pace, not a guessed hold: each line starts 0.35 s after the previous one ends, and the last beat stops 0.5 s after the final word, so the reel never sits in dead air. `hold` in an episode spec now only sizes a beat that has no line; when a beat's own actions outlast its line, that beat grows and the next line follows. Caption windows are re-timed with the lines on every plan, so the band cannot drift from the voice.
- The face slot in `ep02.html` is 918x660 at x 81, y 1160. A 496-square clip centred in it sits at x 292, y 1332. Keep the slot empty until a lip-synced clip exists.

## The face band (added 26 Dec 2026)

Every episode now carries pk's lip-synced face in the slot at x 81, y 1160, 918x660.

1. `make_voice.py` writes one WAV per line on the reels' own voice route: gemini-2.5-flash-preview-tts, voice Sadachbia, one request per line, a `[DELIVERY ONLY, DO NOT SPEAK: ...]` direction in front of the Nepali text. The key is read from a private file, never printed. `scenarios/<ep>.voice.json` holds the lines and the slot each must fit; a line that runs long is shortened, never stretched.
2. The build places those WAVs at their marks and writes `voice/<ep>-narration.wav`, one continuous track. The same track feeds the band and the final mux, so the mouth and the picture share a clock.
3. `push_lipsync.py` pushes the tutorial's own notebook, `prajwalkarkipk/khabar-tutorial-lipsync` (private, GPU, SoulX-FlashHead, the same route the news reels use), with the studio still and that narration. It refuses to push while a session is queued or running. One GPU job at a time.
4. `push_lipsync.py collect` fetches `esrgan_strip_1080x960.mp4`; `compose_band.py` scales it uniformly to 918 wide (918x816), centre-crops to 660, rounds the slot's 18 px corners, lays it in, and mixes the narration with the click track.

`scripts/build_episode.py <ep>` runs all of it from the repo alone: `--no-band` stops after the narration, `--band push` starts the render, `--band collect` finishes the video. Episode definitions live in `episodes/<ep>.json`; the voice WAVs are committed under `voice/` so a fresh clone rebuilds the same video without regenerating the voice.

## Publishing

`scripts/publish_episode.py` hosts the finished mp4 on this repo's GitHub Pages site (the `reels` branch) and posts it to TikTok and YouTube through Buffer, Instagram Reels and the Facebook Page through Meta, and Threads when a token exists. Each channel is reported separately; one refusal never hides another channel's result. It refuses an episode already in `assets/posted.json`. Repo secrets: `BUFFER_API_KEY`, `IG_TOKEN`, `FB_PAGE_TOKEN`, optionally `THREADS_TOKEN`. Nothing posts without pk's word, one tutorial a day.
