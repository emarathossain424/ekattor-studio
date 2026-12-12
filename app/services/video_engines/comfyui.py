"""
comfyui.py — the ComfyUI video engine: real AI video on this Mac (LTX-Video).

ComfyUI is a program that runs AI models from a "workflow" (a graph of steps,
saved as JSON). It runs as a small web server on this Mac, at settings.COMFYUI_URL.
Our Python does not run the AI itself. It only talks to ComfyUI over HTTP:

    1. GET  /system_stats           is ComfyUI running?
    2. POST /upload/image           send the start picture, and the END picture:
                                    the same picture, 15% closer (card #36)
    3. (here)                       fill the workflow's {{PLACEHOLDERS}}
    4. POST /prompt                 start the job → a prompt_id
    5. GET  /history/<prompt_id>    ask every 3 seconds: is it done?
    6. GET  /view?filename=...      download the finished .mp4

The workflow file (workflows/<settings.COMFYUI_WORKFLOW>) is made by the owner
in ComfyUI's editor, with "Export (API)" (card #19). It has these placeholders:
    "{{PROMPT}}" "{{IMAGE}}" "{{END_IMAGE}}"   text, written WITH quotes
    {{SEED}} {{FRAMES}} {{WIDTH}} {{HEIGHT}}   numbers, written WITHOUT quotes

Use it with:  VIDEO_ENGINE=comfyui   (ComfyUI must be running).
"""
import json
import time

import httpx
from PIL import Image

from app.config import WORKFLOWS_DIR, settings
from app.services.video_engines.base import VideoError

# How long to wait between "is it done?" questions (in seconds).
POLL_SECONDS = 3

# The longest one shot may take before we give up (15 minutes, in seconds).
SHOT_TIME_LIMIT = 15 * 60

# How long one normal HTTP request may take (in seconds).
REQUEST_TIMEOUT = 60

NOT_RUNNING = "Video maker is not running. Start ComfyUI, then try again."

# The last frame of every shot is the start picture, this much closer (card #36).
# The product is pinned at the start AND the end, so it cannot turn or change shape;
# the camera slowly pushes in between. 1.15 = 15% closer.
END_ZOOM = 1.15


class ComfyUIEngine:
    """Follows the VideoEngine shape (base.py): it has make_shot()."""

    def __init__(self, client=None):
        """client is only for tests: a fake httpx client. Leave it out in real code."""
        self.client = client

    def make_shot(self, start_image, prompt, seconds, seed, out_path, report):
        """Make one AI video shot with ComfyUI. Save it as .mp4. Return the cost in US dollars."""
        report("Starting the AI video", 0)

        # In real use there is no client yet, so we make one and close it at the end.
        client = self.client
        made_here = False
        if client is None:
            client = httpx.Client()
            made_here = True

        try:
            self.check_running(client)
            image_name = self.upload_picture(client, start_image)
            end_picture = out_path.with_name(out_path.stem + "_end.png")    # shot_1.mp4 → shot_1_end.png
            make_end_picture(start_image, end_picture)
            end_image_name = self.upload_picture(client, end_picture)
            workflow = fill_workflow(prompt, image_name, end_image_name, seed, seconds)
            prompt_id = self.queue(client, workflow)
            report("Making the AI video", 20)
            video_file = self.wait_until_done(client, prompt_id)
            self.download(client, video_file, out_path)
        except httpx.HTTPError:
            # No connection, or ComfyUI stopped in the middle.
            raise VideoError(NOT_RUNNING)
        finally:
            if made_here:
                client.close()

        report("AI video ready", 100)
        return seconds * settings.LOCAL_VIDEO_COST_PER_SECOND

    # --- The 5 steps that talk to ComfyUI ---------------------------------------

    def check_running(self, client):
        """Step 1: is ComfyUI running? A ConnectError here becomes NOT_RUNNING."""
        response = client.get(settings.COMFYUI_URL + "/system_stats", timeout=REQUEST_TIMEOUT)
        if response.status_code != 200:
            raise VideoError(NOT_RUNNING)

    def upload_picture(self, client, picture_path):
        """Step 2: send one picture. Return the name ComfyUI gave it."""
        with open(picture_path, "rb") as picture_file:
            files = {"image": (picture_path.name, picture_file, "image/png")}
            response = client.post(settings.COMFYUI_URL + "/upload/image", files=files,
                                   data={"overwrite": "true"}, timeout=REQUEST_TIMEOUT)
        if response.status_code != 200:
            raise VideoError("Could not send the picture to the video maker.")
        return response.json()["name"]

    def queue(self, client, workflow):
        """Step 4: start the job. Return its prompt_id."""
        response = client.post(settings.COMFYUI_URL + "/prompt", json={"prompt": workflow},
                               timeout=REQUEST_TIMEOUT)
        if response.status_code != 200:
            raise VideoError("The video maker did not accept the job. Check the workflow file.")
        return response.json()["prompt_id"]

    def wait_until_done(self, client, prompt_id):
        """Step 5: ask every POLL_SECONDS until the job is done. Return the video file's details.

        /history/<id> answers {} while the job runs, and the result when it is done.
        """
        started = time.monotonic()                   # a clock that only counts up
        while True:
            response = client.get(settings.COMFYUI_URL + "/history/" + prompt_id, timeout=REQUEST_TIMEOUT)
            history = response.json()

            if prompt_id in history:
                job = history[prompt_id]
                if job["status"]["status_str"] != "success":
                    raise VideoError("The AI video failed in the video maker. Please try again.")
                return find_video_file(job["outputs"])

            if time.monotonic() - started > SHOT_TIME_LIMIT:
                raise VideoError("The AI video took too long (more than 15 minutes).")
            time.sleep(POLL_SECONDS)

    def download(self, client, video_file, out_path):
        """Step 6: download the finished video and save it to out_path."""
        response = client.get(settings.COMFYUI_URL + "/view", params=video_file, timeout=REQUEST_TIMEOUT)
        if response.status_code != 200:
            raise VideoError("Could not download the AI video.")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(response.content)


# --- Helpers (no HTTP) ------------------------------------------------------------

def frames_for(seconds):
    """How many frames LTX-Video makes for this many seconds.

    LTX needs a number of frames like 8 × n + 1 (for example 97 or 121).
    4 seconds × 24 frames = 96  →  8 × 12 + 1 = 97
    """
    groups_of_8 = round(seconds * settings.FPS / 8)
    return groups_of_8 * 8 + 1


def make_end_picture(start_image, out_path):
    """Save the start picture END_ZOOM times closer, at the same size (card #36).

    Cut the middle part out, then make it as big as the start picture again:
        448 × 768  →  cut the middle 390 × 668  →  stretch back to 448 × 768
    """
    with Image.open(start_image) as picture:
        picture = picture.convert("RGB")
        width, height = picture.size
        cut_width = round(width / END_ZOOM)
        cut_height = round(height / END_ZOOM)
        left = (width - cut_width) // 2
        top = (height - cut_height) // 2
        middle = picture.crop((left, top, left + cut_width, top + cut_height))
        closer = middle.resize((width, height), Image.LANCZOS)    # LANCZOS: a sharp way to resize
    out_path.parent.mkdir(parents=True, exist_ok=True)
    closer.save(out_path, "PNG")


def fill_workflow(prompt, image_name, end_image_name, seed, seconds):
    """Read the workflow file, put our values into its {{PLACEHOLDERS}}, return it as a dict."""
    path = WORKFLOWS_DIR / settings.COMFYUI_WORKFLOW
    if not path.exists():
        raise VideoError(f"The workflow file {settings.COMFYUI_WORKFLOW} is missing in the workflows folder.")
    text = path.read_text()

    # Text values: json.dumps adds the quotes and makes quotes INSIDE the text safe.
    # Example: light on the "gold" cap  →  "light on the \"gold\" cap"
    text = text.replace('"{{PROMPT}}"', json.dumps(prompt))
    text = text.replace('"{{IMAGE}}"', json.dumps(image_name))
    text = text.replace('"{{END_IMAGE}}"', json.dumps(end_image_name))

    # Number values: no quotes.
    text = text.replace("{{SEED}}", str(seed))
    text = text.replace("{{FRAMES}}", str(frames_for(seconds)))
    text = text.replace("{{WIDTH}}", str(settings.VIDEO_WIDTH))
    text = text.replace("{{HEIGHT}}", str(settings.VIDEO_HEIGHT))

    workflow = json.loads(text)
    workflow.pop("_note", None)          # our placeholder note is not a ComfyUI step
    return workflow


def find_video_file(outputs):
    """Find the .mp4 in a finished job's outputs. Return {"filename", "subfolder", "type"}.

    Different save steps put it under different names ("gifs", "videos", "images"),
    so we look in all of them.
    """
    for node_output in outputs.values():
        for key in ["videos", "gifs", "images"]:
            for file_info in node_output.get(key, []):
                if file_info["filename"].endswith(".mp4"):
                    return {"filename": file_info["filename"], "subfolder": file_info["subfolder"],
                            "type": file_info["type"]}
    raise VideoError("The video maker did not send an mp4 video. Set the workflow's save step to mp4.")
