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

## Project layout

- `assets/gitgud.mp3`: the song.
- `.github/workflows/generate-video.yml`: GitHub Action that generates the karaoke video (takes no parameters).
