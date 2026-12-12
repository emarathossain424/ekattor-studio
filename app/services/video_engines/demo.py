"""
demo.py — the DEMO video engine. No AI, free, about 1 second per shot.

It makes a slow zoom into the start picture with FFmpeg. The prompt and the seed
are ignored. Use it to test the whole flow without a GPU and without cost.

The FFmpeg work itself is in video_editor.py (make_moving_clip), the one place
for every FFmpeg command, so all of them follow the same safety rules.
"""
from app.services import video_editor


class DemoEngine:
    """Follows the VideoEngine shape (base.py): it has make_shot()."""

    def make_shot(self, start_image, prompt, seconds, seed, out_path, report):
        """A slow zoom into start_image, `seconds` long. Save as .mp4. Return 0 (free)."""
        report("Making a demo shot", 0)
        video_editor.make_moving_clip(start_image, seconds, "zoom_in", out_path)
        report("Demo shot ready", 100)
        return 0
