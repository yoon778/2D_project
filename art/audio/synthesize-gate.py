"""Bake the gate-open cue from celadon_noise's CC0 iron-gate field recording.

Source: https://freesound.org/people/celadon_noise/sounds/399448/
The checked-in MP3 is the public HQ preview. FFmpeg is only needed to rebake it.
"""
from pathlib import Path
import subprocess
import sys


HERE = Path(__file__).resolve().parent
SOURCE = HERE / "cemeterygate1-preview.mp3"
OUTPUT = HERE.parents[1] / "game/assets/audio/gate_open.wav"


def bake(destination):
    # Keep the rising hinge creak and its release. Shorten the motion without
    # raising its pitch, and fade the tail before it masks nearby footsteps.
    filters = ",".join((
        "atrim=start=0.035:end=1.92", "asetpts=PTS-STARTPTS",
        "highpass=f=65", "atempo=1.28",
        "afade=t=in:d=0.008", "afade=t=out:st=1.36:d=0.10",
        "atrim=end=1.46", "volume=-1dB",
    ))
    subprocess.run([
        "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
        "-i", str(SOURCE), "-af", filters, "-ac", "1", "-ar", "44100",
        "-c:a", "pcm_s16le", "-map_metadata", "-1", "-bitexact", str(destination),
    ], check=True)


if __name__ == "__main__":
    bake(Path(sys.argv[1]) if len(sys.argv) > 1 else OUTPUT)
