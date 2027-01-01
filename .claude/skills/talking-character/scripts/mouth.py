"""From the sounds of a voice to a mouth.

The voice model says how long it speaks each sound. Here every sound becomes a mouth shape, neighbours pull at each other the way they do in a real mouth,
and three things are never blended away: lips that touch for m, b and p, a lower lip under the teeth for f and v, and round lips for w, o and u.

A mouth is eight numbers, 100 times a second (RATE):
    jaw     0 shut .. 1 wide open            press   1: the lips are pressed together
    gap     0 the lips touch .. 1 far apart  tuck    1: the lower lip sits under the upper teeth
    wide   -1 narrow .. 1 pulled wide        tongue  0 down .. 1 tip at the teeth .. 2 tip between the teeth
    round   0 .. 1 pushed forward            teeth   0 .. 1 the upper lip lifts and shows the teeth
"""
import math

RATE = 100
KEYS = ("jaw", "gap", "wide", "round", "press", "tuck", "tongue", "teeth")
REST = (0., 0., .06, 0., .25, 0., 0., 0.)
#          jaw  gap  wide round press tuck tongue teeth   how much it insists
SHAPES = {
    "m b p": ((.04, .00, .00, .00, 1., 0., .0, .0), 1.0),
    "f v": ((.10, .24, .10, .00, 0., 1., .0, .7), 1.6),
    "θ ð": ((.17, .30, .15, .00, 0., 0., 2., .4), 1.2),
    "t d n ɾ ɲ": ((.13, .24, .22, .00, 0., 0., 1., .5), .55),
    "l ɫ": ((.24, .36, .16, .00, 0., 0., 1., .3), .8),
    "s z": ((.03, .22, .46, .00, 0., 0., .3, .9), 1.0),
    "ʃ ʒ ʧ ʤ": ((.05, .32, -.35, .62, 0., 0., .2, .9), 1.2),
    "k ɡ g ŋ x h ʔ": ((.20, .30, .08, .00, 0., 0., .0, .2), .3),
    "ɹ r ɚ ɝ ɜ": ((.17, .30, -.22, .50, 0., 0., .3, .3), .8),
    "w": ((.06, .13, -.80, 1.0, 0., 0., .0, .0), 1.5),
    "j": ((.10, .24, .60, .00, 0., 0., .3, .5), .6),
    "i": ((.13, .32, .95, .00, 0., 0., .3, .7), 1.1),
    "ɪ ᵻ": ((.22, .38, .55, .00, 0., 0., .2, .5), .8),
    "e ɛ": ((.42, .58, .52, .00, 0., 0., .1, .5), 1.1),
    "æ": ((.68, .80, .50, .00, 0., 0., .0, .5), 1.3),
    "a ɑ": ((.95, 1.0, .06, .00, 0., 0., .0, .2), 1.4),
    "ʌ ɐ": ((.52, .62, .06, .05, 0., 0., .0, .2), 1.0),
    "ə": ((.26, .36, .04, .05, 0., 0., .0, .2), .5),
    "ɔ ɒ": ((.66, .74, -.42, .62, 0., 0., .0, .1), 1.3),
    "o": ((.42, .50, -.70, .92, 0., 0., .0, .0), 1.4),
    "u ʊ": ((.12, .20, -.92, 1.0, 0., 0., .0, .0), 1.4),
}
SHAPE = {c: v for k, v in SHAPES.items() for c in k.split()}
SHUT, VOWELS = set("mbp"), set("iɪᵻeɛæaɑʌɐəɔɒouʊɚɝɜ")
MARKS, ENDS = set("ˈˌ"), set(",.!?;:—…-")


def sounds(letters):
    """[(letter, start, end)] of the model -> [[letter, start, end, stressed]]: the marks give their time away, pauses are called "_"."""
    out, stress, from_ = [], False, None
    for c, a, b in letters:
        if c in MARKS:
            stress, from_ = True, a if from_ is None else from_
        elif c == "ː" or c == "ˑ":
            if out:
                out[-1][2] = b
        elif c == " " or c in ENDS:
            if out and out[-1][0] == "_":
                out[-1][2] = b
            elif c == " " and b - a < .09 and out:                       # words run into each other
                out[-1][2] = b
            else:
                out.append(["_", a, b, False])
        elif c in SHAPE:
            out.append([c, a if from_ is None else from_, b, stress and c in VOWELS])
            from_ = None
            stress = stress and c not in VOWELS
    return out


def closings(said, dip=None):
    """[(start, end)] in which the lips must touch. dip(a, b): the quietest moment between a and b in the finished sound, where the lips really were shut."""
    out = []
    for c, a, b, _ in said:
        if c in SHUT:
            q = dip(a - .03, b + .03) if dip else (a + b) / 2
            s, e = min(a + .005, q - .015), max(q + .015, a + (.85 if c == "m" else .6) * (b - a))
            if e - s < .05:                                              # shorter than this and a film at 30 pictures a second could miss it
                m = (s + e) / 2
                s, e = m - .025, m + .025
            out.append((s, e))
    return out


def ramp(x):
    x = min(1., max(0., x))
    return x * x * (3 - 2 * x)


def around(t, a, b, before, after):
    """1 between a and b, and a soft way there and back"""
    return ramp((t - a + before) / before) if t < a else ramp((b + after - t) / after) if t > b else 1.


def curve(said, seconds, loud=None, dip=None):
    """The eight numbers for every hundredth of a second. loud(t): how loud the voice is, 0 to 1."""
    shut, soft, rows = closings(said, dip), [], []
    for c, a, b, stress in said:
        x, k = (REST, .9 if b - a > .12 else .3) if c == "_" else SHAPE[c]
        long, lead = max(.03, b - a), .035 if c in "wouʊɔʃ" else .015    # the lips are round before you hear it
        soft.append(((a + b) / 2 - lead, long, x, k * (1.25 if stress else 1.), c))
    n = int(seconds * RATE) + 2
    for i in range(n):
        t, total, v = i / RATE, 1e-6, [0.] * 8
        for m, long, x, k, _ in soft:
            d = max(0., abs(t - m) - long * .22) / (.030 + long * .26)
            if d < 7:
                w = k * math.exp(-d * d * .5) + 1e-5 * math.exp(-d)
                total += w
                v = [p + w * q for p, q in zip(v, x)]
        v = list(REST) if total < 2e-5 else [p / total for p in v]
        if loud:
            k = .62 + .55 * loud(t)
            v[0], v[1] = v[0] * k, v[1] * (.35 + .65 * k)
        rows.append(v)
    near = [(q, 4 - abs(q)) for q in range(-3, 4)]                       # lips have weight: nothing changes faster than about 4 hundredths of a second
    calm = [[sum(rows[min(n - 1, max(0, i + q))][k] * w for q, w in near) / 16 for k in range(8)] for i in range(n)]
    rows = []
    for i, v in enumerate(calm):
        t = i / RATE
        for c, a, b, _ in said:                                          # the lower lip goes under the teeth and stays there
            if c in "fv" and a - .08 < t < b + .08:
                k = around(t, a + .01, b - .015, .06, .05)
                v = [p + (q - p) * k for p, q in zip(v, SHAPE[c][0])]
        for a, b in shut:
            if a - .08 < t < b + .08:
                k = around(t, a, b, .060, .050)
                v[1], v[4], v[5], v[7] = v[1] * (1 - k), max(v[4], k), v[5] * (1 - k), v[7] * (1 - k)
                v[0] *= 1 - .75 * k
        if v[1] > .05:
            v[4] *= max(0., 1 - (v[1] - .05) / .1)
        rows.append([round(max(-1., min(2., q)), 3) for q in v])
    return rows


def late(said, rows, dip=None, start=0.):
    """How far each m, b and p is from the next moment with closed lips: [(letter, second, how far off)]. This is the check that matters."""
    closed, out = [i / RATE for i, r in enumerate(rows) if r[1] < .02], []
    for c, a, b, _ in said:
        if c in SHUT:
            q = dip(a - .03, b + .03) if dip else (a + b) / 2
            out.append((c, round(start + q, 3), round(min((abs(t - q) for t in closed), default=9.), 3)))
    return out
