"""Derive word timing and vocal delivery from an isolated vocal track.

Pipeline: loudness envelope -> syllable attacks -> alignment of the lyric tokens on the
attacks -> end of each word -> wobble (vibrato) and loudness features -> delivery label.
Everything here works on the loudness envelope (an array + its time step), so it is easy to test.
"""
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
    return peaks * dt, rise[peaks]


def find_anchors(line_times, cand_times, margin=0.3):
    """First attack at or after (line time - margin): where each line really starts."""
    cand_times = np.asarray(cand_times)
    anchors = []
    for line_time in line_times:
        idx = int(np.searchsorted(cand_times, line_time - margin))
        anchors.append(float(cand_times[min(idx, len(cand_times) - 1)]))
    return anchors


def align_tokens(token_counts, anchors, cand_times, cand_strengths, lam=1.0, share=2.5, mu=10.0, ka=8.0, tail=0.1):
    """Monotonic alignment of every lyric token on the detected attacks (dynamic programming).

    Rewards using strong attacks, penalises skipping them, forces each line's first token onto
    its anchor and every token before the next line's anchor. A token may share an attack with the
    previous one (merged syllables) at a cost. Returns one onset list per line.
    """
    ct = np.asarray(cand_times, dtype=float)
    cs = np.asarray(cand_strengths, dtype=float)
    m = len(ct)
    reward = np.minimum(cs, 2.0) + 0.3
    cum = np.cumsum(cs)
    cum_prev = np.concatenate([[0.0], cum[:-1]])

    tokens = []  # (line, is_first, lo, hi)
    for i, n in enumerate(token_counts):
        lo = anchors[i] - 0.05
        hi = anchors[i + 1] - tail if i + 1 < len(anchors) else ct[-1] + 1.0
        for k in range(n):
            tokens.append((i, k == 0, lo, hi))
    total = len(tokens)

    def cost(k):
        line, first, lo, hi = tokens[k]
        c = -reward + mu * (np.maximum(0, lo - ct) + np.maximum(0, ct - hi))
        if first:
            c = c + ka * np.abs(ct - anchors[line])
        return c

    inf = 1e18
    dp = np.full((total, m), inf)
    back = np.zeros((total, m), dtype=np.int32)
    shared = np.zeros((total, m), dtype=bool)
    dp[0] = cost(0) + lam * cum_prev
    for k in range(1, total):
        prev = dp[k - 1]
        base = prev - lam * cum
        run_min = np.full(m, inf)
        run_arg = np.zeros(m, dtype=np.int32)
        best, best_arg = inf, 0
        for j in range(m):
            run_min[j], run_arg[j] = best, best_arg
            if base[j] < best:
                best, best_arg = base[j], j
        fresh = run_min + lam * cum_prev
        sharing = prev + share
        use_share = sharing < fresh
        dp[k] = np.where(use_share, sharing, fresh) + cost(k)
        back[k] = np.where(use_share, np.arange(m), run_arg)
        shared[k] = use_share

    j = int(np.argmin(dp[total - 1] + lam * (cum[-1] - cum)))
    path = [j]
    for k in range(total - 1, 0, -1):
        j = int(back[k][path[-1]])
        path.append(j)
    path.reverse()

    onsets, k = [], 0
    for n in token_counts:
        onsets.append([float(ct[path[k + i]]) for i in range(n)])
        k += n
    return onsets


def spread_shared(onsets, limit):
    """Tokens sharing one attack are spread evenly until the next distinct onset (or `limit`)."""
    out = list(onsets)
    i = 0
    while i < len(onsets):
        j = i
        while j + 1 < len(onsets) and onsets[j + 1] == onsets[i]:
            j += 1
        count = j - i + 1
        if count > 1:
            nxt = onsets[j + 1] if j + 1 < len(onsets) else limit
            for n in range(count):
                out[i + n] = onsets[i] + n * (nxt - onsets[i]) / count
        i = j + 1
    return out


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


def analyze_envelope(lines, rms, dt):
    rms = np.asarray(rms, dtype=float)
    cand_times, cand_strengths = attack_candidates(rms, dt)
    anchors = find_anchors([line['time'] for line in lines], cand_times)
    counts = [len(line['text'].replace('-', ' ').split()) for line in lines]
    per_line = align_tokens(counts, anchors, cand_times, cand_strengths)

    flat = []
    for i, onsets in enumerate(per_line):
        limit = anchors[i + 1] - 0.1 if i + 1 < len(anchors) else onsets[-1] + 1.0
        flat.extend(spread_shared(onsets, limit))
    ends = token_ends(flat, rms, dt)

    strength_at = {round(float(t), 6): float(s) for t, s in zip(cand_times, cand_strengths)}
    peaks = []
    for onset, end in zip(flat, ends):
        i0, i1 = int(round(onset / dt)), int(round(end / dt)) - ATTACK_FRAMES
        peaks.append(float(rms[i0 : max(i0 + 2, i1) + 1].max()))
    reference = float(np.percentile(peaks, 95))

    result, k = [], 0
    for i, n in enumerate(counts):
        tokens = []
        for _ in range(n):
            onset, end, peak = flat[k], ends[k], peaks[k]
            attack = strength_at.get(round(onset, 6), 0.0)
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
        result.append({'index': i, 'tokens': tokens})
    return {'version': 1, 'lines': result}
