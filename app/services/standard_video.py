"""
standard_video.py — a Standard video: still scene pictures that move with FFmpeg (D41).

No AI video here. The AI already made the scene pictures (card #12). FFmpeg adds
a camera move to each one (zoom or pan), then joins them with soft fades.

    total = animate([scene_1.png, scene_2.png, scene_3.png], [3.33, 3.33, 3.34],
                    ["zoom_in", "pan_left", "zoom_out"], standard.mp4)

The seconds and effects come from the director's plan (plan.pictures).
"""
from app.services import video_editor


def animate(pictures, seconds, effects, out_path):
    """Turn scene pictures into one video. Return its length in seconds.

    The fades between clips overlap, which would make the video shorter than she
    paid for. So every clip except the last is made FADE_SECONDS longer.
    Then the finished video is exactly the sum of `seconds`.
    """
    last = len(pictures) - 1
    clip_paths = []
    clip_seconds = []

    # 1. One moving clip per picture.
    for number in range(len(pictures)):
        length = seconds[number]
        if number < last:
            length = length + video_editor.FADE_SECONDS      # room for the fade into the next clip

        if number < len(effects):
            effect = effects[number]
        else:
            effect = "zoom_in"                               # not enough effects: use the default

        clip_path = out_path.parent / f"{out_path.stem}_clip_{number + 1}.mp4"
        video_editor.make_moving_clip(pictures[number], length, effect, clip_path)
        clip_paths.append(clip_path)
        clip_seconds.append(length)

    # 2. Join them with soft fades.
    total = video_editor.join(clip_paths, clip_seconds, out_path)

    # 3. Delete the helper clips.
    for clip_path in clip_paths:
        clip_path.unlink()

    return round(total, 2)
