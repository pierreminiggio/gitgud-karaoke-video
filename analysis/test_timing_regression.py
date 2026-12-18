"""Facts about the song confirmed by ear, checked against the generated data/timing.json.

Sources: Pierre's remarks while watching the video, and his recorded taps (data/taps.json).
Line numbers are 0-based indices into data/lyrics.json; token numbers are 0-based syllables of the line.
Run after `python analysis/analyze.py`.
"""
import json
from pathlib import Path

import pytest

from taps import read_taps, tap_targets
from vocal_analysis import parse_tokens

ROOT = Path(__file__).resolve().parent.parent
TIMING = json.loads((ROOT / 'data' / 'timing.json').read_text())['lines']
LYRICS = json.loads((ROOT / 'data' / 'lyrics.json').read_text())


def token(line, index):
    return TIMING[line]['tokens'][index]


LOUD = 0.55  # peak loudness of a "loud" word (0.78 is the loudest of the song)


# ---------- remarks made while watching the video ----------

def test_0_05_the_good_of_the_second_git_good_is_the_loud_burst_at_4_6():
    good, nxt = token(0, 3), token(0, 4)
    assert good['onset'] == pytest.approx(4.6, abs=0.12)
    assert good['peak'] >= LOUD
    assert nxt['onset'] > 4.9


def test_0_06_the_good_after_git_a_git_a_git_is_the_loud_burst_at_6_66():
    good, nxt = token(0, 9), token(0, 10)
    assert good['onset'] == pytest.approx(6.66, abs=0.12)
    assert good['peak'] >= LOUD
    assert nxt['onset'] > 7.0


def test_0_14_in_line_1_the_good_is_loud_and_the_git_before_it_is_not():
    git, good, nxt = token(1, 8), token(1, 9), token(1, 10)
    assert good['onset'] == pytest.approx(15.1, abs=0.15)  # his tap
    assert good['peak'] >= LOUD
    assert good['end'] - good['onset'] >= 0.4  # not filled too fast
    assert git['delivery'] != 'yell'
    assert nxt['onset'] == pytest.approx(16.45, abs=0.12)
    assert nxt['delivery'] != 'whisper' and nxt['peak'] >= 0.45  # the next Git is fairly loud


def test_0_25_in_line_3_the_git_before_the_loud_one_is_very_quiet():
    quiet, loud = token(3, 6), token(3, 7)
    assert quiet['delivery'] == 'whisper'
    assert loud['peak'] >= LOUD


def test_0_47_the_last_good_of_git_git_good_git_good_is_loud():
    good = token(9, 4)
    assert good['onset'] == pytest.approx(46.8, abs=0.12)
    assert good['peak'] >= LOUD
    assert good['delivery'] != 'whisper'


def test_0_52_the_good_of_the_first_git_good_of_line_10_is_the_loud_burst_at_53_18():
    good = token(10, 1)
    assert good['onset'] == pytest.approx(53.18, abs=0.15)
    assert good['peak'] >= LOUD


# ---------- the recorded taps ----------

def reliable_deviations():
    ignore = json.loads((ROOT / 'data' / 'taps-ignore.json').read_text())
    recorded = json.loads((ROOT / 'data' / 'taps.json').read_text())['lines']
    parsed = [parse_tokens(line['text']) for line in LYRICS]
    taps = read_taps(recorded, [len(p) for p in parsed], ignore)
    deviations = []
    for index, (tokens, line_taps) in enumerate(zip(parsed, taps)):
        main = [(k, t) for k, ((_, parallel), t) in enumerate(zip(tokens, line_taps)) if not parallel]
        for (k, _), target in zip(main, tap_targets([t for _, t in main])):
            if target is not None and target[1] <= 0.15:
                deviations.append((index, k, TIMING[index]['tokens'][k]['onset'] - target[0]))
    return deviations


def test_words_follow_the_reliable_taps():
    deviations = reliable_deviations()
    assert len(deviations) > 200
    far = [d for d in deviations if abs(d[2]) > 0.3]
    assert not far, f'words more than 0.3 s from a reliable tap: {far}'
    close = sum(abs(d[2]) <= 0.15 for d in deviations) / len(deviations)
    assert close >= 0.85


def test_the_missing_git_of_line_31_is_placed_before_the_a_that_follows():
    first, a = token(31, 0), token(31, 1)
    assert LYRICS[31]['text'].startswith('Git-a-Git')
    assert 0.1 <= a['onset'] - first['onset'] <= 0.3  # one step of the fast run, like the other lines


def test_fast_runs_are_evenly_spaced():
    # "Git a Git a Git a Git," then "Good": the same run in lines 28, 29, 30 and 31 (twice)
    for line, first in ((28, 4), (29, 4), (30, 4), (31, 0), (31, 10)):
        tokens = TIMING[line]['tokens']
        onsets = [t['onset'] for t in tokens[first : first + 8]]
        steps = [b - a for a, b in zip(onsets, onsets[1:])]
        assert max(steps) - min(steps) < 0.05, f'line {line}: steps {steps}'
        assert 0.15 <= steps[0] <= 0.3


def test_words_are_in_order_and_have_a_duration():
    previous = 0
    for line in TIMING:
        for t in line['tokens']:
            assert t['end'] > t['onset']
        assert line['tokens'][0]['onset'] >= previous - 0.5
        previous = line['tokens'][0]['onset']
