"""
demo.py — the DEMO video engine. No AI, free, about 1 second per shot.

It makes a slow zoom into the start picture with FFmpeg. The prompt and the seed
are ignored. Use it to test the whole flow without a GPU and without cost.

FFmpeg is a free program that makes and edits videos. We run it like a
command in the terminal, from Python, with subprocess.
"""
import subprocess

from PIL import Image

from app.config import settings
from app.services.video_engines.base import VideoError

# The longest FFmpeg may run for one shot (in seconds). A normal demo shot takes about 1 second.
FFMPEG_TIME_LIMIT = 120


class DemoEngine:
    """Follows the VideoEngine shape (base.py): it has make_shot()."""

    def make_shot(self, start_image, prompt, seconds, seed, out_path, report):
        """A slow zoom into start_image, `seconds` long. Save as .mp4. Return 0 (free)."""
        report("Making a demo shot", 0)
        check_picture(start_image)

        width = settings.VIDEO_WIDTH
        height = settings.VIDEO_HEIGHT
        frames = int(seconds * settings.FPS)            # for example 1 s × 24 = 24 pictures

        # The FFmpeg "filters", run one after the other:
        #   scale + crop : fill the video size, cutting the extra edges (any photo size works)
        #   zoompan      : zoom in slowly, from 1.00 to 1.08, around the middle
        fit = f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height}"
        zoom = (f"zoompan=z='1+0.08*on/{frames}'"
                f":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
                f":d={frames}:s={width}x{height}:fps={settings.FPS}")

        command = [
            "ffmpeg", "-nostdin", "-y", "-v", "error",  # -nostdin: never wait for the keyboard
                                                        # -y: replace the file; -v error: only show errors
            "-loop", "1", "-i", str(start_image),       # use the picture again and again as the input
            "-vf", fit + "," + zoom,                    # the filters
            "-frames:v", str(frames),                   # stop after this many pictures
            "-pix_fmt", "yuv420p",                      # the colour format every phone can play
            str(out_path),
        ]
        run_ffmpeg(command)

        report("Demo shot ready", 100)
        return 0


def check_picture(path):
    """Stop with a clear VideoError if the start picture cannot be opened.

    We check first, because FFmpeg with "-loop 1" tries a broken picture again
    and again, forever, instead of failing.
    """
    try:
        with Image.open(path) as picture:
            picture.verify()                # reads the file and checks it is a real picture
    except Exception:
        raise VideoError("Could not make the video: the start picture is broken.")


def run_ffmpeg(command):
    """Run FFmpeg. If it fails, stop with a VideoError in simple words.

    stdin=DEVNULL gives FFmpeg no keyboard. Without it, FFmpeg can wait forever
    for a key press when it runs in the background (a worker, or a test run).
    """
    try:
        result = subprocess.run(command, capture_output=True, text=True, stdin=subprocess.DEVNULL,
                                timeout=FFMPEG_TIME_LIMIT)
    except subprocess.TimeoutExpired:
        raise VideoError(f"Could not make the video: FFmpeg took more than {FFMPEG_TIME_LIMIT} seconds.")

    if result.returncode != 0:
        # returncode 0 means "it worked". Anything else is an error.
        # The full FFmpeg message goes into the error too, for the worker's log.
        raise VideoError("Could not make the video. FFmpeg said: " + result.stderr.strip()[:300])
