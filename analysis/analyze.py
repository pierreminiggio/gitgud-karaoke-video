"""Analyze the isolated vocals: writes data/timing.json and diagnostic images in out/analysis/.

Usage (from the repository root): python analysis/analyze.py
"""
import json
import sys
from pathlib import Path

import librosa
import numpy as np
import matplotlib

matplotlib.use('Agg')
import matplotlib.pyplot as plt

sys.path.insert(0, str(Path(__file__).parent))
from taps import read_taps, tap_targets  # noqa: E402
from vocal_analysis import analyze_vocals, parse_tokens, rms_envelope, track_beats  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
VOCALS = ROOT / 'assets' / 'gitgud_voices.flac'
MIX = ROOT / 'assets' / 'gitgud.mp3'
LYRICS = ROOT / 'data' / 'lyrics.json'
TIMING = ROOT / 'data' / 'timing.json'
PINS = ROOT / 'data' / 'timing-pins.json'
TAPS = ROOT / 'data' / 'taps.json'
TAPS_IGNORE = ROOT / 'data' / 'taps-ignore.json'
OUT = ROOT / 'out' / 'analysis'

COLORS = {'normal': '#555555', 'snappy': '#e08000', 'vibrato': '#1a8f1a', 'whisper': '#2a6fdb', 'yell': '#d01010'}
LINES_PER_IMAGE = 5


def diagnostics(lines, timing, rms, dt):
    OUT.mkdir(parents=True, exist_ok=True)
    words = [w for line in lines for w in line['text'].replace('-', ' ').split()]
    offsets = [0]
    for line in timing['lines']:
        offsets.append(offsets[-1] + len(line['tokens']))
    for first in range(0, len(lines), LINES_PER_IMAGE):
        last = min(first + LINES_PER_IMAGE, len(lines)) - 1
        tokens = [t for l in timing['lines'][first : last + 1] for t in l['tokens']]
        start, stop = tokens[0]['onset'] - 1.0, tokens[-1]['end'] + 1.0
        a, b = max(0, int(start / dt)), min(len(rms), int(stop / dt))
        times = [i * dt for i in range(a, b)]
        fig, ax = plt.subplots(figsize=(24, 6))
        ax.plot(times, rms[a:b], color='black', lw=0.8)
        k = offsets[first]
        for token in tokens:
            color = COLORS[token['delivery']]
            ax.axvspan(token['onset'], token['end'], color=color, alpha=0.18)
            ax.axvline(token['onset'], color=color, lw=1.2)
            ax.text(token['onset'], 0.78 - 0.06 * (k % 3), words[k], color=color, fontsize=9)
            k += 1
        for i in range(first, last + 1):
            ax.axvline(lines[i]['time'], color='blue', ls=':')
            ax.text(lines[i]['time'], 0.83, f'L{i}', color='blue')
        ax.set_xlim(start, stop)
        ax.set_ylim(0, 0.88)
        ax.set_title(f'Lines {first}-{last}   ' + '  '.join(f'{n}={c}' for n, c in COLORS.items()))
        fig.tight_layout()
        fig.savefig(OUT / f'lines-{first:02d}-{last:02d}.png', dpi=60)
        plt.close(fig)


def load_targets(lines):
    """Tap targets of the main-voice words of every line (the layered voice has no usable taps)."""
    if not TAPS.exists():
        return {}
    ignore = json.loads(TAPS_IGNORE.read_text()) if TAPS_IGNORE.exists() else {}
    parsed = [parse_tokens(line['text']) for line in lines]
    taps = read_taps(json.loads(TAPS.read_text())['lines'], [len(p) for p in parsed], ignore)
    targets = {}
    for index, (tokens, line_taps) in enumerate(zip(parsed, taps)):
        main_taps = [t for (_, parallel), t in zip(tokens, line_taps) if not parallel]
        targets[index] = tap_targets(main_taps)
    return targets


def main():
    lines = json.loads(LYRICS.read_text())
    y, sr = librosa.load(VOCALS, sr=22050, mono=True)
    mix, _ = librosa.load(MIX, sr=22050, mono=True)
    beats = track_beats(mix, sr)
    print(f'Beats: {len(beats)} (tempo about {60 / float(np.median(np.diff(beats))):.1f} BPM)')
    rms, dt = rms_envelope(y, sr)
    pins = json.loads(PINS.read_text())['pins'] if PINS.exists() else []
    print(f'Pins: {len(pins)}')
    targets = load_targets(lines)
    print(f'Lines with taps: {sum(1 for t in targets.values() if any(x is not None for x in t))}')
    timing = analyze_vocals(lines, y, sr, beats, pins, targets)
    timing['source'] = VOCALS.name
    TIMING.write_text(json.dumps(timing, indent=1) + '\n')
    counts = {}
    for line in timing['lines']:
        for token in line['tokens']:
            counts[token['delivery']] = counts.get(token['delivery'], 0) + 1
    print('Deliveries:', counts)
    diagnostics(lines, timing, rms, dt)
    print(f'Wrote {TIMING} and diagnostics in {OUT}')


if __name__ == '__main__':
    main()
