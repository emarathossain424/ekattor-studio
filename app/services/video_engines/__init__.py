"""
video_engines — the engines that turn a start picture into a moving shot.

Pick one with the setting VIDEO_ENGINE:

    from app.config import settings
    from app.services import video_engines

    engine = video_engines.get_engine(settings.VIDEO_ENGINE)
    cost = engine.make_shot(start_image, prompt, seconds, seed, out_path, report)

The shape every engine follows is in base.py.
"""
from app.services.video_engines.comfyui import ComfyUIEngine
from app.services.video_engines.demo import DemoEngine


def get_engine(name):
    """The video engine for this name: "demo" (free FFmpeg zoom) or "comfyui" (AI on this Mac)."""
    if name == "demo":
        return DemoEngine()
    if name == "comfyui":
        return ComfyUIEngine()
    raise ValueError(f'Unknown VIDEO_ENGINE "{name}". Use "demo" or "comfyui".')
