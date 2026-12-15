# AGENTS.md

Project: generate a karaoke music video for the "Git Gud" song (originally from the gitgud.fr website).

## Development method

- We use **TDD** to develop **every** new feature:
  1. Write a failing test that describes the expected behavior.
  2. Run it and confirm it fails for the right reason.
  3. Write the minimum code to make it pass.
  4. Refactor while keeping the tests green.
- No feature code is written without a test written first.

## Delivering changes

Changes are delivered as follows:

1. **A zip file** containing all the files created or edited by the change, each at its correct path relative to the repository root. This applies even if there is only 1 file.
2. **In the chat**, a list of `rm` commands for every file that must be deleted to apply the change (only if there are any), for example:

   ```bash
   rm path/to/obsolete-file.ext
   ```

The person applying the change extracts the zip at the repository root, then runs the `rm` commands.

## Commands

- `npm ci`: install dependencies.
- `npm test`: run the test suite (Node's built-in test runner, tests in `test/`).
- `npm run stills`: render design still frames into `out/stills/` (needs Chromium from Playwright; set `CHROMIUM_PATH` to use another browser binary).

## Project layout

- `assets/gitgud.mp3`: the song.
- `data/lyrics.json`: line timings, copied from the gitgud.fr karaoke page.
- `data/delivery.json`: per-section/line/word vocal delivery (normal, snappy, vibrato, whisper, yell). Placeholder values for now, to be replaced by audio analysis.
- `src/`: pure, tested modules. `lyrics` (tokens + timing), `delivery` (word animation styles), `background` (color cycle of the website), `poop` (emoji rain), `frame` (state of the video at time t), `scene-html` (frame to HTML), `stills` (which moments to showcase).
- `scripts/render-stills.mjs`: renders the stills with Playwright.
- `.github/workflows/generate-still-frames.yml`: manual action producing the `still-frames` artifact.
- `.github/workflows/generate-video.yml`: manual action that will generate the video (not implemented yet, fails on purpose).
