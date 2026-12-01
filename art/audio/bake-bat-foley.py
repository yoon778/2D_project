"""Bake the bat cues from two different real prop hits, with no runtime DSP.

CC0: pasdepoisson, "Bat Bludgeoning", https://freesound.org/s/201217/
Public HQ preview: https://cdn.freesound.org/previews/201/201217_2900692-hq.mp3
The source WAVs are the mono, 44.1 kHz excerpts at 12.1955 s (180 ms)
and 29.6350 s (255 ms). Each contains one strike; neither contains a swing.
"""

from array import array
import math
from pathlib import Path
import sys
import wave


SOURCE = Path(__file__).resolve().parent
OUTPUT = SOURCE.parents[1] / "game/assets/audio"


def bake(source, output, *, body_gain, edge_gain, tail_start, tail_length, peak):
    with wave.open(str(SOURCE / source), "rb") as audio:
        rate = audio.getframerate()
        assert (rate, audio.getnchannels(), audio.getsampwidth()) == (44100, 1, 2)
        samples = array("h", audio.readframes(audio.getnframes()))
    if sys.byteorder == "big":
        samples.byteswap()

    # Separate the body of the strike from the brittle upper edge of the prop.
    # Keep its recorded attack and irregular texture; soften the room ring after it.
    rumble_alpha, body_alpha, edge_alpha = (
        1 - math.exp(-math.tau * freq / rate) for freq in (48, 360, 2600)
    )
    rumble = body = mid = 0.0
    signal = []
    for i, sample in enumerate(samples):
        t = i / rate
        rumble += rumble_alpha * (sample - rumble)
        dry = sample - rumble
        body += body_alpha * (dry - body)
        mid += edge_alpha * (dry - mid)
        edge = dry - mid
        attack = math.exp(-t / .013)
        value = mid + edge * (edge_gain + .45 * attack) + body_gain * body
        fade = min(1, t / .0004) * math.exp(-max(0.0, t - tail_start) / tail_length)
        fade *= min(1, (len(samples) - 1 - i) / (.018 * rate))
        signal.append(value * fade)

    gain = peak / max(map(abs, signal))
    result = array("h", (round(sample * gain) for sample in signal))
    if sys.byteorder == "big":
        result.byteswap()
    with wave.open(str(OUTPUT / output), "wb") as audio:
        audio.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        audio.writeframes(result.tobytes())


if __name__ == "__main__":
    bake("bat-foley-light.wav", "bat_hit.wav", body_gain=.55, edge_gain=.86,
         tail_start=.047, tail_length=.052, peak=23200)
    bake("bat-foley-heavy.wav", "bat_hit_heavy.wav", body_gain=1.10, edge_gain=.62,
         tail_start=.080, tail_length=.090, peak=24000)
