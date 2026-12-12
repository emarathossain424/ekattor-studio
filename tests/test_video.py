"""
test_video.py — checks the video engines (card #16) and, later, Standard video (#17) and ComfyUI (#18).

Run:  .venv/bin/pytest tests/test_video.py -v

The demo engine uses the REAL FFmpeg program on this Mac. It is free and takes about 1 second.
"""
import json
import re
import subprocess

import httpx
import pytest
from PIL import Image

from app.config import WORKFLOWS_DIR, settings
from app.services import standard_video, video_editor, video_engines
from app.services.director_shapes import TextItem
from app.services.video_engines import comfyui
from app.services.video_engines.base import VideoError
from app.services.video_engines.comfyui import ComfyUIEngine, fill_workflow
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
    """No shot may hang a worker forever. After the time limit: a simple VideoError.
    (run_ffmpeg moved to video_editor.py in card #17.)"""
    monkeypatch.setattr(video_editor, "FFMPEG_TIME_LIMIT", 1)   # 1 second, for this test only
    with pytest.raises(VideoError) as error:
        video_editor.run_ffmpeg(["sleep", "5"])                 # a program that takes 5 seconds
    assert "more than 1 seconds" in str(error.value)


# --- Card #17: Standard video, join, texts and music ---------------------------

def has_audio(path):
    """A small helper: True if the video has a sound track."""
    command = ["ffprobe", "-v", "error", "-select_streams", "a",
               "-show_entries", "stream=codec_type", "-of", "json", str(path)]
    output = subprocess.run(command, capture_output=True, text=True, check=True).stdout
    return len(json.loads(output).get("streams", [])) > 0


def frame_at(path, second, out_path):
    """A small helper: save one picture from the video at this second, and open it."""
    subprocess.run(["ffmpeg", "-nostdin", "-y", "-v", "error", "-ss", str(second), "-i", str(path),
                    "-frames:v", "1", str(out_path)], check=True, stdin=subprocess.DEVNULL)
    return Image.open(out_path).convert("RGB")


def test_standard_video_three_pictures(tmp_path):
    pictures = [make_picture(tmp_path / "p1.png", "red"),
                make_picture(tmp_path / "p2.png", "green"),
                make_picture(tmp_path / "p3.png", "blue")]
    out_path = tmp_path / "standard.mp4"

    total = standard_video.animate(pictures, [1, 1, 1], ["zoom_in", "pan_left", "zoom_out"], out_path)

    assert out_path.exists()
    width, height, seconds = video_info(out_path)
    assert (width, height) == (settings.VIDEO_WIDTH, settings.VIDEO_HEIGHT)
    assert abs(seconds - 3) < 0.15            # the fades do NOT make it shorter
    assert total == 3


def test_standard_video_is_exactly_the_paid_length(tmp_path):
    """10 seconds in 3 scenes (3.33 s each) must give a 10-second video, not 9."""
    pictures = [make_picture(tmp_path / f"p{n}.png") for n in [1, 2, 3]]
    seconds_each = 10 / 3
    standard_video.animate(pictures, [seconds_each] * 3, ["zoom_in", "pan_left", "zoom_out"],
                           tmp_path / "ten.mp4")
    width, height, seconds = video_info(tmp_path / "ten.mp4")
    assert abs(seconds - 10) < 0.15


def test_scenes_appear_in_order(tmp_path):
    """Red first, blue last."""
    pictures = [make_picture(tmp_path / "red.png", "red"), make_picture(tmp_path / "blue.png", "blue")]
    standard_video.animate(pictures, [1.5, 1.5], ["zoom_in", "zoom_in"], tmp_path / "v.mp4")
    first = frame_at(tmp_path / "v.mp4", 0.2, tmp_path / "first.png").getpixel((224, 384))
    last = frame_at(tmp_path / "v.mp4", 2.8, tmp_path / "last.png").getpixel((224, 384))
    assert first[0] > 200 and first[2] < 60       # red
    assert last[2] > 200 and last[0] < 60         # blue


def test_every_effect_makes_a_clip(tmp_path):
    start = make_picture(tmp_path / "start.png")
    for effect in ["zoom_in", "zoom_out", "pan_left", "pan_right"]:
        out_path = tmp_path / f"{effect}.mp4"
        video_editor.make_moving_clip(start, 1, effect, out_path)
        assert out_path.exists(), effect


def test_unknown_effect_uses_zoom_in(tmp_path):
    out_path = tmp_path / "clip.mp4"
    video_editor.make_moving_clip(make_picture(tmp_path / "start.png"), 1, "spin_around", out_path)
    assert out_path.exists()


def test_the_clip_files_are_removed_after_joining(tmp_path):
    pictures = [make_picture(tmp_path / "p1.png"), make_picture(tmp_path / "p2.png")]
    standard_video.animate(pictures, [1, 1], ["zoom_in", "zoom_in"], tmp_path / "v.mp4")
    leftover = list(tmp_path.glob("*clip*"))
    assert leftover == []


def test_add_music_adds_sound_and_keeps_the_length(tmp_path):
    video = tmp_path / "silent.mp4"
    DemoEngine().make_shot(make_picture(tmp_path / "s.png"), "x", 2, 1, video, no_report)
    assert has_audio(video) is False

    out_path = video_editor.add_music(video, 2, tmp_path / "with_music.mp4")

    assert has_audio(out_path) is True
    width, height, seconds = video_info(out_path)
    assert abs(seconds - 2) < 0.15


def test_add_texts_draws_text_on_the_video(tmp_path):
    video = tmp_path / "plain.mp4"
    DemoEngine().make_shot(make_picture(tmp_path / "s.png", "white"), "x", 1, 1, video, no_report)

    video_editor.add_texts(video, [TextItem(text="Eid offer", place="bottom", size=56)],
                           tmp_path / "with_text.mp4")

    picture = frame_at(tmp_path / "with_text.mp4", 0.5, tmp_path / "frame.png")
    assert picture.getpixel((224, 650)) != (255, 255, 255)      # the dark band and text at the bottom
    assert picture.getpixel((224, 100))[0] > 240                 # the top is still white


def test_add_texts_with_no_texts_copies_the_video(tmp_path):
    video = tmp_path / "plain.mp4"
    DemoEngine().make_shot(make_picture(tmp_path / "s.png"), "x", 1, 1, video, no_report)
    out_path = video_editor.add_texts(video, [], tmp_path / "same.mp4")
    assert out_path.exists()


# --- Card #18: the ComfyUI engine, with a FAKE ComfyUI ---------------------------
# ComfyUI is a small web server on this Mac. These tests replace it with a fake
# server (httpx.MockTransport), so no ComfyUI and no GPU are needed.

class FakeComfyUI:
    """A fake ComfyUI. It answers the 5 addresses the engine uses, and remembers what it got.

    waits_before_done: how many times /history says "not ready yet" before "done".
    status: what /history says at the end: "success" or "error".
    """

    def __init__(self, waits_before_done=0, status="success", file_name="LTX_00001.mp4"):
        self.waits_before_done = waits_before_done
        self.status = status
        self.file_name = file_name
        self.history_calls = 0
        self.workflow = None                        # the filled workflow it received
        self.uploaded = False
        self.uploaded_names = []                    # the file names it received, in order

    def handle(self, request):
        path = request.url.path
        if path == "/system_stats":
            return httpx.Response(200, json={"system": {"os": "darwin"}})
        if path == "/upload/image":
            self.uploaded = True
            # Like the real ComfyUI: answer with the name of the file it got.
            name = re.search(rb'filename="([^"]+)"', request.content).group(1).decode()
            self.uploaded_names.append(name)
            return httpx.Response(200, json={"name": name, "subfolder": "", "type": "input"})
        if path == "/prompt":
            self.workflow = json.loads(request.content)["prompt"]
            return httpx.Response(200, json={"prompt_id": "abc123"})
        if path == "/history/abc123":
            self.history_calls = self.history_calls + 1
            if self.history_calls <= self.waits_before_done:
                return httpx.Response(200, json={})            # not ready yet
            return httpx.Response(200, json={"abc123": {
                "status": {"status_str": self.status, "completed": True},
                "outputs": {"5": {"gifs": [{"filename": self.file_name, "subfolder": "", "type": "output"}]}},
            }})
        if path == "/view":
            return httpx.Response(200, content=b"fake mp4 bytes")
        return httpx.Response(404)


def comfy_engine(fake):
    """A small helper: the real engine, talking to the fake ComfyUI."""
    return ComfyUIEngine(client=httpx.Client(transport=httpx.MockTransport(fake.handle)))


@pytest.fixture
def no_waiting(monkeypatch):
    """Do not really wait 3 seconds between questions in the tests."""
    monkeypatch.setattr(comfyui, "POLL_SECONDS", 0)


def test_comfyui_not_running_gives_simple_error(tmp_path):
    def nobody_home(request):
        raise httpx.ConnectError("connection refused")

    engine = ComfyUIEngine(client=httpx.Client(transport=httpx.MockTransport(nobody_home)))
    with pytest.raises(VideoError) as error:
        engine.make_shot(make_picture(tmp_path / "s.png"), "slow push in", 4, 42, tmp_path / "shot.mp4", no_report)
    assert "Video maker is not running" in str(error.value)


def test_comfyui_fills_placeholders(tmp_path, no_waiting):
    fake = FakeComfyUI()
    comfy_engine(fake).make_shot(make_picture(tmp_path / "s.png"), "slow push in", 4, 42,
                                 tmp_path / "shot.mp4", no_report)

    # The node numbers are the ones in the real workflow file (card #19).
    workflow = fake.workflow
    assert workflow["3"]["inputs"]["text"] == "slow push in"      # the prompt
    assert workflow["6"]["inputs"]["image"] == "s.png"            # the start picture
    assert workflow["16"]["inputs"]["image"] == "shot_end.png"    # the zoomed end picture (card #36)
    assert fake.uploaded_names == ["s.png", "shot_end.png"]
    assert workflow["10"]["inputs"]["noise_seed"] == 42
    assert workflow["7"]["inputs"]["length"] == 97                # 4 s → 97 frames (8 × 12 + 1)
    assert workflow["7"]["inputs"]["width"] == settings.VIDEO_WIDTH
    assert workflow["7"]["inputs"]["height"] == settings.VIDEO_HEIGHT


def test_real_workflow_file_has_every_placeholder_and_only_known_nodes():
    """Card #19: the real workflow file. Every placeholder is there exactly once, and it
    uses only ComfyUI's built-in nodes (no extra node pack to install)."""
    text = (WORKFLOWS_DIR / settings.COMFYUI_WORKFLOW).read_text()
    for placeholder in ['"{{PROMPT}}"', '"{{IMAGE}}"', '"{{END_IMAGE}}"', "{{SEED}}", "{{FRAMES}}", "{{WIDTH}}", "{{HEIGHT}}"]:
        assert text.count(placeholder) == 1, placeholder

    workflow = fill_workflow("slow push in", "start_1.png", "start_1_end.png", 7, 4)
    built_in_nodes = ["CheckpointLoaderSimple", "CLIPLoader", "CLIPTextEncode", "LTXVConditioning",
                      "LoadImage", "LTXVImgToVideo", "LTXVScheduler", "KSamplerSelect", "SamplerCustom",
                      "VAEDecode", "CreateVideo", "SaveVideo", "LTXVAddGuide", "LTXVCropGuides"]
    for node in workflow.values():
        assert node["class_type"] in built_in_nodes


def test_comfyui_saves_the_video_and_returns_the_cost(tmp_path, no_waiting):
    fake = FakeComfyUI()
    out_path = tmp_path / "shot.mp4"
    cost = comfy_engine(fake).make_shot(make_picture(tmp_path / "s.png"), "x", 4, 1, out_path, no_report)
    assert out_path.read_bytes() == b"fake mp4 bytes"
    assert cost == 4 * settings.LOCAL_VIDEO_COST_PER_SECOND
    assert fake.uploaded is True


def test_comfyui_waits_until_the_video_is_ready(tmp_path, no_waiting):
    fake = FakeComfyUI(waits_before_done=3)
    comfy_engine(fake).make_shot(make_picture(tmp_path / "s.png"), "x", 4, 1, tmp_path / "shot.mp4", no_report)
    assert fake.history_calls == 4                                 # 3 × "not ready" + 1 × "done"


def test_comfyui_reports_progress(tmp_path, no_waiting):
    messages = []

    def remember(text, progress):
        messages.append(progress)

    comfy_engine(FakeComfyUI()).make_shot(make_picture(tmp_path / "s.png"), "x", 4, 1,
                                          tmp_path / "shot.mp4", remember)
    assert messages[0] == 0
    assert messages[-1] == 100


def test_prompt_with_quotes_keeps_the_workflow_valid(tmp_path, no_waiting):
    """A prompt like: light on the "gold" cap  must not break the JSON."""
    fake = FakeComfyUI()
    prompt = 'light moves on the "gold" cap'
    comfy_engine(fake).make_shot(make_picture(tmp_path / "s.png"), prompt, 4, 1, tmp_path / "shot.mp4", no_report)
    assert fake.workflow["3"]["inputs"]["text"] == prompt          # node 3 = the prompt


def test_comfyui_error_gives_simple_error(tmp_path, no_waiting):
    with pytest.raises(VideoError) as error:
        comfy_engine(FakeComfyUI(status="error")).make_shot(make_picture(tmp_path / "s.png"), "x", 4, 1,
                                                            tmp_path / "shot.mp4", no_report)
    assert "failed" in str(error.value)


def test_comfyui_too_slow_gives_simple_error(tmp_path, no_waiting, monkeypatch):
    monkeypatch.setattr(comfyui, "SHOT_TIME_LIMIT", 0)            # give up at once, for this test
    with pytest.raises(VideoError) as error:
        comfy_engine(FakeComfyUI(waits_before_done=1000)).make_shot(make_picture(tmp_path / "s.png"), "x", 4,
                                                                    1, tmp_path / "shot.mp4", no_report)
    assert "too long" in str(error.value)


def test_comfyui_must_send_an_mp4(tmp_path, no_waiting):
    with pytest.raises(VideoError) as error:
        comfy_engine(FakeComfyUI(file_name="LTX_00001.webp")).make_shot(make_picture(tmp_path / "s.png"), "x",
                                                                         4, 1, tmp_path / "shot.mp4", no_report)
    assert "mp4" in str(error.value)


def test_missing_workflow_file_gives_simple_error(tmp_path, no_waiting, monkeypatch):
    monkeypatch.setattr(settings, "COMFYUI_WORKFLOW", "does_not_exist.json")
    with pytest.raises(VideoError) as error:
        comfy_engine(FakeComfyUI()).make_shot(make_picture(tmp_path / "s.png"), "x", 4, 1,
                                              tmp_path / "shot.mp4", no_report)
    assert "does_not_exist.json" in str(error.value)


def test_frames_for_ltx():
    """LTX needs 8 × n + 1 frames."""
    assert comfyui.frames_for(4) == 97
    assert comfyui.frames_for(5) == 121
    assert (comfyui.frames_for(3) - 1) % 8 == 0


def test_get_engine_comfyui():
    assert isinstance(video_engines.get_engine("comfyui"), ComfyUIEngine)


def test_end_picture_is_a_zoomed_copy(tmp_path):
    """Card #36: the last frame is the start picture, 15% closer. Same size, so the
    product is pinned at the start and the end, and the camera must push in between."""
    start = tmp_path / "start.png"
    picture = Image.new("RGB", (448, 768), "white")
    picture.paste((255, 0, 0), (0, 0, 20, 768))                 # a red stripe on the left edge
    picture.save(start)
    end = tmp_path / "end.png"

    comfyui.make_end_picture(start, end)

    with Image.open(end) as zoomed:
        assert zoomed.size == (448, 768)
        assert zoomed.getpixel((5, 384)) == (255, 255, 255)     # the edge stripe was cut off
