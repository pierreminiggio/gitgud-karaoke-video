import numpy as np
import pytest

from vocal_analysis import (
    attack_candidates,
    find_anchors,
    align_tokens,
    spread_shared,
    token_ends,
    measure_wobble,
    classify_token,
    analyze_envelope,
)

DT = 0.01


def silence(seconds):
    return np.zeros(int(seconds / DT))


def add_burst(env, t0, peak, decay=0.15):
    """Sharp attack (2 frames) followed by an exponential decay."""
    i0 = int(t0 / DT)
    n = len(env) - i0
    tail = peak * np.exp(-np.arange(n) * DT / decay)
    tail[0] *= 0.3
    env[i0:] = np.maximum(env[i0:], tail)
    return env


# ---------- attack candidates ----------

def test_attack_candidates_find_sharp_attacks():
    env = silence(4)
    for t0 in (0.5, 1.0, 1.6):
        add_burst(env, t0, 0.6)
    times, strengths = attack_candidates(env, DT)
    assert len(times) == 3
    for found, expected in zip(times, (0.5, 1.0, 1.6)):
        assert abs(found - expected) < 0.04
    assert all(s > 0.4 for s in strengths)


def test_attack_candidates_ignore_slow_swells_and_noise():
    env = silence(5)
    ramp = np.linspace(0, 0.6, 40)  # 0.4 s swell: a vibrato bump, not a syllable attack
    env[300:340] = ramp
    env[340:380] = ramp[::-1]
    add_burst(env, 2.2, 0.03)  # far too quiet to be a real syllable
    times, _ = attack_candidates(env, DT)
    assert len(times) == 0


# ---------- anchors ----------

def test_find_anchors_first_attack_at_or_after_line_time_minus_margin():
    cands = np.array([1.84, 2.5, 136.69, 136.95])
    assert find_anchors([0.0, 136.7], cands) == [1.84, 136.69]


# ---------- alignment ----------

def test_align_tokens_skips_weak_spurious_candidates():
    cands = np.array([0.5, 1.0, 1.5, 1.8, 3.0, 3.5])
    strengths = np.array([2, 2, 2, 0.3, 2, 2])
    onsets = align_tokens([3, 2], [0.5, 3.0], cands, strengths)
    assert onsets == [[0.5, 1.0, 1.5], [3.0, 3.5]]


def test_align_tokens_keeps_the_strongest_attacks_when_there_are_too_many():
    cands = np.array([0.5, 1.0, 1.2, 1.5, 3.0])
    strengths = np.array([2, 2, 0.6, 2, 2])
    onsets = align_tokens([3, 1], [0.5, 3.0], cands, strengths)
    assert onsets[0] == [0.5, 1.0, 1.5]


def test_align_tokens_shares_an_attack_when_a_line_has_too_few():
    cands = np.array([0.5, 1.5, 3.0])
    strengths = np.array([2, 2, 2])
    onsets = align_tokens([3, 1], [0.5, 3.0], cands, strengths)
    assert len(onsets[0]) == 3
    assert len(set(onsets[0])) == 2  # one attack is shared by two tokens


def test_align_tokens_never_crosses_the_next_line_anchor():
    cands = np.array([0.5, 1.0, 3.0, 3.5])
    strengths = np.array([2, 2, 2, 2])
    onsets = align_tokens([2, 2], [0.5, 3.0], cands, strengths)
    assert max(onsets[0]) < 3.0 and min(onsets[1]) >= 3.0


def test_spread_shared_distributes_tokens_sharing_an_attack():
    assert spread_shared([0.5, 0.5, 0.5, 2.0], limit=3.0) == pytest.approx([0.5, 1.0, 1.5, 2.0])
    assert spread_shared([2.0, 2.0], limit=3.0) == pytest.approx([2.0, 2.5])
    assert spread_shared([1.0, 2.0], limit=3.0) == [1.0, 2.0]


# ---------- token ends ----------

def test_token_end_is_the_release_of_the_sound():
    env = silence(4)
    add_burst(env, 1.0, 0.6, decay=0.15)
    add_burst(env, 3.0, 0.6, decay=0.15)
    ends = token_ends([1.0, 3.0], env, DT)
    assert 1.15 < ends[0] < 1.5  # sound is released well before the next syllable
    assert ends[0] < 3.0


def test_token_end_is_capped_by_the_next_onset():
    env = silence(3)
    add_burst(env, 1.0, 0.6, decay=1.0)  # long ringing tail
    ends = token_ends([1.0, 1.3], env, DT)
    assert ends[0] <= 1.3 + 1e-9
    assert ends[1] > 1.3


def test_token_end_respects_a_minimum_duration():
    env = silence(2)
    add_burst(env, 1.0, 0.1, decay=0.01)
    assert token_ends([1.0], env, DT)[0] >= 1.08 - 1e-9


# ---------- wobble (vibrato) ----------

def test_measure_wobble_detects_a_6hz_wobble():
    t = np.arange(0, 1.0, DT)
    seg = 0.4 * (1 + 0.4 * np.sin(2 * np.pi * 6 * t))
    depth, hz = measure_wobble(seg, DT)
    assert depth > 0.2
    assert abs(hz - 6) < 0.7


def test_measure_wobble_sees_nothing_in_a_steady_decay():
    t = np.arange(0, 1.0, DT)
    depth, _ = measure_wobble(0.6 * np.exp(-t / 0.6), DT)
    assert depth < 0.1


# ---------- delivery classification ----------

def test_classify_token_priorities():
    base = dict(dur=0.3, peak_rel=0.7, attack=1.0, wobble_depth=0.0, wobble_hz=0.0)
    assert classify_token(**base) == 'normal'
    assert classify_token(**{**base, 'peak_rel': 1.0}) == 'yell'
    assert classify_token(**{**base, 'peak_rel': 0.4}) == 'whisper'
    assert classify_token(**{**base, 'attack': 2.2, 'dur': 0.2}) == 'snappy'
    assert classify_token(**{**base, 'attack': 2.2, 'dur': 0.9}) == 'normal'
    wobbly = {**base, 'dur': 0.8, 'wobble_depth': 0.3, 'wobble_hz': 6.0}
    assert classify_token(**wobbly) == 'vibrato'
    assert classify_token(**{**wobbly, 'peak_rel': 1.0}) == 'vibrato'


def test_classify_token_ignores_wobble_outside_the_vibrato_band_or_when_short():
    base = dict(dur=0.8, peak_rel=0.7, attack=1.0, wobble_depth=0.3, wobble_hz=6.0)
    assert classify_token(**{**base, 'wobble_hz': 2.0}) == 'normal'
    assert classify_token(**{**base, 'dur': 0.3}) == 'normal'


# ---------- end to end on a synthetic envelope ----------

def test_analyze_envelope_end_to_end():
    env = silence(6)
    add_burst(env, 0.5, 0.8)
    add_burst(env, 1.2, 0.3)
    add_burst(env, 3.2, 0.6)
    lines = [{'time': 0.0, 'text': 'Git Good'}, {'time': 3.0, 'text': 'Good'}]
    timing = analyze_envelope(lines, env, DT)
    assert [len(l['tokens']) for l in timing['lines']] == [2, 1]
    tokens = [t for l in timing['lines'] for t in l['tokens']]
    for token, expected in zip(tokens, (0.5, 1.2, 3.2)):
        assert abs(token['onset'] - expected) < 0.05
        assert token['end'] > token['onset']
        assert set(token) >= {'onset', 'end', 'peak', 'attack', 'wobble', 'delivery'}
    assert tokens[0]['delivery'] == 'yell'
    assert tokens[1]['delivery'] == 'whisper'
    assert tokens[0]['onset'] < tokens[1]['onset'] < tokens[2]['onset']
