"""Facts about the song confirmed by ear (Pierre watching the video). They must hold for data/timing.json.

Line numbers are 0-based indices into data/lyrics.json; token numbers are 0-based syllables of the line.
Run after `python analysis/analyze.py`.
"""
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
TIMING = json.loads((ROOT / 'data' / 'timing.json').read_text())


def token(line, index):
    return TIMING['lines'][line]['tokens'][index]


LOUD = 0.55  # peak loudness of a "loud" word (0.78 is the loudest of the song)


def test_0_05_second_good_of_line_0_is_the_loud_burst_at_4_6():
    good, nxt = token(0, 3), token(0, 4)
    assert good['onset'] == pytest.approx(4.6, abs=0.12)
    assert good['peak'] >= LOUD
    assert nxt['onset'] > 4.9


def test_0_06_good_after_git_a_git_a_git_is_the_loud_burst_at_6_67():
    good, nxt = token(0, 9), token(0, 10)
    assert good['onset'] == pytest.approx(6.67, abs=0.12)
    assert good['peak'] >= LOUD
    assert nxt['onset'] > 7.0


def test_0_14_the_good_of_line_1_is_the_loud_burst_at_16_45_and_the_git_before_is_not_loud():
    good, git = token(1, 9), token(1, 8)
    assert good['onset'] == pytest.approx(16.45, abs=0.12)
    assert good['peak'] >= LOUD
    assert git['onset'] < 16.2  # the fast "git a git a git" run is finished before the Good
    assert git['delivery'] != 'yell'
    assert token(1, 10)['delivery'] != 'whisper'  # the next Git is fairly loud too, not low volume
    assert token(1, 10)['peak'] >= 0.4


def test_0_25_the_last_git_before_the_loud_one_is_quiet_in_line_3():
    quiet, loud = token(3, 6), token(3, 7)
    assert quiet['delivery'] != 'yell'
    assert loud['peak'] > quiet['peak'] + 0.1


def test_0_47_the_good_of_git_git_good_is_loud_in_line_9():
    good = token(9, 2)
    assert good['peak'] >= LOUD
    assert good['delivery'] != 'whisper'
    assert token(9, 4)['peak'] >= LOUD  # the second Good of "git good" too


def test_0_52_the_first_good_of_line_10_comes_with_the_loud_burst_at_53_18():
    good = token(10, 1)
    assert good['onset'] == pytest.approx(53.18, abs=0.15)
    assert good['peak'] >= LOUD


def test_words_are_in_order_and_inside_the_song():
    previous = 0
    for line in TIMING['lines']:
        for t in line['tokens'][:1]:
            assert t['onset'] >= previous - 0.5
            previous = t['onset']
        for t in line['tokens']:
            assert t['end'] > t['onset']
