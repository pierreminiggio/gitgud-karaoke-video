"""Timings recorded by ear with the tapping tool (data/taps.json).

The taps are the user highlighting the lyrics while the song plays. They tell which word is which and roughly when,
but humans tap early, and cannot tap fast: inside a fast run of syllables the taps are bunched together.
"""

EARLY = 0.064  # taps come this much before the audio (measured on isolated words)
SIGMA = 0.12  # uncertainty (s) of an isolated tap
SIGMA_FIRST = 0.15  # the first tap of a fast bunch is still a good guide
SIGMA_FAST = 0.35  # the other taps of a fast bunch are not
FAST_GAP = 0.22  # taps closer than this belong to a fast bunch


def read_taps(recorded_lines, token_counts, ignore=None):
    """Per line, the tap time (seconds) of every syllable, None when missing or ignored."""
    ignore = ignore or {}
    ignored_lines = set(ignore.get('lines', []))
    ignored_tokens = {int(line): set(tokens) for line, tokens in ignore.get('tokens', {}).items()}
    result = []
    for index, line in enumerate(recorded_lines):
        syllables = [s for word in line['words'] for s in word['syllables']]
        if len(syllables) != token_counts[index]:
            raise ValueError(
                f'line {index}: {len(syllables)} recorded syllables but the lyrics have {token_counts[index]}'
            )
        taps = [None if s['start'] is None else s['start'] / 1000 for s in syllables]
        if index in ignored_lines:
            taps = [None] * len(taps)
        for k in ignored_tokens.get(index, ()):
            taps[k] = None
        result.append(taps)
    return result


def tap_targets(taps, early=EARLY):
    """(target time, uncertainty) per token, None when there is no tap."""
    known = [i for i, t in enumerate(taps) if t is not None]
    targets = [None] * len(taps)
    for rank, i in enumerate(known):
        t = taps[i]
        before = t - taps[known[rank - 1]] if rank > 0 else float('inf')
        after = taps[known[rank + 1]] - t if rank + 1 < len(known) else float('inf')
        fast_before, fast_after = before < FAST_GAP, after < FAST_GAP
        if not fast_before and not fast_after:
            sigma = SIGMA
        elif not fast_before:
            sigma = SIGMA_FIRST
        else:
            sigma = SIGMA_FAST
        targets[i] = (t + early, sigma)
    return targets
