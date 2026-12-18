import numpy as np
import pytest

from vocal_analysis import (
    attack_candidates,
    find_anchors,
    parse_tokens,
    beat_grid,
    estimate_grid_offset,
    align_tokens_grid,
    place_parallel,
    hiband_attacks,
    bump_candidates,
    rms_envelope,
    token_kind,
    slot_loudness_rise,
    merge_consonant_vowel,
    tap_anchors,
    regularize_bunches,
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


# ---------- tokens ----------

def test_parse_tokens_marks_parenthesised_words_as_a_parallel_voice():
    tokens = parse_tokens('Git (pue la merde), Good')
    assert [t for t, _ in tokens] == ['Git', '(pue', 'la', 'merde),', 'Good']
    assert [p for _, p in tokens] == [False, True, True, True, False]


def test_parse_tokens_splits_hyphenated_syllables():
    assert parse_tokens('Git-a-Git') == [('Git', False), ('a', False), ('Git', False)]


# ---------- beat grid ----------

def test_beat_grid_has_four_slots_per_beat_with_priors():
    times, prior = beat_grid(np.array([0.0, 0.5, 1.0]))
    assert times[:8] == pytest.approx([0, 0.125, 0.25, 0.375, 0.5, 0.625, 0.75, 0.875])
    assert prior[0] < prior[2] < prior[1]  # on the beat < eighth note < sixteenth


def test_estimate_grid_offset_finds_a_constant_lag():
    beats = np.arange(0, 20, 0.5)
    attacks = np.concatenate([beats[:30] + 0.02, beats[:30] + 0.25 + 0.02])
    assert estimate_grid_offset(attacks, beats) == pytest.approx(0.02, abs=0.005)


# ---------- grid alignment ----------

GRID = beat_grid(np.arange(0, 6, 0.5))


def test_align_grid_puts_soft_syllables_on_their_grid_slot():
    # the 4th syllable (1.25 s) has no attack at all: it must still get its slot
    times = np.array([0.5, 0.75, 1.0, 1.5])
    strengths = np.array([2.0, 2.0, 2.0, 2.0])
    onsets = align_tokens_grid([5], [0.5], times, strengths, *GRID)
    assert onsets == [pytest.approx([0.5, 0.75, 1.0, 1.25, 1.5])]


def test_align_grid_uses_the_real_attack_time_when_there_is_one():
    times = np.array([0.52, 0.75])
    onsets = align_tokens_grid([2], [0.52], times, np.array([2.0, 2.0]), *GRID)
    assert onsets[0] == pytest.approx([0.52, 0.75])


def test_align_grid_keeps_lines_apart_and_in_order():
    times = np.array([0.5, 0.75, 3.0, 3.25])
    onsets = align_tokens_grid([2, 2], [0.5, 3.0], times, np.array([2.0] * 4), *GRID)
    assert onsets[0] == pytest.approx([0.5, 0.75])
    assert onsets[1] == pytest.approx([3.0, 3.25])


def test_align_grid_prefers_strong_attacks_over_weak_candidates():
    times = np.array([0.5, 0.75, 1.0])
    strengths = np.array([2.0, 0.3, 2.0])
    onsets = align_tokens_grid([2], [0.5], times, strengths, *GRID)
    assert onsets[0] == pytest.approx([0.5, 1.0])


def test_align_grid_survives_a_line_with_more_tokens_than_slots():
    times = np.array([0.5])
    onsets = align_tokens_grid([6], [0.5], times, np.array([2.0]), *GRID)
    assert len(onsets[0]) == 6
    assert onsets[0] == sorted(onsets[0])


# ---------- parallel voice ----------

def test_place_parallel_spreads_the_parenthesised_words_over_the_host_word():
    tokens = parse_tokens('Git (pue la merde)')
    placed = place_parallel(tokens, main_onsets=[10.0], main_ends=[11.5])
    onsets = [t['onset'] for t in placed]
    ends = [t['end'] for t in placed]
    assert onsets[0] == 10.0  # the host word starts together with the layered voice
    assert onsets[1] == pytest.approx(10.0)
    assert onsets[2] == pytest.approx(10.5)
    assert onsets[3] == pytest.approx(11.0)
    assert ends[3] == pytest.approx(11.5)


def test_place_parallel_uses_a_minimum_span_for_short_host_words():
    tokens = parse_tokens('Git (pue la merde)')
    placed = place_parallel(tokens, main_onsets=[10.0], main_ends=[10.2])
    assert placed[3]['end'] - placed[1]['onset'] == pytest.approx(0.45)


# ---------- extra attack sources (need audio) ----------

def _tone(seconds, sr=22050, hz=150):
    t = np.arange(int(seconds * sr)) / sr
    return t, 0.3 * np.sin(2 * np.pi * hz * t)


def test_hiband_attacks_find_consonant_bursts_inside_a_steady_vowel():
    sr = 22050
    t, y = _tone(3, sr)
    rng = np.random.default_rng(0)
    for t0 in (1.0, 2.0):
        i = int(t0 * sr)
        noise = rng.standard_normal(int(0.05 * sr))
        spectrum = np.fft.rfft(noise)
        freqs = np.fft.rfftfreq(len(noise), 1 / sr)
        spectrum[(freqs < 2000) | (freqs > 6000)] = 0
        y[i : i + len(noise)] += 0.4 * np.fft.irfft(spectrum, n=len(noise)) * 20
    times, strengths = hiband_attacks(y, sr, 221 / sr)
    assert len(times) == 2
    assert abs(times[0] - 1.0) < 0.05 and abs(times[1] - 2.0) < 0.05


def test_bump_candidates_find_soft_vowel_bumps():
    sr = 22050
    t, tone = _tone(3, sr, hz=300)
    envelope = 0.15 + sum(0.35 * np.exp(-((t - c) ** 2) / (2 * 0.04**2)) for c in (0.5, 1.0, 1.5))
    times, strengths = bump_candidates(tone * envelope, sr, 221 / sr)
    assert len(times) == 3
    assert all(abs(f - e) < 0.05 for f, e in zip(times, (0.5, 1.0, 1.5)))
    assert all(0 < s <= 0.9 for s in strengths)


# ---------- end to end on a synthetic envelope ----------

def test_analyze_envelope_end_to_end():
    env = silence(8)
    add_burst(env, 0.5, 0.8)
    add_burst(env, 1.0, 0.3)
    add_burst(env, 4.5, 0.6)
    lines = [{'time': 0.0, 'text': 'Git Good'}, {'time': 4.0, 'text': 'Good'}]
    beats = np.arange(0, 8, 0.5)
    timing = analyze_envelope(lines, env, DT, beats)
    assert [len(l['tokens']) for l in timing['lines']] == [2, 1]
    tokens = [t for l in timing['lines'] for t in l['tokens']]
    for token, expected in zip(tokens, (0.5, 1.0, 4.5)):
        assert abs(token['onset'] - expected) < 0.06
        assert token['end'] > token['onset']
        assert set(token) >= {'onset', 'end', 'peak', 'attack', 'wobble', 'delivery'}
    assert tokens[0]['delivery'] == 'yell'
    assert tokens[1]['delivery'] == 'whisper'
    assert tokens[0]['onset'] < tokens[1]['onset'] < tokens[2]['onset']


def test_analyze_envelope_lists_parallel_words_with_their_host():
    env = silence(8)
    add_burst(env, 0.5, 0.7, decay=0.6)
    add_burst(env, 3.0, 0.7)
    lines = [{'time': 0.0, 'text': 'Git (pue la merde)'}, {'time': 2.9, 'text': 'Good'}]
    timing = analyze_envelope(lines, env, DT, np.arange(0, 8, 0.5))
    tokens = timing['lines'][0]['tokens']
    assert len(tokens) == 4
    assert abs(tokens[1]['onset'] - tokens[0]['onset']) < 1e-6
    assert tokens[1]['onset'] < tokens[2]['onset'] < tokens[3]['onset']


def test_track_beats_follows_a_steady_click_track():
    from vocal_analysis import track_beats

    sr = 22050
    y = np.zeros(sr * 20)
    for i in range(40):  # 120 BPM
        start = int(i * 0.5 * sr)
        y[start : start + 200] = np.sin(2 * np.pi * 1000 * np.arange(200) / sr) * np.hanning(200)
    beats = track_beats(y, sr)
    assert abs(np.median(np.diff(beats)) - 0.5) < 0.02


def test_attack_candidates_weigh_re_attacks_inside_a_loud_note_less():
    env = silence(4)
    add_burst(env, 0.5, 0.6, decay=5.0)  # loud sustained note
    env[200:] = np.maximum(env[200:], 0.55)
    env[200:210] = 0.62  # small re-attack on top of it at 2.0 s
    _, strengths = attack_candidates(env, DT)
    assert strengths[0] > 1.0  # the syllable from silence is a strong attack
    if len(strengths) > 1:
        assert strengths[1] < 0.5 * strengths[0]


def test_merge_candidates_merges_duplicates_keeping_the_earlier_time_and_the_stronger_evidence():
    from vocal_analysis import merge_candidates

    # the consonant burst (5.96, strong) and the vowel attack (6.01, weak) are the same syllable
    times, strengths = merge_candidates([6.01, 19.08], [0.43, 0.8], [5.96, 19.03, 20.0], [1.7, 1.9, 1.0])
    assert list(times) == pytest.approx([5.96, 19.03, 20.0])
    assert list(strengths) == pytest.approx([1.7, 1.9, 1.0])


def test_drop_redundant_bumps_removes_the_vowel_of_an_already_detected_syllable():
    from vocal_analysis import drop_redundant_bumps

    times, strengths = drop_redundant_bumps([0.6, 1.0], [0.8, 0.8], attack_times=[0.5, 2.0])
    assert list(times) == [1.0] and list(strengths) == [0.8]


def test_hiband_attacks_ignore_releases_that_no_vowel_follows():
    sr = 22050
    t = np.arange(int(4 * sr)) / sr
    # vowel that starts at 1.0 s and dies away by 2.0 s
    amplitude = np.where(t < 1.0, 0.0, 0.5 * np.exp(-np.maximum(t - 1.0, 0) / 0.25))
    y = amplitude * np.sin(2 * np.pi * 150 * t)
    rng = np.random.default_rng(1)
    for t0 in (1.0, 1.3):  # a burst at the start of the vowel, and one during its dying tail
        i = int(t0 * sr)
        noise = rng.standard_normal(int(0.05 * sr))
        spectrum = np.fft.rfft(noise)
        freqs = np.fft.rfftfreq(len(noise), 1 / sr)
        spectrum[(freqs < 2000) | (freqs > 6000)] = 0
        y[i : i + len(noise)] += np.fft.irfft(spectrum, n=len(noise)) * 0.4
    rms, dt = rms_envelope(y, sr)
    times, _ = hiband_attacks(y, sr, dt, rms=rms)
    assert any(abs(x - 1.0) < 0.06 for x in times)
    assert not any(abs(x - 1.3) < 0.06 for x in times)


def test_align_grid_uses_a_sixteenth_slot_when_a_strong_attack_is_there():
    times = np.array([0.5, 0.575, 1.0])
    onsets = align_tokens_grid([3], [0.5], times, np.array([2.0, 2.0, 2.0]), *GRID)
    assert onsets[0] == pytest.approx([0.5, 0.575, 1.0])


def test_align_grid_last_token_cannot_come_long_before_the_voice_stops():
    # four words, attacks at 0.5 0.75 1.0 then a late one at 2.5; the voice stops at 3.0
    times = np.array([0.5, 0.75, 1.0, 2.5])
    onsets = align_tokens_grid(
        [4], [0.5], times, np.array([2.0, 2.0, 2.0, 2.0]), *GRID, final_mins=[3.0 - 1.5]
    )
    assert onsets[0][-1] == pytest.approx(2.5)
    compact = align_tokens_grid([3], [0.5], np.array([0.5, 0.75, 1.0]), np.array([2.0] * 3), *GRID, final_mins=[2.0])
    assert compact[0][-1] >= 2.0 - 0.07


def test_line_final_mins_are_derived_from_where_the_voice_stops():
    from vocal_analysis import line_final_mins

    env = silence(10)
    add_burst(env, 1.0, 0.6, decay=0.3)  # sound until about 1.6
    add_burst(env, 6.0, 0.6, decay=1.0)  # sound until about 8.0
    mins = line_final_mins([1.0, 6.0], env, DT)
    assert mins[0] == pytest.approx(1.0)  # never before the anchor
    assert 6.0 <= mins[1] <= 6.8


# ---------- lyric-aware alignment: a "Good" is a loud vowel ----------

def test_token_kind_recognises_the_loud_vowel_words():
    assert token_kind('Good,') == 'good'
    assert token_kind('Goo') == 'other'
    assert token_kind('Git') == 'other'
    assert token_kind('a,') == 'other'
    assert token_kind('ood') == 'other'


def test_slot_loudness_rise_measures_new_energy_not_decaying_tails():
    env = silence(5)
    add_burst(env, 1.0, 0.8, decay=0.3)
    add_burst(env, 3.0, 0.3, decay=0.3)
    slots = np.array([1.0, 1.25, 3.0])
    loud = slot_loudness_rise(slots, env, DT)
    assert loud[0] > loud[2] > 0  # loud burst > quiet burst
    assert loud[1] < 0.2 * loud[0]  # a slot on the tail of the burst is not a new loud event


def test_align_grid_puts_a_good_on_the_loud_event_not_on_a_weak_one_before_it():
    # weak spurious sound at 0.75, loud burst at 1.0, another weak one at 1.25; words: Git Good Git
    times = np.array([0.5, 0.75, 1.0, 1.25])
    strengths = np.array([2.0, 0.7, 2.0, 0.7])
    slot_times, slot_prior = GRID
    loud = np.where(np.abs(slot_times - 1.0) < 0.01, 1.0, 0.05)
    onsets = align_tokens_grid(
        [3], [0.5], times, strengths, slot_times, slot_prior, token_kinds=[['other', 'good', 'other']], slot_loud=loud
    )
    assert onsets[0] == pytest.approx([0.5, 1.0, 1.25])


# ---------- pins: word times confirmed by ear ----------

def test_align_grid_pins_force_a_word_to_a_given_time_and_the_rest_adapts():
    times = np.array([0.5, 0.75, 1.0, 1.25])
    strengths = np.array([2.0, 0.7, 2.0, 0.7])
    free = align_tokens_grid([3], [0.5], times, strengths, *GRID)
    pinned = align_tokens_grid([3], [0.5], times, strengths, *GRID, pins={0: {1: 1.0}})
    assert free[0][1] != pytest.approx(1.0)  # without the pin the loud burst goes to another word
    assert pinned[0] == pytest.approx([0.5, 1.0, 1.25])


def test_align_grid_pinned_time_is_used_exactly_even_between_slots():
    times = np.array([0.5, 0.75, 1.0])
    onsets = align_tokens_grid([3], [0.5], times, np.array([2.0] * 3), *GRID, pins={0: {1: 0.78}})
    assert onsets[0][1] == 0.78


def test_align_grid_contradictory_pins_are_reported():
    times = np.array([0.5, 0.75, 1.0])
    with pytest.raises(ValueError, match='pin'):
        align_tokens_grid([3], [0.5], times, np.array([2.0] * 3), *GRID, pins={0: {1: 1.0, 2: 0.75}})
    with pytest.raises(ValueError, match='pin'):  # two words cannot both start at 1.0
        align_tokens_grid([3], [0.5], times, np.array([2.0] * 3), *GRID, pins={0: {1: 1.0, 2: 1.0}})


def test_analyze_envelope_applies_pins_given_as_a_list():
    env = silence(8)
    for t0 in (0.5, 0.75, 1.0, 1.25):
        add_burst(env, t0, 0.6, decay=0.08)
    lines = [{'time': 0.0, 'text': 'Git Good Git'}]
    pins = [{'line': 0, 'token': 1, 'onset': 1.0}]
    timing = analyze_envelope(lines, env, DT, np.arange(0, 8, 0.5), pins=pins)
    assert timing['lines'][0]['tokens'][1]['onset'] == pytest.approx(1.0, abs=0.01)


# ---------- a consonant burst and the vowel right after it are one syllable ----------

def test_merge_consonant_vowel_joins_a_burst_and_the_vowel_that_follows_in_quiet():
    env = silence(4)
    add_burst(env, 2.2, 0.6)  # the vowel; before it (2.0 - 2.2) the voice is quiet
    times, strengths = merge_consonant_vowel([2.0, 2.2], [2.0, 1.4], env, DT)
    assert list(times) == [2.0]
    assert list(strengths) == [2.0]


def test_merge_consonant_vowel_keeps_two_syllables_when_the_voice_is_loud_between_them():
    env = silence(4)
    env[190:260] = 0.5  # loud, sustained between the two attacks
    times, _ = merge_consonant_vowel([2.0, 2.2], [2.0, 1.4], env, DT)
    assert list(times) == [2.0, 2.2]


def test_merge_consonant_vowel_keeps_attacks_that_are_far_apart():
    env = silence(4)
    times, _ = merge_consonant_vowel([1.0, 1.6], [2.0, 1.4], env, DT)
    assert list(times) == [1.0, 1.6]


# ---------- taps (timings recorded by ear) as targets ----------

def test_align_grid_targets_pull_a_word_to_the_event_nearest_to_its_tap():
    times = np.array([0.5, 0.75, 1.0, 1.25])
    strengths = np.array([2.0, 0.7, 2.0, 0.7])
    free = align_tokens_grid([3], [0.5], times, strengths, *GRID)
    tapped = align_tokens_grid(
        [3], [0.5], times, strengths, *GRID, targets={0: [(0.5, 0.12), (1.0, 0.12), (1.25, 0.12)]}
    )
    assert free[0][1] != pytest.approx(1.0)
    assert tapped[0] == pytest.approx([0.5, 1.0, 1.25])


def test_align_grid_a_word_without_a_tap_is_placed_by_the_audio_between_its_neighbours():
    times = np.array([0.5, 0.75, 1.0, 1.25])
    strengths = np.array([2.0] * 4)
    onsets = align_tokens_grid(
        [4], [0.5], times, strengths, *GRID,
        targets={0: [None, (0.75, 0.12), (1.0, 0.12), (1.25, 0.12)]},
    )
    assert onsets[0] == pytest.approx([0.5, 0.75, 1.0, 1.25])


def test_align_grid_loose_targets_let_the_audio_decide_inside_a_fast_bunch():
    # taps bunched at 0.5 0.55 0.6 0.65 (impossible), real syllables on the eighth grid
    times = np.array([0.5, 0.75, 1.0, 1.25])
    onsets = align_tokens_grid(
        [4], [0.5], times, np.array([2.0] * 4), *GRID,
        targets={0: [(0.5, 0.15), (0.55, 0.35), (0.6, 0.35), (0.65, 0.35)]},
    )
    assert onsets[0] == pytest.approx([0.5, 0.75, 1.0, 1.25])


def test_tap_anchors_move_a_line_start_to_the_attack_nearest_to_its_first_tap():
    anchors = tap_anchors([61.86, 5.0, 9.0], [[(60.91, 0.12)], [None], None], np.array([60.86, 61.88, 5.1, 9.2]))
    assert anchors == [60.86, 5.0, 9.0]  # line 0 follows its tap; no tap on the first word / no taps: unchanged


def test_tap_anchors_ignore_a_tap_with_no_attack_nearby():
    anchors = tap_anchors([10.0], [[(12.0, 0.12)]], np.array([10.1, 20.0]))
    assert anchors == [10.0]


# ---------- fast runs: evenly spaced between a reliable start and the next reliable word ----------

FIRST, FAST, OK = 0.15, 0.35, 0.12


def test_regularize_bunches_spaces_a_fast_run_evenly():
    targets = [(1.0, OK), (2.0, FIRST), (2.05, FAST), (2.1, FAST), (2.15, FAST), (3.0, OK)]
    onsets = [1.0, 2.0, 2.1, 2.12, 2.5, 3.0]  # unevenly placed by the audio alignment
    assert regularize_bunches(onsets, targets) == pytest.approx([1.0, 2.0, 2.25, 2.5, 2.75, 3.0])


def test_regularize_bunches_makes_an_untapped_word_before_the_run_part_of_it():
    targets = [None, (2.0, FIRST), (2.05, FAST), (3.0, OK)]
    onsets = [1.8, 2.0, 2.3, 3.0]
    assert regularize_bunches(onsets, targets) == pytest.approx([1.8, 2.2, 2.6, 3.0])


def test_regularize_bunches_leaves_a_run_at_the_end_of_a_line_alone():
    targets = [(1.0, OK), (2.0, FIRST), (2.05, FAST)]
    assert regularize_bunches([1.0, 2.0, 2.3], targets) == [1.0, 2.0, 2.3]


def test_regularize_bunches_leaves_isolated_words_alone():
    targets = [(1.0, OK), (2.0, OK), (3.0, OK)]
    assert regularize_bunches([1.1, 2.1, 3.1], targets) == [1.1, 2.1, 3.1]
    assert regularize_bunches([1.1, 2.1, 3.1], None) == [1.1, 2.1, 3.1]
