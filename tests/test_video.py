"""
test_video.py — checks the video engines (card #16) and, later, Standard video (#17) and ComfyUI (#18).

Run:  .venv/bin/pytest tests/test_video.py -v

The demo engine uses the REAL FFmpeg program on this Mac. It is free and takes about 1 second.
"""
import json
import subprocess

import pytest
from PIL import Image

from app.config import settings
from app.services import video_engines
from app.services.video_engines import demo
from app.services.video_engines.base import VideoError
from app.services.video_engines.demo import DemoEngine


def make_picture(path, colour="orange", size=(448, 768)):
    """A small helper: a plain picture to start a shot from."""
    Image.new("RGB", size, colour).save(path)
    return path


def video_info(path):
    """A small helper: ask ffprobe for the width, height and seconds of a video."""
    command = ["ffprobe", "-v", "error", "-select_streams", "v:0",
               "-show_entries", "stream=width,height:format=duration", "-of", "json", str(path)]
    output = subprocess.run(command, capture_output=True, text=True, check=True).stdout
    data = json.loads(output)
    stream = data["streams"][0]
    return stream["width"], stream["height"], float(data["format"]["duration"])


def no_report(text, progress):
    """A report function that does nothing (for tests that do not check progress)."""


# --- Card #16: the demo engine ------------------------------------------------

def test_demo_engine_makes_mp4(tmp_path):
    start = make_picture(tmp_path / "start.png")
    out_path = tmp_path / "shot_1.mp4"

    cost = DemoEngine().make_shot(start_image=start, prompt="ignored by the demo", seconds=1,
                                  seed=42, out_path=out_path, report=no_report)

    assert out_path.exists()
    width, height, seconds = video_info(out_path)
    assert (width, height) == (settings.VIDEO_WIDTH, settings.VIDEO_HEIGHT)
    assert abs(seconds - 1) < 0.1                       # about 1 second long
    assert cost == 0


def test_demo_engine_reports_progress(tmp_path):
    messages = []

    def remember(text, progress):
        messages.append((text, progress))

    DemoEngine().make_shot(start_image=make_picture(tmp_path / "start.png"), prompt="x", seconds=1,
                           seed=1, out_path=tmp_path / "shot.mp4", report=remember)

    assert messages[0][1] == 0                          # first message: 0%
    assert messages[-1][1] == 100                       # last message: 100%


def test_demo_engine_works_with_any_picture_size(tmp_path):
    """Her photo may be any size. The shot is always the video size."""
    start = make_picture(tmp_path / "start.png", size=(1000, 600))
    DemoEngine().make_shot(start_image=start, prompt="x", seconds=1, seed=1,
                           out_path=tmp_path / "shot.mp4", report=no_report)
    width, height, seconds = video_info(tmp_path / "shot.mp4")
    assert (width, height) == (settings.VIDEO_WIDTH, settings.VIDEO_HEIGHT)


def test_broken_picture_gives_simple_error(tmp_path):
    broken = tmp_path / "broken.png"
    broken.write_text("this is not a picture")
    with pytest.raises(VideoError) as error:
        DemoEngine().make_shot(start_image=broken, prompt="x", seconds=1, seed=1,
                               out_path=tmp_path / "shot.mp4", report=no_report)
    assert "could not make the video" in str(error.value).lower()


# --- get_engine: the setting VIDEO_ENGINE picks one ---------------------------

def test_get_engine_demo():
    assert isinstance(video_engines.get_engine("demo"), DemoEngine)


def test_get_engine_unknown_name_is_refused():
    with pytest.raises(ValueError):
        video_engines.get_engine("magic")


def test_a_program_that_runs_too_long_is_stopped(monkeypatch):
    """No shot may hang a worker forever. After the time limit: a simple VideoError."""
    monkeypatch.setattr(demo, "FFMPEG_TIME_LIMIT", 1)           # 1 second, for this test only
    with pytest.raises(VideoError) as error:
        demo.run_ffmpeg(["sleep", "5"])                         # a program that takes 5 seconds
    assert "more than 1 seconds" in str(error.value)
