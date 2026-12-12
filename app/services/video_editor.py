"""
video_editor.py — the "editing room". No AI here, only FFmpeg and Pillow.

Every FFmpeg command in the project runs through run_ffmpeg(), which is safe:
no keyboard input, and a time limit (we learned this in card #16).

    make_moving_clip(picture, 3.5, "zoom_in", clip.mp4)   # one picture → a moving clip
    join([clip1, clip2, clip3], [3.83, 3.83, 3.33], video.mp4)   # clips → one video, soft fades
    add_texts(video.mp4, plan.texts, with_text.mp4)       # name, price, offer on top (text_drawer)
    add_music(with_text.mp4, 10, final.mp4)               # simple background music

FFmpeg is a free program that makes and edits videos. We run it from Python
like a terminal command, with subprocess.
"""
import shutil
import subprocess

from PIL import Image

from app.config import settings
from app.services import text_drawer
from app.services.video_engines.base import VideoError

# The longest FFmpeg may run for one command (in seconds).
FFMPEG_TIME_LIMIT = 120

# How long two clips overlap while one fades into the next (in seconds).
FADE_SECONDS = 0.5

# How much the camera zooms in a moving clip (1.10 = 10% closer).
ZOOM_AMOUNT = 0.10


# --- Running FFmpeg safely ----------------------------------------------------

def run_ffmpeg(command):
    """Run FFmpeg (or another program). If it fails, stop with a VideoError in simple words.

    stdin=DEVNULL gives the program no keyboard, so it can never wait for a key press.
    timeout stops it after FFMPEG_TIME_LIMIT seconds, so a worker can never hang forever.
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


def check_picture(path):
    """Stop with a clear VideoError if a picture cannot be opened.

    We check first, because FFmpeg with "-loop 1" tries a broken picture again
    and again, forever, instead of failing (card #16).
    """
    try:
        with Image.open(path) as picture:
            picture.verify()                # reads the file and checks it is a real picture
    except Exception:
        raise VideoError("Could not make the video: the start picture is broken.")


# --- One picture → one moving clip ---------------------------------------------

def make_moving_clip(picture, seconds, effect, out_path):
    """Make a clip that moves over one still picture. Save it as .mp4.

    effect is "zoom_in", "zoom_out", "pan_left" or "pan_right". Anything else → "zoom_in".
    """
    check_picture(picture)

    width = settings.VIDEO_WIDTH
    height = settings.VIDEO_HEIGHT
    frames = round(seconds * settings.FPS)          # for example 3.5 s × 24 = 84 pictures

    # The FFmpeg "filters", run one after the other:
    #   scale + crop : fill the video size, cutting the extra edges (any picture size works)
    #   zoompan      : the camera move, from camera_move()
    fit = f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height}"
    move = camera_move(effect, frames) + f":d={frames}:s={width}x{height}:fps={settings.FPS}"

    command = [
        "ffmpeg", "-nostdin", "-y", "-v", "error",
        "-loop", "1", "-i", str(picture),           # use the picture again and again as the input
        "-vf", fit + "," + move,
        "-frames:v", str(frames),                   # stop after this many pictures
        "-pix_fmt", "yuv420p",                      # the colour format every phone can play
        str(out_path),
    ]
    run_ffmpeg(command)


def camera_move(effect, frames):
    """The zoompan settings for one camera move.

    z = how close the camera is (1 = the whole picture, 1.10 = 10% closer)
    x, y = where the camera looks (the top-left corner of what we see)
    "on" is FFmpeg's number of the current picture: 0, 1, 2 ... up to frames.
    """
    middle_x = "iw/2-(iw/zoom/2)"                   # look at the middle, left to right
    middle_y = "ih/2-(ih/zoom/2)"                   # look at the middle, top to bottom

    if effect == "zoom_out":
        zoom = f"{1 + ZOOM_AMOUNT}-{ZOOM_AMOUNT}*on/{frames}"     # from 1.10 down to 1.00
        x = middle_x
    elif effect == "pan_left":
        zoom = f"{1 + ZOOM_AMOUNT}"                               # stay a little close...
        x = f"(iw-iw/zoom)*(1-on/{frames})"                       # ...and move from right to left
    elif effect == "pan_right":
        zoom = f"{1 + ZOOM_AMOUNT}"
        x = f"(iw-iw/zoom)*on/{frames}"                           # move from left to right
    else:
        zoom = f"1+{ZOOM_AMOUNT}*on/{frames}"                     # "zoom_in" (and any unknown name)
        x = middle_x

    return f"zoompan=z='{zoom}':x='{x}':y='{middle_y}'"


# --- Many clips → one video -------------------------------------------------------

def join(clip_paths, clip_seconds, out_path):
    """Join clips into one video. Each clip fades softly into the next.

    The fade makes 2 clips overlap for FADE_SECONDS, so the video is shorter than
    all clips added together:  total = sum of clip seconds − FADE_SECONDS × (number of clips − 1)
    Return the total seconds.
    """
    if len(clip_paths) == 1:
        shutil.copy(clip_paths[0], out_path)
        return clip_seconds[0]

    # 1. One "-i" input per clip.
    command = ["ffmpeg", "-nostdin", "-y", "-v", "error"]
    for clip in clip_paths:
        command = command + ["-i", str(clip)]

    # 2. The filter steps. "[0:v]" is clip 0's video; "[c0]" is a name we give to a result.
    steps = []
    for number in range(len(clip_paths)):
        # Make every clip the same speed and timing, so the fades line up.
        steps.append(f"[{number}:v]settb=AVTB,fps={settings.FPS},format=yuv420p[c{number}]")

    # 3. Fade clip 0 into clip 1, that result into clip 2, and so on.
    current = "[c0]"
    offset = 0
    for number in range(1, len(clip_paths)):
        offset = offset + clip_seconds[number - 1] - FADE_SECONDS     # when this fade starts
        steps.append(f"{current}[c{number}]xfade=transition=fade:duration={FADE_SECONDS}"
                     f":offset={offset}[x{number}]")
        current = f"[x{number}]"

    command = command + [
        "-filter_complex", ";".join(steps),
        "-map", current,                            # the last result is the whole video
        "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
        str(out_path),
    ]
    run_ffmpeg(command)

    total = 0
    for seconds in clip_seconds:
        total = total + seconds
    return total - FADE_SECONDS * (len(clip_paths) - 1)


def join_without_fades(clip_paths, out_path):
    """Join clips one after the other with a hard cut (no fade). The length stays the sum.

    Used for Pro videos: AI shots cannot be made longer afterwards, so a fade would
    cut time off the video she paid for.
    """
    if len(clip_paths) == 1:
        shutil.copy(clip_paths[0], out_path)
        return

    command = ["ffmpeg", "-nostdin", "-y", "-v", "error"]
    for clip in clip_paths:
        command = command + ["-i", str(clip)]

    # Make every clip the same speed and size first, then "concat" puts them one after the other.
    steps = []
    labels = ""
    for number in range(len(clip_paths)):
        steps.append(f"[{number}:v]scale={settings.VIDEO_WIDTH}:{settings.VIDEO_HEIGHT},setsar=1,"
                     f"fps={settings.FPS},format=yuv420p[c{number}]")
        labels = labels + f"[c{number}]"
    steps.append(f"{labels}concat=n={len(clip_paths)}:v=1:a=0[joined]")

    command = command + [
        "-filter_complex", ";".join(steps),
        "-map", "[joined]",
        "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
        str(out_path),
    ]
    run_ffmpeg(command)


# --- Text and music --------------------------------------------------------------

def add_texts(video_path, texts, out_path):
    """Draw the plan's text lines on top of the whole video (name, price, offer).

    The text is drawn by text_drawer.py (card #13), never by the AI, so Bangla stays correct.
    No texts → the video is copied unchanged.
    """
    if not texts:
        shutil.copy(video_path, out_path)
        return out_path

    # 1. All text lines on ONE see-through picture of the video's size.
    width = settings.VIDEO_WIDTH
    height = settings.VIDEO_HEIGHT
    layer = Image.new("RGBA", (width, height))
    for text_item in texts:
        line = text_drawer.text_layer(text_item.text, text_item.place, text_item.size, width, height)
        layer = Image.alpha_composite(layer, line)
    layer_path = out_path.parent / f"{out_path.stem}_text_layer.png"
    layer.save(layer_path)

    # 2. Put that picture on top of every frame of the video.
    command = [
        "ffmpeg", "-nostdin", "-y", "-v", "error",
        "-i", str(video_path),
        "-i", str(layer_path),
        "-filter_complex", "[0:v][1:v]overlay=0:0",
        "-map", "0:a?",                             # keep the sound, if the video has some
        "-c:a", "copy",
        "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
        str(out_path),
    ]
    run_ffmpeg(command)
    layer_path.unlink()                             # delete the helper picture
    return out_path


def add_music(video_path, seconds, out_path):
    """Add simple background music, made by FFmpeg from soft sine waves.

    This is a placeholder. Later, real royalty-free music files will be used instead.
    """
    music_path = out_path.parent / f"{out_path.stem}_music.m4a"

    # A soft pad (2 notes) and a low "hit" at the start that fades away.
    sound = ("0.04*sin(2*PI*110*t)+0.03*sin(2*PI*164.81*t)*(0.6+0.4*sin(2*PI*0.2*t))"
             "+0.3*sin(2*PI*55*t)*exp(-6*t)")
    fade_out_start = max(seconds - 1, 0)
    run_ffmpeg([
        "ffmpeg", "-nostdin", "-y", "-v", "error",
        "-f", "lavfi", "-i", f"aevalsrc='{sound}':s=44100:d={seconds}",
        "-af", f"aecho=0.6:0.5:220:0.3,afade=t=in:d=0.3,afade=t=out:st={fade_out_start}:d=1",
        "-c:a", "aac",
        str(music_path),
    ])

    # Put the video and the music together. "-c:v copy" keeps the video as it is.
    run_ffmpeg([
        "ffmpeg", "-nostdin", "-y", "-v", "error",
        "-i", str(video_path), "-i", str(music_path),
        "-map", "0:v", "-map", "1:a",
        "-c:v", "copy", "-c:a", "aac", "-shortest",
        "-movflags", "+faststart",                  # lets phones start playing before it fully loads
        str(out_path),
    ])
    music_path.unlink()
    return out_path
