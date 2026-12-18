"""Derive word timing and vocal delivery from an isolated vocal track.

Pipeline: loudness envelope -> syllable attacks -> alignment of the lyric tokens on the
attacks -> end of each word -> wobble (vibrato) and loudness features -> delivery label.
Everything here works on the loudness envelope (an array + its time step), so it is easy to test.
"""
import re

import numpy as np
from scipy.ndimage import uniform_filter1d
from scipy.signal import find_peaks

HOP = 221  # 10 ms at 22.05 kHz
FRAME = 662

YELL_REL_PEAK = 0.94
WHISPER_REL_PEAK = 0.51
SNAPPY_MIN_ATTACK = 1.5
SNAPPY_MAX_DUR = 0.3
VIBRATO_MIN_DUR = 0.5
VIBRATO_MIN_DEPTH = 0.2
VIBRATO_HZ_RANGE = (4.5, 8.5)
ATTACK_FRAMES = 3  # frames before the next onset that already belong to the next attack


def rms_envelope(y, sr, hop=HOP, frame=FRAME):
    import librosa

    rms = librosa.feature.rms(y=y, hop_length=hop, frame_length=frame)[0]
    return rms, hop / sr


def attack_candidates(rms, dt, lag=3, height=0.4, distance=0.10, min_level=0.08, min_rise=0.05):
    """Sharp loudness rises: the start of a syllable. Slow swells (vibrato bumps) and noise are ignored."""
    rms = np.asarray(rms, dtype=float)
    log_e = np.log(rms + 0.01)
    rise = np.zeros_like(log_e)
    rise[lag:] = log_e[lag:] - log_e[:-lag]
    abs_rise = np.zeros_like(rms)
    abs_rise[lag:] = rms[lag:] - rms[:-lag]
    peaks, _ = find_peaks(rise, height=height, distance=max(1, int(distance / dt)))
    keep = [p for p in peaks if abs_rise[p] >= min_rise and rms[p : p + 12].max() >= min_level]
    peaks = np.array(keep, dtype=int)
    # a re-attack inside an already loud, sustained note (vibrato bump) is weaker evidence than a syllable from near silence
    weight = np.clip(abs_rise[peaks] / 0.15, 0.35, 1.0)
    return peaks * dt, rise[peaks] * weight


def find_anchors(line_times, cand_times, margin=0.3):
    """First attack at or after (line time - margin): where each line really starts."""
    cand_times = np.asarray(cand_times)
    anchors = []
    for line_time in line_times:
        idx = int(np.searchsorted(cand_times, line_time - margin))
        anchors.append(float(cand_times[min(idx, len(cand_times) - 1)]))
    return anchors


def parse_tokens(text):
    """[(token, is_parallel)]. Words in parentheses are a second voice sung over the main one."""
    tokens, depth = [], 0
    for word in text.split():
        if '(' in word:
            depth = 1
        for syllable in (s for s in word.split('-') if s):
            tokens.append((syllable, depth > 0))
        if ')' in word:
            depth = 0
    return tokens


def token_kind(text):
    """'good' for the loud words "Good", 'other' for everything else ("Goo" starts a held vowel: not a loud attack)."""
    return 'good' if re.sub(r'[^a-z]', '', text.lower()) == 'good' else 'other'


def slot_loudness_rise(slot_times, rms, dt, window=0.3, before=0.1):
    """How much new loud sound starts at each slot, relative to the loud parts of the song.
    Based on the rise (peak after the slot minus the quietest point just before), so a slot on the
    decaying tail of an earlier word does not count."""
    rms = np.asarray(rms, dtype=float)
    voiced = rms[rms > 0.1]
    ref = float(np.percentile(voiced, 90)) if len(voiced) else 1.0
    out = np.zeros(len(slot_times))
    for n, t in enumerate(slot_times):
        i = int(round(t / dt))
        if i >= len(rms):
            continue
        after = rms[i : i + int(window / dt)].max()
        low = rms[max(0, i - int(before / dt)) : i + 3].min()
        out[n] = max(0.0, after - low) / ref
    return out


GRID_PRIOR = (0.0, 2.0, 0.15, 2.0)  # cost of a slot: on the beat, 16th, 8th, 16th (16ths need strong evidence)


def beat_grid(beats):
    """Sixteenth-note slots between the beats, with a prior favouring beats then eighth notes."""
    beats = np.asarray(beats, dtype=float)
    times, priors = [], []
    for i, beat in enumerate(beats):
        period = beats[i + 1] - beat if i + 1 < len(beats) else beat - beats[i - 1]
        for k in range(4):
            times.append(beat + k * period / 4)
            priors.append(GRID_PRIOR[k])
    return np.array(times), np.array(priors)


def estimate_grid_offset(attack_times, beats):
    """How far the singing sits after the beat grid (circular mean on the eighth-note grid)."""
    beats = np.asarray(beats, dtype=float)
    attack_times = np.asarray(attack_times, dtype=float)
    if len(attack_times) < 3 or len(beats) < 2:
        return 0.0
    period = float(np.median(np.diff(beats)))
    angles = []
    for t in attack_times:
        i = int(np.searchsorted(beats, t, side='right')) - 1
        if 0 <= i < len(beats) - 1:
            phase = (t - beats[i]) / (beats[i + 1] - beats[i])
            angles.append(2 * np.pi * ((phase * 2) % 1.0))
    if not angles:
        return 0.0
    mean = np.angle(np.mean(np.exp(1j * np.array(angles))))
    return float(mean / (2 * np.pi) * period / 2)


def align_tokens_grid(
    token_counts, anchors, attack_times, attack_strengths, slot_times, slot_prior,
    bump_times=None, bump_strengths=None, final_mins=None, token_kinds=None, slot_loud=None, pins=None, targets=None,
    target_weight=0.8, target_cap=6.0,
    good_weight=3.0, good_floor=0.7, evidence_scale=1.0, unclaimed_floor=0.0, lam=0.5, ka=8.0, eps=0.15, empty=0.8, tail=0.1, radius=0.08,
):
    """Put every lyric token on a beat-grid slot (dynamic programming, line by line).

    The singer follows the beat, so a slot is rewarded by the audio evidence around it (attacks count
    fully, soft vowel bumps weakly) but a soft syllable with no evidence still gets its grid slot.
    Skipping a strong attack costs, so strong attacks are used. The first token of a line sits on its anchor.
    Returns one list of onsets per line; onsets are the real attack time when there is one, else the slot time.
    """
    attack_times = np.asarray(attack_times, dtype=float)
    attack_strengths = np.asarray(attack_strengths, dtype=float)
    bump_times = np.asarray(bump_times if bump_times is not None else [], dtype=float)
    bump_strengths = np.asarray(bump_strengths if bump_strengths is not None else [], dtype=float)
    slot_times = np.asarray(slot_times, dtype=float)
    slot_prior = np.asarray(slot_prior, dtype=float)

    result = []
    for line, n in enumerate(token_counts):
        anchor = anchors[line]
        lo = anchor - 0.07
        hi = anchors[line + 1] - tail if line + 1 < len(anchors) else max(slot_times[-1], anchor + 1.0)
        idx = np.where((slot_times >= lo) & (slot_times <= hi))[0]
        times, prior = slot_times[idx], slot_prior[idx]
        g = len(times)
        if g < n:  # not enough room on the grid: spread evenly
            result.append([float(x) for x in np.linspace(anchor, max(hi, anchor + 0.1 * n), n)])
            continue

        reward = np.zeros(g)
        unclaimed = np.zeros(g)
        found = np.full(g, np.nan)
        for t, s in zip(attack_times, attack_strengths):
            j = int(np.argmin(np.abs(times - t)))
            if abs(times[j] - t) <= radius:
                value = min(s, 2.0) + 0.3
                if value > reward[j] or np.isnan(found[j]):
                    reward[j], found[j] = max(value, reward[j]), t
                unclaimed[j] = max(unclaimed[j], s)
        for t, s in zip(bump_times, bump_strengths):
            j = int(np.argmin(np.abs(times - t)))
            if abs(times[j] - t) <= radius:
                reward[j] = max(reward[j], 0.5 * (s + 0.3))

        reward = reward * evidence_scale
        if slot_loud is not None:
            unclaimed = np.where(slot_loud[idx] >= unclaimed_floor, unclaimed, 0.0)  # weak sounds are not worth claiming
        cum = np.cumsum(unclaimed)
        cum_prev = np.concatenate([[0.0], cum[:-1]])
        pos = np.arange(g)
        inf = 1e18
        dp = np.full((n, g), inf)
        back = np.zeros((n, g), dtype=np.int32)
        base_local = prior - reward + empty * (reward == 0)  # a slot with no audio evidence at all is a last resort
        loud = slot_loud[idx] if slot_loud is not None else None
        kinds = token_kinds[line] if token_kinds is not None else ['other'] * n
        # a "Good" is a loud vowel: it cannot sit on a weak sound
        local = np.array([
            base_local + (good_weight * np.maximum(0.0, good_floor - loud) if kinds[k] == 'good' and loud is not None else 0.0)
            for k in range(n)
        ])
        for k, target in enumerate((targets or {}).get(line, [])):
            if target is not None:  # a word heard by ear: stay near its tap, as far as its tap can be trusted
                local[k] = local[k] + target_weight * np.minimum(((times - target[0]) / target[1]) ** 2, target_cap)
        pinned = {}
        for k, t in sorted((pins or {}).get(line, {}).items()):
            j = int(np.argmin(np.abs(times - t)))
            if k >= n or abs(times[j] - t) > 0.14:
                raise ValueError(f'Bad pin on line {line}: word {k} at {t}s is outside the line')
            pinned[k] = (j, t)
        for (k1, (j1, _)), (k2, (j2, _)) in zip(list(pinned.items()), list(pinned.items())[1:]):
            if j2 - j1 < k2 - k1:
                raise ValueError(f'Contradictory pins on line {line}: words {k1} and {k2} cannot be that close')
        for k, (j, _) in pinned.items():
            forbid = np.full(g, 1e6)
            forbid[j] = 0.0
            local[k] = local[k] + forbid
        dp[0] = local[0] + ka * np.abs(times - anchor) + lam * cum_prev + eps * pos
        for k in range(1, n):
            base = dp[k - 1] - lam * cum - eps * pos
            run_min = np.full(g, inf)
            run_arg = np.zeros(g, dtype=np.int32)
            best, best_arg = inf, 0
            for j in range(g):
                run_min[j], run_arg[j] = best, best_arg
                if base[j] < best:
                    best, best_arg = base[j], j
            dp[k] = run_min + lam * cum_prev + eps * (pos - 1) + local[k]
            back[k] = run_arg
        # the last word of a line cannot come long before the voice stops
        final_min = final_mins[line] if final_mins is not None else times[0]
        too_early = 6.0 * np.maximum(0.0, final_min - times)
        last = int(np.argmin(dp[n - 1] + lam * (cum[-1] - cum) + too_early))
        path = [last]
        for k in range(n - 1, 0, -1):
            last = int(back[k][last])
            path.append(last)
        path.reverse()

        onsets = [float(found[j]) if not np.isnan(found[j]) else float(times[j]) for j in path]
        onsets[0] = float(anchor)
        for k, (_, t) in pinned.items():
            onsets[k] = float(t)
        for k in range(1, n):  # strictly increasing
            onsets[k] = max(onsets[k], onsets[k - 1] + 0.01)
        result.append(onsets)
    return result


MIN_PARALLEL_SPAN = 0.45


def place_parallel(tokens, main_onsets, main_ends):
    """Timing of every token of a line. Parenthesised words are sung together with their host word:
    they are spread over the span of the preceding main word (the next one if the line starts with them)."""
    placed = [None] * len(tokens)
    main_index = [i for i, (_, parallel) in enumerate(tokens) if not parallel]
    for rank, i in enumerate(main_index):
        placed[i] = {'onset': main_onsets[rank], 'end': main_ends[rank], 'parallel': False}
    i = 0
    while i < len(tokens):
        if not tokens[i][1]:
            i += 1
            continue
        j = i
        while j + 1 < len(tokens) and tokens[j + 1][1]:
            j += 1
        before = [r for r, m in enumerate(main_index) if m < i]
        host = before[-1] if before else 0
        onset = main_onsets[host]
        span = max(main_ends[host] - onset, MIN_PARALLEL_SPAN)
        size = j - i + 1
        for n in range(size):
            placed[i + n] = {
                'onset': onset + n * span / size,
                'end': onset + (n + 1) * span / size,
                'parallel': True,
            }
        i = j + 1
    return placed


def token_ends(onsets, rms, dt, release_ratio=0.15, floor=0.04, min_dur=0.08, max_dur=2.5):
    """A word ends when the sound is released, or when the next word starts."""
    rms = np.asarray(rms, dtype=float)
    ends = []
    for k, onset in enumerate(onsets):
        nxt = onsets[k + 1] if k + 1 < len(onsets) else onset + max_dur
        nxt = min(nxt, onset + max_dur) if k + 1 == len(onsets) else nxt
        i0 = int(round(onset / dt))
        i1 = max(i0 + 2, int(round(nxt / dt)) - ATTACK_FRAMES)
        segment = rms[i0 : i1 + 1]
        peak = segment.max() if len(segment) else 0.0
        i_peak = i0 + (int(segment.argmax()) if len(segment) else 0)
        threshold = max(release_ratio * peak, floor)
        below = np.where(rms[i_peak:] < threshold)[0]
        release = (i_peak + below[0]) * dt if len(below) else nxt
        end = min(nxt, release)
        ends.append(max(end, onset + min_dur))
    return ends


def measure_wobble(segment, dt):
    """(depth, hz) of the amplitude wobble of a held word, in the 4-9 Hz vibrato band."""
    segment = np.asarray(segment, dtype=float)
    if len(segment) < 30 or segment.mean() <= 0:
        return 0.0, 0.0
    e = segment / segment.mean()
    e = e - uniform_filter1d(e, 25)
    depth = float(np.std(e))
    spectrum = np.abs(np.fft.rfft(e * np.hanning(len(e)), n=1024))
    freqs = np.fft.rfftfreq(1024, dt)
    band = (freqs >= 4) & (freqs <= 9)
    return depth, float(freqs[band][np.argmax(spectrum[band])])


def classify_token(dur, peak_rel, attack, wobble_depth, wobble_hz):
    """Single delivery label. Priority: vibrato > yell > whisper > snappy > normal."""
    low, high = VIBRATO_HZ_RANGE
    if dur >= VIBRATO_MIN_DUR and wobble_depth >= VIBRATO_MIN_DEPTH and low <= wobble_hz <= high:
        return 'vibrato'
    if peak_rel >= YELL_REL_PEAK:
        return 'yell'
    if peak_rel <= WHISPER_REL_PEAK:
        return 'whisper'
    if attack >= SNAPPY_MIN_ATTACK and dur <= SNAPPY_MAX_DUR:
        return 'snappy'
    return 'normal'


def drop_redundant_bumps(bump_times, bump_strengths, attack_times, tol=0.12):
    """A vowel bump right next to an attack is the same syllable, not another one."""
    attack_times = np.asarray(attack_times, dtype=float)
    keep = [
        i for i, t in enumerate(bump_times)
        if not len(attack_times) or np.min(np.abs(attack_times - t)) >= tol
    ]
    return np.asarray(bump_times, dtype=float)[keep], np.asarray(bump_strengths, dtype=float)[keep]


def line_final_mins(anchors, rms, dt, next_gap=0.1, held=1.5, level=0.1):
    """Earliest allowed start of each line's last word: `held` seconds before the voice stops."""
    rms = np.asarray(rms, dtype=float)
    mins = []
    for i, anchor in enumerate(anchors):
        end = (anchors[i + 1] - next_gap) if i + 1 < len(anchors) else len(rms) * dt
        a, b = int(anchor / dt), min(len(rms), int(end / dt))
        loud = np.where(rms[a:b] >= level)[0]
        sound_end = (a + loud[-1]) * dt if len(loud) else anchor
        mins.append(max(anchor, sound_end - held))
    return mins


def merge_candidates(primary_times, primary_strengths, extra_times, extra_strengths, tol=0.08):
    """Union of two candidate lists. Candidates within `tol` are the same syllable: keep the earlier
    time (the consonant starts the word) and the stronger evidence."""
    times = [float(t) for t in primary_times]
    strengths = [float(s) for s in primary_strengths]
    primary = np.asarray(times)
    for t, s in zip(extra_times, extra_strengths):
        close = np.where(np.abs(primary - t) < tol)[0] if len(primary) else []
        if len(close):
            i = int(close[np.argmin(np.abs(primary[close] - t))])
            times[i] = min(times[i], float(t))
            strengths[i] = max(strengths[i], float(s))
        else:
            times.append(float(t))
            strengths.append(float(s))
    order = np.argsort(times)
    return np.array(times)[order], np.array(strengths)[order]


def _pins_by_line(pins):
    by_line = {}
    for pin in pins or []:
        by_line.setdefault(pin['line'], {})[pin['token']] = pin['onset']
    return by_line


def merge_consonant_vowel(times, strengths, rms, dt, window=0.25, quiet=0.2):
    """A consonant burst and the vowel attack right after it (quiet in between) are one syllable:
    keep the burst time and the stronger evidence."""
    rms = np.asarray(rms, dtype=float)
    out_t, out_s = [], []
    for t, s in zip(times, strengths):
        if out_t and t - out_t[-1] <= window:
            level = rms[max(0, int(round((t - 0.03) / dt)))] if int(round((t - 0.03) / dt)) < len(rms) else 0.0
            if level < quiet:
                out_s[-1] = max(out_s[-1], float(s))
                continue
        out_t.append(float(t))
        out_s.append(float(s))
    return np.array(out_t), np.array(out_s)


def tap_anchors(anchors, targets, attack_times, tol=0.3):
    """A line starts at the attack nearest to the tap of its first word (the authored line time is approximate)."""
    attack_times = np.asarray(attack_times, dtype=float)
    out = []
    for i, anchor in enumerate(anchors):
        first = targets[i][0] if targets and i < len(targets) and targets[i] else None
        if first is not None and len(attack_times):
            nearest = float(attack_times[int(np.argmin(np.abs(attack_times - first[0])))])
            if abs(nearest - first[0]) <= tol:
                out.append(nearest)
                continue
        out.append(anchor)
    return out


def regularize_bunches(onsets, targets):
    """Taps bunched together (impossible syllable times) mark a fast run of syllables. Such a run is sung
    evenly: space its words evenly between its start and the next reliable word. An untapped word right
    before the run (a missed tap) belongs to the run."""
    from taps import SIGMA_FAST, SIGMA_FIRST

    out = list(onsets)
    if not targets:
        return out
    n = len(onsets)
    i = 0
    while i < n:
        if targets[i] is None or targets[i][1] != SIGMA_FIRST:
            i += 1
            continue
        j = i
        while j + 1 < n and targets[j + 1] is not None and targets[j + 1][1] == SIGMA_FAST:
            j += 1
        start = i
        while start > 0 and targets[start - 1] is None:
            start -= 1
        if j + 1 < n and j > i - 1:
            gaps = j + 1 - start
            step = (out[j + 1] - out[start]) / gaps
            for k in range(start + 1, j + 1):
                out[k] = out[start] + (k - start) * step
        i = j + 1
    return out


def analyze_envelope(lines, rms, dt, beats, extra=None, pins=None, targets=None):
    """Timing and delivery of every lyric token. `extra` may hold hi-band attacks and vowel bumps:
    {'hi': (times, strengths), 'bumps': (times, strengths)}."""
    rms = np.asarray(rms, dtype=float)
    extra = extra or {}
    rms_times, rms_strengths = attack_candidates(rms, dt)
    hi_times, hi_strengths = extra.get('hi', ([], []))
    attack_times, attack_strengths = merge_candidates(rms_times, rms_strengths, hi_times, hi_strengths)
    attack_times, attack_strengths = merge_consonant_vowel(attack_times, attack_strengths, rms, dt)
    anchors = find_anchors([line['time'] for line in lines], attack_times)
    anchors = tap_anchors(anchors, [(targets or {}).get(i) for i in range(len(lines))], attack_times)
    bump_times, bump_strengths = drop_redundant_bumps(*extra.get('bumps', ([], [])), attack_times)

    offset = estimate_grid_offset(rms_times[rms_strengths > 1.2], beats)
    slot_times, slot_prior = beat_grid(np.asarray(beats, dtype=float) + offset)

    parsed = [parse_tokens(line['text']) for line in lines]
    counts = [sum(1 for _, parallel in tokens if not parallel) for tokens in parsed]
    per_line = align_tokens_grid(
        counts, anchors, attack_times, attack_strengths, slot_times, slot_prior, bump_times, bump_strengths,
        final_mins=line_final_mins(anchors, rms, dt),
        token_kinds=[[token_kind(text) for text, parallel in tokens if not parallel] for tokens in parsed],
        slot_loud=slot_loudness_rise(slot_times, rms, dt),
        pins=_pins_by_line(pins),
        targets=targets,
    )
    per_line = [regularize_bunches(onsets, (targets or {}).get(i)) for i, onsets in enumerate(per_line)]
    flat = [onset for onsets in per_line for onset in onsets]
    flat_ends = token_ends(flat, rms, dt)

    placed_lines, k = [], 0
    for tokens, count in zip(parsed, counts):
        placed_lines.append(place_parallel(tokens, flat[k : k + count], flat_ends[k : k + count]))
        k += count

    all_tokens = [t for placed in placed_lines for t in placed]
    peaks = []
    for token in all_tokens:
        i0, i1 = int(round(token['onset'] / dt)), int(round(token['end'] / dt)) - ATTACK_FRAMES
        peaks.append(float(rms[i0 : max(i0 + 2, i1) + 1].max()))
    reference = float(np.percentile(peaks, 95))

    result, k = [], 0
    for index, placed in enumerate(placed_lines):
        tokens = []
        for token in placed:
            onset, end, peak = token['onset'], token['end'], peaks[k]
            nearest = int(np.argmin(np.abs(attack_times - onset))) if len(attack_times) else -1
            attack = float(attack_strengths[nearest]) if nearest >= 0 and abs(attack_times[nearest] - onset) < 0.03 else 0.0
            a, b = int(round((onset + 0.1) / dt)), int(round(end / dt))
            depth, hz = measure_wobble(rms[a:b], dt)
            delivery = classify_token(end - onset, peak / reference, attack, depth, hz)
            tokens.append(
                {
                    'onset': round(onset, 3),
                    'end': round(end, 3),
                    'peak': round(peak, 3),
                    'attack': round(attack, 3),
                    'wobble': {'hz': round(hz, 2), 'depth': round(depth, 3)} if delivery == 'vibrato' else None,
                    'delivery': delivery,
                }
            )
            k += 1
        result.append({'index': index, 'tokens': tokens})
    return {'version': 1, 'lines': result}


def hiband_attacks(y, sr, dt, rms=None, lag=3, height=0.5, distance=0.09, floor=0.05, min_level=0.08, min_rise=0.08):
    """Consonant bursts (2-6 kHz): the hard start of 'G' or 't' even while a vowel keeps the loudness flat."""
    import librosa

    hop = int(round(dt * sr))
    spectrum = np.abs(librosa.stft(y, n_fft=1024, hop_length=hop))
    freqs = librosa.fft_frequencies(sr=sr, n_fft=1024)
    energy = uniform_filter1d(spectrum[(freqs >= 2000) & (freqs <= 6000)].sum(axis=0), 3)
    energy = energy / max(np.percentile(energy, 95), 0.25 * energy.max())
    log_e = np.log(energy + 0.03)
    rise = np.zeros_like(log_e)
    rise[lag:] = log_e[lag:] - log_e[:-lag]
    peaks, _ = find_peaks(rise, height=height, distance=max(1, int(distance / dt)))
    keep = [p for p in peaks if energy[p : p + 10].max() >= floor]
    if rms is not None:
        # a syllable start is followed by a vowel: loudness rises after the burst; a release (the final 'd') is not
        keep = [
            p for p in keep
            if rms[p : p + 12].max() >= min_level
            and rms[p + 8 : p + 24].max() - rms[max(0, p - 8) : p + 3].min() >= min_rise
        ]
    peaks = np.array(keep, dtype=int)
    return peaks * dt, rise[peaks]


def bump_candidates(y, sr, dt, prominence=0.10, distance=0.11):
    """Soft syllable nuclei: bumps of vowel energy (150-900 Hz). Weak evidence (strength <= 0.9)."""
    import librosa

    hop = int(round(dt * sr))
    spectrum = np.abs(librosa.stft(y, n_fft=1024, hop_length=hop))
    freqs = librosa.fft_frequencies(sr=sr, n_fft=1024)
    energy = uniform_filter1d(spectrum[(freqs >= 150) & (freqs <= 900)].sum(axis=0), 3)
    energy = energy / np.percentile(energy, 95)
    peaks, props = find_peaks(energy, prominence=prominence, distance=max(1, int(distance / dt)))
    return peaks * dt, np.minimum(props['prominences'] / 0.5, 1.0) * 0.9


def analyze_vocals(lines, y, sr, beats, pins=None, targets=None):
    """Full analysis of an isolated vocal track."""
    rms, dt = rms_envelope(y, sr)
    extra = {'hi': hiband_attacks(y, sr, dt, rms=rms), 'bumps': bump_candidates(y, sr, dt)}
    return analyze_envelope(lines, rms, dt, beats, extra, pins, targets)


def track_beats(y, sr, hop=HOP):
    """Beat times of the instrumental (percussive part of the mix)."""
    import librosa

    _, percussive = librosa.effects.hpss(y)
    onset = librosa.onset.onset_strength(y=percussive, sr=sr, hop_length=hop)
    _, beats = librosa.beat.beat_track(onset_envelope=onset, sr=sr, hop_length=hop, units='time', tightness=400)
    return beats
