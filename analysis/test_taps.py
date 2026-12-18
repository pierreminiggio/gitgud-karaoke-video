import pytest

from taps import read_taps, tap_targets


def recorded(*lines):
    """lines: [[syllable start in ms or None, ...], ...] -> the JSON structure of the tapping tool."""
    return [
        {'words': [{'text': 'w', 'syllables': [{'text': 's', 'start': ms, 'end': ms} for ms in line]}]}
        for line in lines
    ]


def test_read_taps_converts_milliseconds_to_seconds_per_token():
    taps = read_taps(recorded([1500, 2500], [4000]), [2, 1])
    assert taps == [[1.5, 2.5], [4.0]]


def test_read_taps_keeps_missing_taps_as_none():
    assert read_taps(recorded([None, 2500]), [2]) == [[None, 2.5]]


def test_read_taps_rejects_a_line_whose_syllables_do_not_match_the_lyrics():
    with pytest.raises(ValueError, match='line 1'):
        read_taps(recorded([1000], [2000, 3000]), [1, 3])


def test_read_taps_ignores_whole_lines_and_single_tokens():
    ignore = {'lines': [1], 'tokens': {'0': [0, 1]}}
    taps = read_taps(recorded([1000, 2000, 3000], [4000, 5000]), [3, 2], ignore)
    assert taps == [[None, None, 3.0], [None, None]]


def test_tap_targets_compensate_for_early_tapping_and_trust_isolated_taps():
    targets = tap_targets([1.0, 2.0], early=0.05)
    assert targets[0] == pytest.approx((1.05, 0.12))
    assert targets[1] == pytest.approx((2.05, 0.12))


def test_tap_targets_trust_less_the_taps_inside_a_fast_bunch():
    # a bunch of taps only 0.1 s apart cannot be real syllable times
    targets = tap_targets([1.0, 1.1, 1.2, 1.3, 2.5], early=0.0)
    sigmas = [s for _, s in targets]
    assert sigmas[0] == pytest.approx(0.15)  # the start of the bunch is still a good guide
    assert sigmas[1] == sigmas[2] == sigmas[3] == pytest.approx(0.35)
    assert sigmas[4] == pytest.approx(0.12)  # the word after the bunch is isolated again


def test_tap_targets_skip_missing_taps_and_ignore_them_when_measuring_gaps():
    targets = tap_targets([None, 1.0, None, 2.0], early=0.0)
    assert targets[0] is None and targets[2] is None
    assert targets[1][1] == pytest.approx(0.12) and targets[3][1] == pytest.approx(0.12)
