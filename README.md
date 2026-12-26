# khabar-tutorial

Nepali Excel tutorial reels: a scripted browser session recorded straight to video, Khabar Minute red styling, Sadachbia voice.

Two things live here:

- the machinery copied from `khabar-samvidhan` (`pipeline/`, `kaggle/`, `docs/`, `scheduled/`, `licenses/`, `.github/workflows/`)
- the tutorial system in `tutorial/` (sheet pages, the recorder, the mux scripts, fonts, scenarios)

## Posting is off on purpose

The samvidhan workflows post to TikTok, Facebook, YouTube, Instagram and Threads by themselves. A tutorial series must not land in that feed until pk decides where it goes, so every posting workflow is present but disabled: it sits in `.github/workflows/` with a `.disabled` suffix, which GitHub does not run.

Disabled: `auto-reel.yml`, `tick.yml`, `meta-publish.yml`, `reaction-ig.yml`, `reaction-takedown.yml`, `comments_bot.yml`.
Still active: `reel-build.yml` (build only, no publishing).

Turning posting on is a deliberate act: rename the `.disabled` files back, add the secrets below, and change the schedule if needed. Do not do it without pk saying where the tutorials go.

## Secrets the copied workflows expect

By name only; nothing is stored in this repo:

- `BUFFER_API_KEY`
- `FB_PAGE_TOKEN`
- `GEMINI_API_KEY`
- `IG_TOKEN`
- `KAGGLE_API_TOKEN`
- `THREADS_TOKEN`

`GITHUB_TOKEN` is provided by Actions itself.

## The tutorial format

See `tutorial/README.md`. Short version: a fake-but-faithful Excel window is drawn in HTML, a driver drives Chrome over the DevTools protocol, every keystroke and mouse move is real, frames are captured with timestamps, and the voice is placed against those timestamps afterwards. No screen recording, no accounts, no manual capture.

## Licence

The Mukta font is under the SIL Open Font License; the licence text is in `licenses/Mukta-OFL.txt`. Everything else in `pipeline/`, `kaggle/` and `tutorial/` is this project's own code.
