"""Listening to the words, on this Mac. A free speech model (Whisper "base", run by faster-whisper, about 145 MB,
fetched once by Setup and then used offline) writes down what is said between songs. Two things come of it:

- "This next one is called…" goes with the song it introduces: the cut moves to just before those words, and they
  ride on the start of that song, where "Cut out the talking" can still lift them off. A thank-you stays on the
  end of the song before.
- A title said out loud ("…called Pistachio Ice Cream") names that song when there's no setlist.

If the package or the model isn't there, or he turns it off in Settings, nothing here runs and the show is cut
as before.
"""
import re
from pathlib import Path

import numpy as np

from .cutpoint import applause_end, quietest, zero_crossing
from .listen import RATE, wav_samples
from .settings import support

MODEL = "base"
SIZE_MB = 145
MAX_TALK = 30 * 60.0         # never write down more than half an hour of talk per show

INTRO = re.compile(                 # words that bring on a song, not any sentence that says "called"
    r"\b(next (one|song|tune|number)|last (one|song|tune)|one more (song|for you)|"
    r"(this|here's|here is) (one|a song|a new one|another one)|(one|song|tune|this|it)('s| is)? called|"
    r"this (one|song) (is|goes)|se llama|la (próxima|siguiente|última))\b", re.I)
THANKS = re.compile(r"\b(thank(s| you)|cheers|appreciate|gracias|you('re| are) (amazing|beautiful|great|wonderful))\b",
                    re.I)
_TAIL = r"\s+[\"“']?(?P<title>[^\"”.!?]+?)[\"”']?\s*[.!?]*$"
NAMED = [re.compile(r"\b(?:called|se llama)" + _TAIL, re.I),                   # "called" says it best
         re.compile(r"\b(?:next|last|this) (?:one|song)(?:'s| is)" + _TAIL, re.I)]
CHATTER = {"the", "a", "an", "for", "you", "this", "that", "it", "about", "from", "by", "one", "song", "new",
           "called", "all", "everybody", "y'all"}

_model = None


def models_dir():
    folder = support() / "models"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def available():
    try:
        import faster_whisper  # noqa: F401
    except Exception:
        return False
    return True


def load():
    """The speech model, or None. First use fetches it if Setup didn't (once; offline after that)."""
    global _model
    if _model is None and available():
        try:
            from faster_whisper import WhisperModel
            _model = WhisperModel(MODEL, device="cpu", compute_type="int8", download_root=str(models_dir()))
        except Exception:
            _model = False
    return _model or None


def downloaded():
    return any(Path(models_dir()).glob(f"*whisper-{MODEL}*"))


def talk_spans(frames, pad=0.5, join=1.5, least=1.0):
    """[(start, end)] where someone talks, merged and padded, from the sound model's speech score."""
    on = np.asarray(frames.speech) > 0.4
    if getattr(frames, "singing", None) is not None:
        on &= np.asarray(frames.singing) < 0.35
    spans, start = [], None
    for t, flag in zip(frames.times, on):
        if flag and start is None:
            start = t
        elif not flag and start is not None:
            spans.append([start, t])
            start = None
    if start is not None:
        spans.append([start, float(frames.times[-1])])
    merged = []
    for a, b in spans:
        if merged and a - merged[-1][1] < join:
            merged[-1][1] = b
        else:
            merged.append([a, b])
    return [(max(0.0, a - pad), b + pad) for a, b in merged if b - a >= least]


def listen(listen_path, spans, model=None, report=None):
    """Sentences said in those spans: [{"start", "end", "text"}] in show time. Language is found once, from
    the longest span, then used for the rest."""
    model = model or load()
    if model is None or not spans:
        return []
    samples = wav_samples(listen_path)
    spans = sorted(spans)
    total, kept = 0.0, []
    for a, b in spans:
        if total + (b - a) > MAX_TALK:
            break
        kept.append((a, b))
        total += b - a
    language = None
    longest = max(kept, key=lambda s: s[1] - s[0]) if kept else None
    out = []
    for n, (a, b) in enumerate([longest] + [s for s in kept if s != longest] if longest else []):
        audio = np.asarray(samples[int(a * RATE):int(b * RATE)], dtype=np.float32)
        if len(audio) < RATE // 2:
            continue
        segments, info = model.transcribe(audio, language=language, beam_size=1, word_timestamps=True,
                                          condition_on_previous_text=False, vad_filter=False)
        language = language or getattr(info, "language", None)
        out.extend(sentences(segments, a))
        if report:
            report("words", (n + 1) / len(kept))
    return sorted(out, key=lambda s: s["start"])


def sentences(segments, offset=0.0):
    """Split what was said into sentences, each with the time of its first and last word."""
    out, words = [], []

    def close():
        if words:
            text = " ".join(w.word.strip() for w in words).strip()
            if re.search(r"\w", text):
                out.append({"start": offset + words[0].start, "end": offset + words[-1].end, "text": text,
                            "sure": [round(float(getattr(w, "probability", 1.0)), 2) for w in words]})
            words.clear()

    for segment in segments:
        for w in (getattr(segment, "words", None) or []):
            words.append(w)
            if re.search(r"[.!?]$", w.word.strip()):
                close()
        close()
    return out


def kind(text):
    """"intro" for words that bring on the next song, "thanks" for a thank-you, else None."""
    if INTRO.search(text):
        return "intro"
    if THANKS.search(text):
        return "thanks"
    return None


def heard_title(text):
    """A song title said out loud in an introduction, or ""."""
    m = next((m for m in (p.search(text.strip()) for p in NAMED) if m), None)
    if not m:
        return ""
    title = re.sub(r"\s+", " ", m.group("title")).strip(" ,;:-")
    words = title.split()
    if not words or len(words) > 7 or all(w.lower() in CHATTER for w in words):
        return ""
    return " ".join(w if w.isupper() else w[:1].upper() + w[1:] for w in words)


def place(tracks, said, listen_path, master, rate, channels, intros_next=True):
    """Moves each cut that has an introduction before it to just before those words, and keeps any title heard.
    `said` is from listen(). Returns how many introductions went with their song."""
    samples = wav_samples(listen_path)
    moved = 0
    for prev, nxt in zip(tracks, tracks[1:]):
        if nxt["type"] != "song" or nxt.get("segue"):
            continue
        if prev["type"] == "song" and prev.get("talk_at") is not None:
            lo = prev["talk_at"]
        elif prev["type"] == "banter":
            lo = prev["start"] + 3.0          # a whole Speech track that is only an introduction stays one
        else:
            continue
        intros = [s for s in said if lo - 0.5 <= s["start"] < nxt["start"] and kind(s["text"]) == "intro"]
        if not intros:
            continue
        title = next((t for t in (_clear_title(s) for s in intros) if t), "")
        if title:
            nxt["heard_title"] = title
        if not intros_next:
            continue
        first = intros[0]["start"]
        floor = prev.get("music_end", prev["start"]) + 0.5 if prev["type"] == "song" else lo
        before = [s["end"] for s in said if s["end"] <= first and s["end"] >= floor]
        # Applause after a thank-you stays with it: the cut goes where it dies down, else just before the words.
        died = applause_end(samples, max(before) + 0.1, first) if before else None
        if died is not None and died < first - 0.1:
            a, b = died, first
        else:
            a, b = max(floor, first - 0.6), first + 0.05
        if b - a < 0.05 or b >= nxt["start"] - 0.5:
            continue
        sample = zero_crossing(master, rate, channels, quietest(samples, a, b))
        old = nxt["start"]
        prev["end"] = nxt["start"] = sample / rate
        nxt["start_sample"] = sample
        nxt["talk_until"] = old                 # the introduction rides on the start of its song
        nxt["intro_heard"] = intros[0]["text"]
        if prev["type"] == "song" and prev.get("talk_at") is not None and prev["talk_at"] >= nxt["start"] - 0.5:
            prev.pop("talk_at")                 # all of that talk was the introduction
        moved += 1
    return moved


def _clear_title(sentence, least=0.75):
    """The title in an introduction, only when the model was sure of those words: a misheard name is worse
    than "Song 3"."""
    title = heard_title(sentence["text"])
    sure = sentence.get("sure") or []
    n = len(title.split())
    if not title or (sure and sum(sure[-n:]) / len(sure[-n:]) < least):
        return ""
    return title


def name_heard(tracks):
    """A title said out loud names its song when nothing better has (no setlist, nothing on the video's page)."""
    named = 0
    for t in tracks:
        if t["type"] == "song" and t.get("heard_title") and t.get("title_from") in ("default", "", None):
            t["title"], t["title_from"] = t["heard_title"], "heard"
            named += 1
    return named
