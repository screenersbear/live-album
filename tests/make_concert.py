"""Build test concerts from real recordings, with the true song edges written down.

Real songs (from librosa's free example set), real talking (LibriSpeech readings) and real clapping
(ESC-50) are laid out like a show: crowd, songs, applause, banter, an encore break, and one pair of songs
that run straight into each other. A crowd murmur sits under everything, like a room.

    python3 tests/make_concert.py OUT_FOLDER          -> concert files + truth.json
"""
import json
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

import numpy as np

RATE = 48000
CLIPS = Path(__file__).parent / "clips"
LIBROSA = "https://raw.githubusercontent.com/librosa/data/main/audio/"
ESC = "https://raw.githubusercontent.com/karolpiczak/ESC-50/master/audio/"
SONGS = ["Kevin_MacLeod_-_Vibe_Ace.hq.ogg", "Karissa_Hobbs_-_Lets_Go_Fishin.hq.ogg",
         "admiralbob77_-_Choice_-_Drum-bass.hq.ogg", "442789__lena-orsa__happy-music-pistachio-ice-cream-ragtime.hq.ogg",
         "Hungarian_Dance_number_5_-_Allegro_in_F_sharp_minor_(string_orchestra).hq.ogg",
         "Kevin_MacLeod_-_P_I_Tchaikovsky_Dance_of_the_Sugar_Plum_Fairy.hq.ogg"]
TITLES = ["Vibe Ace", "Let's Go Fishin", "Choice", "Pistachio Ice Cream", "Hungarian Dance", "Sugar Plum Fairy"]
TALK = ["5703-47212-0000.hq.ogg", "3436-172162-0000.hq.ogg", "198-209-0000.hq.ogg"]
CLAPS = ["1-104089-A-22.wav", "1-104089-B-22.wav", "1-105224-A-22.wav", "1-110537-A-22.wav", "1-115920-A-22.wav", "1-115920-B-22.wav", "1-115921-A-22.wav", "1-94036-A-22.wav", "2-25292-A-22.wav", "2-25293-A-22.wav", "2-57733-A-22.wav", "2-60900-A-22.wav"]


def fetch():
    CLIPS.mkdir(exist_ok=True)
    for name in SONGS + TALK:
        _get(LIBROSA + urllib.request.quote(name), CLIPS / name)
    for name in CLAPS:
        _get(ESC + name, CLIPS / name)


def _get(url, path):
    if not path.exists():
        urllib.request.urlretrieve(url, path)


def load(name, seconds=None):
    args = ["ffmpeg", "-loglevel", "error", "-i", str(CLIPS / name), "-ac", "2", "-ar", str(RATE)]
    if seconds:
        args += ["-t", str(seconds)]
    raw = subprocess.run(args + ["-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype="<f4").reshape(-1, 2).astype(np.float64)


def level(x, db):
    rms = np.sqrt(np.mean(x ** 2)) + 1e-9
    return x * (10 ** (db / 20) / rms)


def audible(x, floor_db=-50):
    """First and last sample of a song that can be heard (10 ms blocks above -50 dBFS)."""
    block = RATE // 100
    mono = x.mean(axis=1)
    n = len(mono) // block
    db = 10 * np.log10(np.mean(mono[:n * block].reshape(n, block) ** 2, axis=1) + 1e-12)
    loud = np.where(db > floor_db)[0]
    return int(loud[0] * block), int((loud[-1] + 1) * block)


def applause(seconds, rng, db=-20):
    """Several clapping recordings layered and offset, swelling in and dying away."""
    n = int(seconds * RATE)
    out = np.zeros((n, 2))
    for name in rng.choice(CLAPS, 5, replace=False):
        clip = load(name)
        clip = clip[np.argmax(np.abs(clip[:, 0]) > 0.02):]  # skip silence at the start
        pos = int(rng.uniform(0, 0.6) * RATE)
        while pos < n and len(clip):
            take = min(len(clip), n - pos)
            out[pos:pos + take] += clip[:take] * rng.uniform(0.6, 1.0)
            pos += take
    env = np.minimum(1, np.linspace(0, 6, n)) * np.minimum(1, np.linspace(seconds / 1.2, 0, n))
    return level(out, db) * env[:, None]


def talk(seconds, rng):
    parts, total = [], 0
    while total < seconds:
        clip = load(TALK[rng.integers(len(TALK))])
        parts += [clip, np.zeros((int(RATE * rng.uniform(0.4, 1.2)), 2))]
        total += (len(clip) + len(parts[-1])) / RATE
    out = np.concatenate(parts)[:int(seconds * RATE)]
    return level(out, -21)


def say(text, rng):
    """Words spoken on stage. With espeak-ng (free, on the test machines) they are the real words, so the
    transcript can be tested; without it, a reading of the same length stands in."""
    if shutil.which("espeak-ng"):
        raw = subprocess.run(["espeak-ng", "-s", "150", "--stdout", text], capture_output=True, check=True).stdout
        x = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", "-", "-ac", "2", "-ar", str(RATE), "-f", "f32le", "-"],
                           input=raw, capture_output=True, check=True).stdout
        x = np.frombuffer(x, dtype="<f4").reshape(-1, 2).astype(np.float64)
        return level(np.concatenate([x, np.zeros((int(RATE * 0.6), 2))]), -21)
    return talk(0.42 * len(text.split()) + 0.6, rng)


def murmur(n, rng):
    """A quiet room: filtered noise that drifts, standing in for a crowd between songs."""
    noise = rng.standard_normal((n, 2))
    kernel = np.hanning(64) / np.hanning(64).sum()
    for c in range(2):
        noise[:, c] = np.convolve(noise[:, c], kernel, mode="same")
    return level(noise, -46)


LAYOUTS = {
    # A club show: clear gaps, one long talk, one segue, an encore break.
    "club": [("crowd", 9), ("song", 0), ("clap", 7), ("talk", 24), ("song", 1), ("clap", 6), ("song", 2),
             ("clap", 5), ("talk", 7), ("song", 3), ("segue", 0), ("song", 4), ("clap", 32), ("song", 5),
             ("clap", 12)],
    # A festival set: talking first, cheering over a song's start, a 2-second gap, the singer talking over
    # the last chord, a segue and a long encore break.
    "festival": [("talk", 14), ("song", 2, "clap_in"), ("clap", 2), ("song", 0), ("clap", 4), ("talk", 30),
                 ("song", 5, "talk_out"), ("clap", 3), ("song", 1), ("segue", 0), ("song", 3), ("clap", 20),
                 ("song", 4), ("clap", 8)],
    # A harder night: a song with a dead-quiet breakdown in the middle, a thank-you and a spoken intro between
    # songs, and the singer talking over the band noodling (talk, not a song).
    "hard": [("crowd", 6), ("song", 0), ("clap", 6), ("say", "Thank you so much, you are amazing tonight."),
             ("clap", 2), ("say", "This next one is called Let's Go Fishin."), ("song", 1, "breakdown"), ("clap", 7),
             ("tuning", 24, 4), ("say", "Thanks everybody. Here is one called Pistachio Ice Cream."),
             ("song", 3), ("clap", 5), ("crowd", 6), ("song", 5), ("clap", 6),
             ("say", "This last one is Hungarian Dance."), ("song", 4), ("clap", 10)],
}


def build(out_dir, seed=7, layout="club"):
    """Lay out a show. Returns the true list of songs with their sample-exact edges."""
    fetch()
    rng = np.random.default_rng(seed)
    plan = LAYOUTS[layout]
    pieces, truth, parts, pos = [], [], [], 0
    for kind, value, *extra in plan:
        text = ""
        if kind == "song":
            x = level(load(SONGS[value]), -16)
            if "breakdown" in extra:    # the band stops dead for 3.5 s in the middle, then comes back
                mid = len(x) // 2
                x = np.concatenate([x[:mid], np.zeros((int(RATE * 3.5), 2)), x[mid:]])
            first, last = audible(x)
            if "clap_in" in extra:      # the crowd still cheering as the song starts
                over = applause(4, rng, db=-22)
                x = x.copy()
                x[first:first + len(over)] += over[: len(x) - first]
            if "talk_out" in extra:     # the singer talks over the last chord
                words = talk(3, rng)
                x = x.copy()
                start = max(0, last - len(words) + RATE)
                x[start:start + len(words)] += words[: len(x) - start]
            truth.append({"start": pos / RATE, "end": (pos + len(x)) / RATE, "name": SONGS[value].split(".")[0],
                          "title": TITLES[value],
                          "sound_start": (pos + first) / RATE, "sound_end": (pos + last) / RATE})
        elif kind == "segue":
            continue
        elif kind == "clap":
            x = applause(value, rng)
        elif kind == "talk":
            x = talk(value, rng)
        elif kind == "say":
            x, text = say(value, rng), value
        elif kind == "tuning":          # talking over the band noodling quietly underneath
            words = talk(value, rng)
            under = level(load(SONGS[extra[0]], value)[:len(words)], -31)
            x = words + under[:len(words)]
        else:
            x = applause(value, rng, db=-30)
        pieces.append(x)
        parts.append({"kind": kind, "start": pos / RATE, "end": (pos + len(x)) / RATE, "text": text})
        pos += len(x)
    show = np.concatenate(pieces)
    show += murmur(len(show), rng)
    show = np.clip(show, -1, 1).astype("<f4")
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    wav = out / "concert-master.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "f32le", "-ar", str(RATE), "-ac", "2", "-i", "-",
                    "-c:a", "pcm_s24le", str(wav)], input=show.tobytes(), check=True)
    segues = sum(1 for kind, *_ in plan if kind == "segue")
    (out / "truth.json").write_text(json.dumps({"rate": RATE, "songs": truth, "segues": segues, "parts": parts}, indent=1))
    return wav, truth


def as_video(wav, out, codec="libopus", bitrate="160k"):
    """The same show as a video file, like one downloaded from a video site."""
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=0x13803F:s=640x360:r=5",
                    "-i", str(wav), "-shortest", "-c:v", "libx264", "-preset", "ultrafast", "-tune", "stillimage",
                    "-c:a", codec, "-b:a", bitrate, str(out)], check=True)
    return out


if __name__ == "__main__":
    folder = Path(sys.argv[1] if len(sys.argv) > 1 else "test-concert")
    master, songs = build(folder)
    as_video(master, folder / "concert.mkv")
    print(json.dumps(songs, indent=1))
