"""
base.py — the SHAPE every video engine follows.

A video engine turns one start picture into one short moving clip (a "shot").
Every engine has the same method, so the rest of the app does not care which
engine runs:

    cost = engine.make_shot(start_image, prompt, seconds, seed, out_path, report)

    start_image  the first picture of the shot (a Path)
    prompt       how it should move, for example "slow push in, light moves on the glass"
    seconds      how long the shot is
    seed         a number for the AI (the same seed gives the same result again)
    out_path     where to save the .mp4 file
    report       a function to call with progress: report("Making shot 1", 40)
    cost         what it cost in US dollars (0 for the demo engine)

Engines:
    demo.py      FFmpeg slow zoom. No AI, free, about 1 second.   (card #16)
    comfyui.py   real AI video on this Mac, with ComfyUI.          (card #18)
    later        an OpenRouter or fal.ai engine, the same method.
"""
from typing import Protocol


class VideoError(Exception):
    """A video engine could not make a shot. The message is in simple words."""


class VideoEngine(Protocol):
    """The shape of a video engine. A class "follows" it if it has this method.

    It does not need to inherit from VideoEngine. Having the same method is enough.
    This class is only a written promise that every engine keeps.
    """

    def make_shot(self, start_image, prompt, seconds, seed, out_path, report):
        """Make one shot. Save it to out_path. Return the cost in US dollars."""
        ...
