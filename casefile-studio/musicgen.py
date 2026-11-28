"""v0.4.80 Studio scores: original background music made here, for every niche.

The sports score (cinegfx/sports/score.py, the one that plays under "Four goals") is kept exactly as it is
and listed first. Every other style is written by the same kind of engine: a chord progression played bar by
bar by a few synthesised instruments (warm pad, piano, plucked pulse, toms, strings) plus the ones a style
needs (bass, kick, hats, snare, bells, a soft "ah" choir, pizzicato, electric piano, vinyl dust). Nothing is
sampled or downloaded, so every score is original, free of copyright claims and the same on every machine.

A style is data: a tempo, a progression, the instrumentation of each section and an arc (which section plays
at which point of the track). `render(style, duration)` writes the whole thing straight to a 16-bit WAV, a
minute at a time, so a score as long as a 40-minute episode never has to fit in memory.
"""
from __future__ import annotations

import tempfile
import wave
import zlib
from dataclasses import dataclass
from pathlib import Path

import numpy as np

import sfxlib
from cinegfx.sports import score as sports

SR = sfxlib.SR
_n = sports._n
_add = sports._add
_lowpass = sports._lowpass_fft

# ------------------------------------------------------------------ harmony
_SEMI = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
_QUAL = {  # intervals above the root
    "": (0, 4, 7), "m": (0, 3, 7), "7": (0, 4, 7, 10), "m7": (0, 3, 7, 10), "maj7": (0, 4, 7, 11),
    "sus2": (0, 2, 7), "sus4": (0, 5, 7), "add9": (0, 4, 7, 14), "madd9": (0, 3, 7, 14), "dim": (0, 3, 6),
    "6": (0, 4, 7, 9), "m6": (0, 3, 7, 9), "5": (0, 7, 12),
}


def _midi_hz(m: float) -> float:
    return 440.0 * 2 ** ((m - 69) / 12)


def chord(name: str):
    """'Dm', 'Bb', 'F#m7', 'Cmaj7', 'Gsus4', 'C/E'... -> (root midi in octave 2-3, [4 voiced midi notes]).
    The voicing keeps the upper notes between G3 and G4 so the progression moves smoothly."""
    name, _, bass = name.partition("/")
    root = _SEMI[name[0]]
    rest = name[1:]
    if rest[:1] in ("#", "b"):
        root += 1 if rest[0] == "#" else -1
        rest = rest[1:]
    if rest not in _QUAL:
        raise ValueError(f"Unknown chord {name}")
    ivs = _QUAL[rest]
    low = 36 + root % 12 + (12 if root % 12 < 5 else 0)          # E2..E3: a cello-ish root
    if bass:
        b = _SEMI[bass[0]] + (1 if bass[1:2] == "#" else -1 if bass[1:2] == "b" else 0)
        low = 36 + b % 12 + (12 if b % 12 < 5 else 0)
    tones = []
    for iv in ivs:
        m = 55 + (root + iv - 55) % 12                            # G3..F#4
        tones.append(m if iv < 12 else m + 12 if m + 12 <= 79 else m)
    tones = sorted(set(tones))
    while len(tones) < 3:
        tones.append(tones[-1] + 12)
    return low, [low] + tones[:3]


# ------------------------------------------------------------------ instruments (pure functions of their notes)
def _room(x, rt=1.6, wet=0.28):
    """Stereo room for a memoised note (a fixed generated impulse, so every machine hears the same)."""
    rng = np.random.default_rng(12)
    return sfxlib._room(np.asarray(x, np.float64), rng, rt=rt, wet=wet, bright=4200).astype(np.float32)


def _bass(f, dur):
    n = _n(dur)
    t = np.arange(n) / SR
    saw = 2 * ((t * f) % 1.0) - 1
    x = 0.75 * np.sin(2 * np.pi * f * t) + 0.25 * _lowpass(saw.astype(np.float32), 300)
    env = np.minimum(1, t / 0.01) * np.exp(-t * 0.9) * np.minimum(1, (dur - t) / 0.05).clip(0, 1)
    return (x * env * 0.42).astype(np.float32)


def _kick(vel=1.0):
    n = _n(0.45)
    t = np.arange(n) / SR
    f = 46 + 90 * np.exp(-t * 28)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 7.5)
    x += 0.2 * np.exp(-t * 300) * np.random.default_rng(3).standard_normal(n)
    return (x * vel * 0.55).astype(np.float32)


def _hat(open_=False, vel=1.0):
    n = _n(0.32 if open_ else 0.07)
    t = np.arange(n) / SR
    x = sfxlib._band(np.random.default_rng(5 + open_).standard_normal(n), lo=7000)
    x *= np.exp(-t * (9 if open_ else 60))
    return (x * vel * 0.07).astype(np.float32)


def _snare(vel=1.0, clap=False):
    n = _n(0.35)
    t = np.arange(n) / SR
    noise = sfxlib._band(np.random.default_rng(9).standard_normal(n), lo=900, hi=5000) * 0.6
    if clap:  # three quick bursts then the tail
        env = sum(np.exp(-np.clip(t - d, 0, None) * 140) * (t >= d) for d in (0.0, 0.011, 0.022)) * 0.6 + \
            np.exp(-np.clip(t - 0.03, 0, None) * 18) * (t >= 0.03) * 0.5
        x = noise * env
    else:
        x = noise * np.exp(-t * 16) * 0.8 + np.sin(2 * np.pi * 185 * t) * np.exp(-t * 22) * 0.6
    return (x * vel * 0.5).astype(np.float32)


def _bell(f, dur=2.4):
    n = _n(dur)
    t = np.arange(n) / SR
    x = (np.sin(2 * np.pi * f * t) * np.exp(-t * 1.6) + 0.45 * np.sin(2 * np.pi * f * 2.76 * t) * np.exp(-t * 3.2) +
         0.22 * np.sin(2 * np.pi * f * 5.4 * t) * np.exp(-t * 6))
    return (x * np.minimum(1, t / 0.002) * 0.18).astype(np.float32)


def _choir(freqs, dur, att=1.2, rel=1.4):
    """A soft 'ah': harmonics weighted by two vowel formants, a slow vibrato, a long swell."""
    n = _n(dur + rel)
    t = np.arange(n) / SR
    x = np.zeros(n)
    for i, f in enumerate(freqs):
        vib = 1 + 0.004 * np.sin(2 * np.pi * (4.8 + 0.3 * i) * t + i)
        ph = 2 * np.pi * np.cumsum(f * vib) / SR
        for h in range(1, 12):
            fh = f * h
            if fh > 4000:
                break
            g = np.exp(-((fh - 730) / 260) ** 2) + 0.7 * np.exp(-((fh - 1090) / 300) ** 2) + 0.25 / h
            x += g * np.sin(h * ph) * 0.08
    env = np.minimum(1, t / att) * np.where(t < dur, 1.0, np.exp(-(t - dur) / (rel / 3)))
    return (x * env).astype(np.float32)


def _pizz(f):
    n = _n(0.5)
    t = np.arange(n) / SR
    x = sum(np.sin(2 * np.pi * f * h * t) / h ** 1.3 * np.exp(-t * (7 + 4 * h)) for h in range(1, 7))
    return (x * np.minimum(1, t / 0.003) * 0.28).astype(np.float32)


def _epiano(f, dur=1.8):
    n = _n(dur)
    t = np.arange(n) / SR
    x = np.sin(2 * np.pi * f * t) * np.exp(-t * 1.4) + 0.3 * np.sin(2 * np.pi * f * 4 * t) * np.exp(-t * 9)
    x *= 1 + 0.18 * np.sin(2 * np.pi * 4.5 * t)
    return (x * np.minimum(1, t / 0.003) * 0.26).astype(np.float32)


def _dust(seconds, seed):
    """Vinyl dust for lo-fi: sparse soft crackles over a faint hiss."""
    n = _n(seconds)
    rng = np.random.default_rng(seed)
    x = sfxlib._band(rng.standard_normal(n), lo=2500, hi=9000) * 0.012
    for i in rng.integers(0, n - 200, max(1, int(seconds * 7))):
        x[i:i + 60] += rng.standard_normal(60) * np.exp(-np.arange(60) / 9) * rng.uniform(0.04, 0.14)
    return x.astype(np.float32)


# ------------------------------------------------------------------ styles
# section levels: pad piano pulse drums strings bass hats bells choir pizz epiano dust
VOICES = ("pad", "piano", "pulse", "drums", "strings", "bass", "hats", "bells", "choir", "pizz", "epiano", "dust")


@dataclass(frozen=True)
class Style:
    key: str
    title: str
    about: str
    moods: tuple
    niches: tuple
    bpm: int
    prog: tuple                     # chord names, one per bar (cycled)
    sections: dict                  # name -> {voice: level}
    arc: tuple                      # ((fraction of the track, section name), ...)
    lift: tuple = ()                # a second progression for these sections
    lift_in: tuple = ()
    piano: str = "arp8"             # arp8 arp16 sparse chords melody
    drums: str = "anthem"           # anthem four backbeat halftime lofi tribal tick
    swing: float = 0.0              # 0..0.33 of an eighth
    bright: int = 1400
    sports: bool = False            # the original sports score itself

    @property
    def beat(self):
        return 60.0 / self.bpm

    @property
    def bar(self):
        return 4 * self.beat


def _S(**levels):
    return {v: float(levels.get(v, 0.0)) for v in VOICES}


_ANTHEM = {  # the sports score's own instrumentation, for the styles written "like it"
    "intro": _S(pad=0.55, piano=0.9),
    "low": _S(pad=0.28, piano=0.35),
    "tension": _S(pad=0.45, pulse=0.8, drums=0.25),
    "build": _S(pad=0.6, piano=0.3, pulse=0.85, drums=0.6, strings=0.35),
    "peak": _S(pad=0.75, piano=0.25, pulse=0.7, drums=0.9, strings=0.75, bass=0.4),
    "triumph": _S(pad=0.8, piano=0.45, pulse=0.4, drums=0.75, strings=0.95, bass=0.4),
}
_ARC_SPORT = ((0, "intro"), (0.14, "tension"), (0.32, "build"), (0.55, "peak"), (0.82, "triumph"))

STYLES = [
    # ---- the sports score, kept, and more like it
    Style("legend", "Rise of a Legend", "The sports score from 'Four goals': nostalgic piano, a tense pulse, the build, the "
          "peak and a major-key triumph.", ("triumphant", "emotional", "epic"), ("football", "boxing", "wrestling", "general"),
          84, (), {}, (), sports=True),
    Style("final-whistle", "Final Whistle", "Like the sports score, a little faster: driving pulse, toms and soaring strings.",
          ("triumphant", "epic", "inspiring"), ("football", "general"), 92, ("Em", "C", "G", "D"), _ANTHEM, _ARC_SPORT,
          lift=("C", "G", "D", "Em"), lift_in=("triumph",)),
    Style("golden-boot", "Golden Boot", "Bright and hopeful: rolling piano, strings that lift, toms on the big moments.",
          ("inspiring", "upbeat", "triumphant"), ("football", "business", "general"), 100, ("C", "G", "Am", "F"), _ANTHEM,
          ((0, "intro"), (0.2, "build"), (0.5, "peak"), (0.8, "triumph"))),
    Style("comeback", "The Comeback", "Starts lonely and low, finds its feet, ends in a big major lift.",
          ("emotional", "triumphant", "sad"), ("football", "boxing", "general"), 76, ("Gm", "Eb", "Bb", "F"), _ANTHEM,
          ((0, "low"), (0.2, "intro"), (0.42, "build"), (0.65, "peak"), (0.85, "triumph")),
          lift=("Eb", "Bb", "F", "F"), lift_in=("triumph",)),
    Style("derby-night", "Derby Night", "Tense and fast: a hard pulse, ticking hats, toms building to the decider.",
          ("tense", "action", "epic"), ("football", "wrestling"), 120, ("F#m", "D", "A", "E"),
          {**_ANTHEM, "tension": _S(pad=0.4, pulse=0.9, drums=0.4, hats=0.5, bass=0.5),
           "peak": _S(pad=0.7, pulse=0.8, drums=0.95, strings=0.7, bass=0.6, hats=0.6)},
          ((0, "tension"), (0.3, "build"), (0.55, "peak"), (0.85, "triumph")), drums="anthem"),
    Style("tale-of-the-tape", "Tale of the Tape", "Fight night: heavy low drums, a dark pulse, strings like a crowd rising.",
          ("action", "tense", "epic"), ("boxing", "wrestling"), 96, ("Cm", "Ab", "Fm", "G"),
          {"intro": _S(pad=0.5, pulse=0.8, drums=0.5, bass=0.4), "build": _S(pad=0.6, pulse=0.9, drums=0.8, strings=0.4, bass=0.6),
           "peak": _S(pad=0.7, pulse=0.8, drums=1.0, strings=0.8, bass=0.7, hats=0.3)},
          ((0, "intro"), (0.25, "build"), (0.55, "peak"), (0.9, "build")), drums="tribal"),
    Style("main-event", "Main Event", "Big and theatrical for entrances and title wins: four-on-the-floor, octave bass, strings.",
          ("action", "upbeat", "epic"), ("wrestling", "entertainment"), 128, ("Em", "Em", "C", "D"),
          {"intro": _S(pad=0.5, bass=0.6, hats=0.5, drums=0.3), "build": _S(pad=0.6, bass=0.7, hats=0.6, drums=0.7, pulse=0.5),
           "peak": _S(pad=0.7, bass=0.8, hats=0.7, drums=1.0, strings=0.8, pulse=0.5)},
          ((0, "intro"), (0.2, "build"), (0.45, "peak"), (0.75, "build"), (0.85, "peak")), drums="four"),
    # ---- sad and emotional
    Style("empty-chair", "Empty Chair", "Sad solo piano with a quiet pad: grief, loss, a life remembered.",
          ("sad", "emotional", "calm"), ("truecrime", "faith", "psychology", "general"), 66, ("Am", "F", "C", "G"),
          {"a": _S(pad=0.3, piano=0.9), "b": _S(pad=0.45, piano=1.0, strings=0.3)},
          ((0, "a"), (0.5, "b"), (0.85, "a")), piano="melody", bright=900),
    Style("letters-home", "Letters Home", "Emotional strings and piano that swell slowly: sacrifice, family, memory.",
          ("emotional", "sad", "inspiring"), ("history", "faith", "football", "general"), 70, ("F", "C/E", "Dm", "Bb"),
          {"a": _S(pad=0.4, piano=0.8), "b": _S(pad=0.5, piano=0.6, strings=0.8), "c": _S(pad=0.6, piano=0.5, strings=1.0, bass=0.3)},
          ((0, "a"), (0.3, "b"), (0.65, "c"), (0.9, "a")), piano="arp8", bright=1000),
    Style("last-goodbye", "Last Goodbye", "Slow, very sad, almost still: low strings and a few piano notes.",
          ("sad", "dark", "emotional"), ("truecrime", "history", "psychology"), 60, ("C#m", "A", "E", "B"),
          {"a": _S(pad=0.35, piano=0.6, strings=0.3), "b": _S(pad=0.45, piano=0.7, strings=0.6)},
          ((0, "a"), (0.55, "b"), (0.9, "a")), piano="sparse", bright=800),
    Style("hope-remains", "Hope Remains", "Emotional and warm, rising to hope: piano, strings and a soft choir.",
          ("emotional", "inspiring", "calm"), ("faith", "psychology", "general"), 72, ("G", "D/F#", "Em", "C"),
          {"a": _S(pad=0.4, piano=0.8), "b": _S(pad=0.5, piano=0.7, strings=0.6, choir=0.4),
           "c": _S(pad=0.6, piano=0.6, strings=0.9, choir=0.6, bass=0.3)},
          ((0, "a"), (0.3, "b"), (0.6, "c"), (0.9, "a")), piano="arp8"),
    # ---- true crime
    Style("cold-case", "Cold Case", "Dark and restrained: a low drone, a slow pulse, a clock that keeps ticking.",
          ("tense", "dark", "mysterious"), ("truecrime",), 70, ("Dm", "Dm", "Bb", "A"),
          {"a": _S(pad=0.45, pulse=0.5, drums=0.35), "b": _S(pad=0.55, pulse=0.8, drums=0.5, piano=0.25, bass=0.3)},
          ((0, "a"), (0.45, "b"), (0.85, "a")), piano="sparse", drums="tick", bright=800),
    Style("evidence-room", "Evidence Room", "Mysterious: a plucked ostinato, cold bells and a dark pad.",
          ("mysterious", "tense", "calm"), ("truecrime", "psychology"), 82, ("Bm", "G", "Em", "F#"),
          {"a": _S(pad=0.4, pulse=0.6, bells=0.4), "b": _S(pad=0.5, pulse=0.8, bells=0.5, bass=0.3, hats=0.2)},
          ((0, "a"), (0.4, "b"), (0.8, "a")), bright=900),
    Style("night-drive", "Night Drive", "Dark synth pulse at night: tense, moving, never resolving.",
          ("dark", "tense", "electronic"), ("truecrime", "business"), 100, ("Em", "C", "Am", "B"),
          {"a": _S(pad=0.45, pulse=0.8, hats=0.3), "b": _S(pad=0.55, pulse=0.9, bass=0.6, hats=0.5, drums=0.5)},
          ((0, "a"), (0.3, "b"), (0.8, "a")), drums="halftime", bright=1100),
    Style("the-verdict", "The Verdict", "Dramatic: low strings and toms building to the decision.",
          ("dramatic", "tense", "epic"), ("truecrime", "history", "boxing"), 78, ("Cm", "Ab", "Eb", "G"),
          {"a": _S(pad=0.5, pulse=0.6, strings=0.3), "b": _S(pad=0.6, pulse=0.8, strings=0.6, drums=0.6),
           "c": _S(pad=0.7, pulse=0.7, strings=0.9, drums=0.9, bass=0.5)},
          ((0, "a"), (0.35, "b"), (0.65, "c"), (0.92, "a"))),
    # ---- history and documentary
    Style("old-maps", "Old Maps", "Period colour: plucked strings, warm pad and a slow, curious melody.",
          ("calm", "mysterious", "world"), ("history", "general"), 80, ("Dm", "C", "Bb", "C"),
          {"a": _S(pad=0.45, pizz=0.6), "b": _S(pad=0.5, pizz=0.6, strings=0.5, piano=0.3)},
          ((0, "a"), (0.4, "b"), (0.85, "a")), piano="melody"),
    Style("empires", "Empires", "Epic and solemn: low choir, strings and war drums.",
          ("epic", "dramatic", "triumphant"), ("history", "faith"), 88, ("Am", "F", "G", "Em"),
          {"a": _S(pad=0.5, choir=0.5, strings=0.3), "b": _S(pad=0.6, choir=0.6, strings=0.7, drums=0.7),
           "c": _S(pad=0.7, choir=0.8, strings=1.0, drums=1.0, bass=0.5)},
          ((0, "a"), (0.3, "b"), (0.6, "c"), (0.9, "b")), drums="tribal"),
    Style("documentary", "Field Notes", "A balanced documentary bed: piano and strings over a light pulse.",
          ("calm", "inspiring", "emotional"), ("general", "history", "psychology", "business"), 90, ("C", "Am", "F", "G"),
          {"a": _S(pad=0.45, piano=0.8, pulse=0.3), "b": _S(pad=0.5, piano=0.7, pulse=0.5, strings=0.5)},
          ((0, "a"), (0.4, "b"), (0.85, "a"))),
    # ---- business
    Style("quarterly", "Quarterly", "Clean and modern: fast plucked arpeggios, a light kick, an upbeat lift.",
          ("upbeat", "inspiring", "electronic"), ("business", "entertainment", "general"), 110, ("C", "G", "Am", "F"),
          {"a": _S(pad=0.4, piano=0.6, hats=0.4), "b": _S(pad=0.5, piano=0.6, hats=0.5, drums=0.6, bass=0.5)},
          ((0, "a"), (0.25, "b"), (0.85, "a")), piano="arp16", drums="four"),
    Style("bull-run", "Bull Run", "Driving and confident: pulsing bass, claps and bright chords.",
          ("upbeat", "action", "inspiring"), ("business", "entertainment"), 118, ("G", "D", "Em", "C"),
          {"a": _S(pad=0.45, pulse=0.6, hats=0.5), "b": _S(pad=0.5, pulse=0.7, hats=0.6, drums=0.8, bass=0.6, piano=0.4)},
          ((0, "a"), (0.2, "b"), (0.9, "a")), piano="chords", drums="backbeat"),
    Style("market-crash", "Market Crash", "Tension for the deal and the fall: a nervous pulse and dark bass.",
          ("tense", "dark", "electronic"), ("business", "truecrime"), 104, ("Am", "Am", "F", "E"),
          {"a": _S(pad=0.4, pulse=0.8, hats=0.4), "b": _S(pad=0.5, pulse=0.9, bass=0.6, hats=0.5, drums=0.6)},
          ((0, "a"), (0.4, "b"), (0.85, "a")), drums="halftime"),
    # ---- psychology
    Style("inner-voice", "Inner Voice", "Intimate ambient: soft pads and slow bells that leave room for thought.",
          ("calm", "ambient", "mysterious"), ("psychology", "faith"), 60, ("Emaj7", "C#m7", "Amaj7", "B"),
          {"a": _S(pad=0.6, bells=0.4), "b": _S(pad=0.7, bells=0.5, piano=0.3)},
          ((0, "a"), (0.5, "b"), (0.85, "a")), piano="sparse", bright=900),
    Style("thought-loop", "Thought Loop", "Uneasy and minimal: a repeating pulse that never quite settles.",
          ("tense", "minimal", "mysterious"), ("psychology", "truecrime"), 90, ("Am", "Am", "Fmaj7", "E"),
          {"a": _S(pad=0.35, pulse=0.7, piano=0.3), "b": _S(pad=0.45, pulse=0.8, piano=0.4, bells=0.3, hats=0.2)},
          ((0, "a"), (0.5, "b"), (0.9, "a")), piano="sparse"),
    # ---- faith
    Style("morning-light", "Morning Light", "Reverent and warm: a hymn-like choir and gentle piano.",
          ("calm", "inspiring", "emotional"), ("faith",), 64, ("F", "Bb", "F/A", "C"),
          {"a": _S(pad=0.4, choir=0.6, piano=0.6), "b": _S(pad=0.5, choir=0.8, piano=0.6, strings=0.5)},
          ((0, "a"), (0.4, "b"), (0.85, "a")), piano="chords", bright=1000),
    Style("still-waters", "Still Waters", "Peaceful and spacious: harp-like plucks, pads and a soft choir.",
          ("calm", "ambient", "romantic"), ("faith", "psychology"), 58, ("D", "G/D", "A", "Bm"),
          {"a": _S(pad=0.5, pizz=0.5), "b": _S(pad=0.6, pizz=0.5, choir=0.5)},
          ((0, "a"), (0.5, "b"), (0.9, "a")), piano="arp8"),
    # ---- entertainment
    Style("red-carpet", "Red Carpet", "Glossy and upbeat: piano chords, claps, bass and a bright lift.",
          ("upbeat", "playful", "inspiring"), ("entertainment",), 116, ("A", "E", "F#m", "D"),
          {"a": _S(pad=0.4, piano=0.7, hats=0.4, bass=0.4), "b": _S(pad=0.5, piano=0.7, hats=0.6, drums=0.8, bass=0.6, strings=0.4)},
          ((0, "a"), (0.2, "b"), (0.9, "a")), piano="chords", drums="backbeat"),
    Style("behind-the-scenes", "Behind the Scenes", "Playful pizzicato and light percussion: curious and fun.",
          ("playful", "upbeat", "calm"), ("entertainment", "general"), 104, ("Bb", "Gm", "Eb", "F"),
          {"a": _S(pad=0.3, pizz=0.8), "b": _S(pad=0.35, pizz=0.8, hats=0.4, drums=0.4, bass=0.4)},
          ((0, "a"), (0.3, "b"), (0.85, "a")), drums="backbeat"),
    Style("lofi-notes", "Lo-fi Notes", "Lo-fi: dusty electric piano, lazy swung drums and vinyl crackle.",
          ("lofi", "calm", "chill"), ("entertainment", "psychology", "business", "general"), 80,
          ("Ebmaj7", "Cm7", "Fm7", "Bb7"),
          {"a": _S(epiano=0.8, dust=1.0, bass=0.4), "b": _S(epiano=0.8, dust=1.0, bass=0.5, drums=0.7, hats=0.5)},
          ((0, "a"), (0.15, "b"), (0.9, "a")), piano="chords", drums="lofi", swing=0.28, bright=1000),
    Style("dark-glamour", "Dark Glamour", "Darker synths for the controversy: a slow beat and a moody pad.",
          ("dark", "dramatic", "electronic"), ("entertainment", "truecrime"), 86, ("Fm", "Db", "Ab", "Eb"),
          {"a": _S(pad=0.5, bass=0.4, hats=0.3), "b": _S(pad=0.6, bass=0.6, hats=0.4, drums=0.7, bells=0.3)},
          ((0, "a"), (0.3, "b"), (0.85, "a")), drums="halftime", bright=1000),
]
BY_KEY = {s.key: s for s in STYLES}


def find(key: str) -> Style:
    if key not in BY_KEY:
        raise KeyError(f"No studio score called {key!r}.")
    return BY_KEY[key]


def section_at(style: Style, t: float, duration: float) -> str:
    frac = t / max(duration, 1e-6)
    cur = style.arc[0][1]
    for f, name in style.arc:
        if frac + 1e-9 >= f:
            cur = name
    return cur


# ------------------------------------------------------------------ the bar renderer
_DRUMS = {  # 16 steps: (voice, step, velocity)
    "anthem": [("tom1", 0, 1.0), ("tom2", 8, 0.7)],
    "four": [("kick", s, 1.0) for s in (0, 4, 8, 12)] + [("clap", 4, 0.7), ("clap", 12, 0.7)],
    "backbeat": [("kick", 0, 1.0), ("kick", 6, 0.6), ("kick", 10, 0.8), ("snare", 4, 0.8), ("snare", 12, 0.8)],
    "halftime": [("kick", 0, 1.0), ("kick", 3, 0.5), ("snare", 8, 0.8)],
    "lofi": [("kick", 0, 0.9), ("kick", 7, 0.5), ("kick", 10, 0.7), ("snare", 4, 0.6), ("snare", 12, 0.65)],
    "tribal": [("tom1", 0, 1.0), ("tom1", 3, 0.6), ("tom2", 6, 0.7), ("tom1", 8, 0.9), ("tom2", 11, 0.6), ("tom2", 12, 0.8),
               ("tom2", 14, 0.5)],
    "tick": [("thump", 0, 0.8)],
}


class Score:
    def __init__(self, style: Style, duration: float, seed: int = 7):
        self.s = style
        self.duration = duration
        self.rng = np.random.default_rng(seed + zlib.crc32(style.key.encode()) % 1000)
        self.memo = {}
        self.motif = self._motif(np.random.default_rng(zlib.crc32(style.key.encode())))

    def once(self, key, make):
        if key not in self.memo:
            self.memo[key] = make()
        return self.memo[key]

    def _motif(self, rng):
        """A two-bar melody (chord-tone degrees and beats), repeated with small changes: something to remember."""
        slots = [(0.0, 1.5), (1.5, 0.5), (2.0, 2.0), (4.0, 1.0), (5.0, 1.0), (6.0, 2.0)]
        return [(t, d, int(rng.integers(1, 4))) for t, d in slots if rng.random() > 0.15 or t == 0.0]

    def _swing(self, t_beats):
        """Delay the off-beat eighths for a swung feel."""
        if not self.s.swing:
            return t_beats
        frac = t_beats % 1.0
        return t_beats + (self.s.swing * 0.5 if abs(frac - 0.5) < 1e-6 else 0.0)

    def render(self, L, R, bi, origin=0.0):
        s = self.s
        beat, bar = s.beat, s.bar
        t0 = bi * bar
        if t0 >= self.duration:
            return
        sec = section_at(s, t0 + 0.01, self.duration)
        lv = s.sections[sec]
        prog = s.lift if (s.lift and sec in s.lift_in) else s.prog
        low, tones = chord(prog[bi % len(prog)])
        fs = [_midi_hz(m) for m in tones]
        o = t0 - origin
        last = t0 + bar >= self.duration - 0.01

        def put(x, at, pan=0.0):
            if x.ndim == 2:
                _add(L, x[0], at)
                _add(R, x[1], at)
            else:
                _add(L, x * (1 - max(0, pan)), at)
                _add(R, x * (1 + min(0, pan)), at)

        if lv["pad"]:
            p = self.once(("pad", tuple(fs), s.bright), lambda: sports._pad(fs, bar, bright=s.bright)) * lv["pad"]
            _add(L, p, o)
            _add(R, np.roll(p, 220), o)
        if lv["strings"]:
            st = self.once(("str", tuple(fs)), lambda: sports._pad([f * 2 for f in fs[1:]], bar, bright=2600, detune=0.006,
                                                                    att=1.4)) * lv["strings"] * 0.6
            _add(L, np.roll(st, 300), o)
            _add(R, st, o)
        if lv["choir"]:
            ch = self.once(("choir", tuple(fs)), lambda: _choir(fs[1:], bar)) * lv["choir"]
            _add(L, ch, o)
            _add(R, np.roll(ch, 400), o)
        if lv["piano"]:
            self._keys(put, lambda f: self.once(("piano", f), lambda: _room(sports._piano(f, 2.4, vel=1.0))),
                       fs, lv["piano"], o, bi, s.piano)
        if lv["epiano"]:
            self._keys(put, lambda f: self.once(("ep", f), lambda: _room(_epiano(f, 2.0), rt=1.2, wet=0.22)),
                       [f * 2 for f in fs], lv["epiano"], o, bi, s.piano)
        if lv["pizz"]:
            arp = [fs[1] * 2, fs[2] * 2, fs[3] * 2, fs[2] * 2, fs[1] * 4, fs[3] * 2, fs[2] * 2, fs[3] * 2]
            for k, f in enumerate(arp):
                x = self.once(("pizz", f), lambda: _room(_pizz(f), rt=1.4, wet=0.3)) * lv["pizz"] * (0.8 + 0.2 * (k % 2 == 0))
                put(x, o + self._swing(k * 0.5) * beat)
        if lv["bells"]:
            for k, m in enumerate((tones[3] + 24, tones[2] + 24) if bi % 2 == 0 else (tones[1] + 24,)):
                f = _midi_hz(m)
                put(self.once(("bell", f), lambda: _room(_bell(f), rt=2.2, wet=0.35)) * lv["bells"], o + k * 2 * beat)
        if lv["pulse"]:
            f = _midi_hz(low)
            for e in range(8):
                pl = self.once(("pluck", f), lambda: sports._pluck(f, 0.3)) * lv["pulse"] * (1.0 if e % 2 == 0 else 0.7)
                _add(L, pl, o + self._swing(e * 0.5) * beat)
                _add(R, pl, o + self._swing(e * 0.5) * beat)
        if lv["bass"]:
            f = _midi_hz(low - 12 if low >= 40 else low)
            if s.drums in ("four", "backbeat"):
                hits = [(0, 1.5), (1.5, 0.5), (2, 1.5), (3.5, 0.5)]
            else:
                hits = [(0, 2.0), (2, 2.0)]
            for at, d in hits:
                b = self.once(("bass", f, d), lambda: _bass(f, d * beat)) * lv["bass"]
                _add(L, b, o + self._swing(at) * beat)
                _add(R, b, o + self._swing(at) * beat)
        if lv["drums"]:
            self._drums(put, lv["drums"], o, sec, bi)
        if lv["hats"]:
            for e in range(8):
                h = self.once(("hat", e % 4 == 3), lambda: _hat(open_=(e % 4 == 3))) * lv["hats"] * (0.6 + 0.4 * (e % 2))
                put(h, o + self._swing(e * 0.5) * beat, pan=0.25)
        if lv["dust"]:
            d = self.once(("dust", bi % 4), lambda: _dust(bar, bi % 4)) * lv["dust"]
            _add(L, d, o)
            _add(R, np.roll(d, 997), o)
        if last and lv["piano"]:  # the last bar rings out on the tonic of the progression
            f = _midi_hz(chord(s.prog[0])[1][1] + 12)
            put(self.once(("piano", f), lambda: _room(sports._piano(f, 2.4))) * lv["piano"], o + bar - beat)

    def _keys(self, put, note, fs, level, o, bi, mode):
        beat = self.s.beat
        if mode in ("arp8", "arp16"):
            arp = [fs[0] * 2, fs[1] * 2, fs[2] * 2, fs[3] * 2, fs[2] * 2, fs[1] * 2, fs[3] * 2, fs[2] * 2]
            step = 0.5 if mode == "arp8" else 0.25
            n = int(4 / step)
            for k in range(n):
                f = arp[k % len(arp)] * (2 if mode == "arp16" and k % 4 == 3 else 1)
                v = level * (0.8 + 0.2 * self.rng.random()) * (0.6 if mode == "arp16" else 1.0)
                put(note(f) * np.float32(v * 1.3), o + self._swing(k * step) * beat)
        elif mode == "chords":
            hits = (0, 2) if self.s.bpm < 90 else (0, 1.5, 2.5)
            for at in hits:
                for f in fs[1:]:
                    put(note(f) * np.float32(level * 0.7), o + self._swing(at) * beat)
            put(note(fs[0]) * np.float32(level * 0.6), o)
        elif mode == "sparse":
            put(note(fs[0] * 2) * np.float32(level), o)
            if self.rng.random() > 0.3:
                put(note(fs[3] * 2) * np.float32(level * 0.8), o + 2 * beat)
            if self.rng.random() > 0.6:
                put(note(fs[2] * 4) * np.float32(level * 0.5), o + 3 * beat)
        elif mode == "melody":
            # the left hand: the chord low and soft; the right hand: the motif on chord tones an octave up
            put(note(fs[0]) * np.float32(level * 0.55), o)
            put(note(fs[2]) * np.float32(level * 0.4), o + 2 * beat)
            half = bi % 2
            phrase = (bi // 4) % 2
            for t, d, deg in self.motif:
                if (t >= 4) != bool(half):
                    continue
                f = fs[min(3, deg + (1 if phrase and deg < 3 else 0))] * 2
                put(note(f) * np.float32(level * 0.95), o + (t - 4 * half) * beat)

    def _drums(self, put, level, o, sec, bi):
        beat = self.s.beat
        pat = list(_DRUMS[self.s.drums])
        if self.s.drums == "anthem" and sec in ("peak", "triumph"):
            pat.append(("tom2", 12, 0.7))
        if self.s.drums == "tick":
            for e in range(8):
                t = self.once(("tick", e % 2), lambda: _hat(vel=0.6 + 0.4 * (e % 2 == 0)))
                put(t * level, o + e * 0.5 * beat, pan=0.3)
        for voice, step, vel in pat:
            make = {"tom1": lambda: sports._tom(70, 0.8, 1.0), "tom2": lambda: sports._tom(95, 0.8, 1.0),
                    "kick": _kick, "snare": _snare, "clap": lambda: _snare(clap=True),
                    "thump": lambda: _kick(0.7)}[voice]
            x = self.once(("drum", voice), make)
            put(x * np.float32(level * vel), o + self._swing(step / 4) * beat)
        if self.s.drums == "lofi" and bi % 4 == 3:
            put(self.once(("drum", "snare"), _snare) * np.float32(level * 0.35), o + 3.75 * beat)


# ------------------------------------------------------------------ writing
def _sports_sections(duration):
    """The sports score as a library track: its own six moods spread over the length."""
    marks = ((0, "nostalgic"), (0.14, "tension"), (0.3, "build"), (0.55, "peak"), (0.82, "triumph"))
    out = []
    for i, (f, m) in enumerate(marks):
        end = marks[i + 1][0] if i + 1 < len(marks) else 1.0
        out.append((f * duration, end * duration + (2.0 if end == 1.0 else 0), m))
    return out


def _fade_file(path, fin, fout):
    """Fade the head and tail of a 16-bit stereo WAV in place (only those samples are touched)."""
    with wave.open(str(path)) as w:
        frames = w.getnframes()
    start = Path(path).stat().st_size - frames * 4
    x = np.memmap(path, dtype="<i2", mode="r+", offset=start, shape=(frames, 2))
    a, b = min(_n(fin), frames // 2), min(_n(fout), frames // 2)
    if a:
        x[:a] = (x[:a] * np.linspace(0, 1, a)[:, None]).astype("<i2")
    if b:
        x[frames - b:] = (x[frames - b:] * np.linspace(1, 0, b)[:, None]).astype("<i2")
    x.flush()
    del x


def render(key: str, path, duration: float, seed: int = 7, level_db: float = -1.0, progress=None, cancelled=None):
    """Write the style `key` as a 16-bit stereo WAV of `duration` seconds (fades in 0.4 s, out over the last 3 s)."""
    style = find(key)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    duration = max(4.0, float(duration))
    if style.sports:
        sports.bed_wav(path, duration, _sports_sections(duration), seed=seed, level_db=level_db,
                       progress=progress, cancelled=cancelled)
        _fade_file(path, 0.4, min(3.0, duration / 4))   # a library track starts and ends gently
        return path
    sc = Score(style, duration, seed)
    bar = style.bar
    total = _n(duration)
    per = max(1, int(60 / bar))
    piece = _n(per * bar)
    tail = _n(bar + 3.5)
    nbars = int(duration / bar) + 2
    fin, fout = _n(0.4), _n(min(3.0, duration / 4))
    peak = 1e-9
    with tempfile.NamedTemporaryFile(dir=path.parent, suffix=".f32", delete=False) as raw:
        tmp = Path(raw.name)
    try:
        carry = np.zeros((2, tail), np.float32)
        with open(tmp, "wb") as fh:
            for start_bar in range(0, nbars, per):
                if cancelled and cancelled():
                    raise RuntimeError("Cancelled by you.")
                origin = start_bar * bar
                i0 = _n(origin)
                if i0 >= total:
                    break
                L = np.zeros(piece + tail, np.float32)
                R = np.zeros(piece + tail, np.float32)
                for bi in range(start_bar, min(nbars, start_bar + per)):
                    sc.render(L, R, bi, origin)
                L[:tail] += carry[0]
                R[:tail] += carry[1]
                n = min(piece, total - i0)
                carry = np.stack([L[n:n + tail], R[n:n + tail]]) if n == piece else carry * 0
                block = np.stack([L[:n], R[:n]])
                idx = np.arange(i0, i0 + n)
                env = np.clip(idx / max(1, fin), 0, 1) * np.clip((total - idx) / max(1, fout), 0, 1)
                block = block * env.astype(np.float32)
                peak = max(peak, float(np.max(np.abs(block))) if n else 0.0)
                fh.write(np.ascontiguousarray(block.T).astype(np.float32).tobytes())
                if progress:
                    progress(min(0.95, (i0 + n) / total * 0.9))
        scale = 10 ** (level_db / 20) / peak
        with wave.open(str(path), "wb") as w, open(tmp, "rb") as fh:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(SR)
            while True:
                buf = fh.read(SR * 8 * 10)
                if not buf:
                    break
                x = np.frombuffer(buf, np.float32) * scale
                w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
        if progress:
            progress(1.0)
    finally:
        tmp.unlink(missing_ok=True)
    return path


def catalog():
    """The studio scores for the library (no audio: a preview is rendered on request)."""
    return [{"id": f"studio:{s.key}", "kind": "studio", "title": s.title, "about": s.about, "moods": list(s.moods),
             "niches": list(s.niches), "bpm": 84 if s.sports else s.bpm, "artist": "Casefile Studio (original)",
             "license": "Original music made by Casefile Studio (synthesised, no samples). Free to use, no credit needed.",
             "source": "studio"} for s in STYLES]
