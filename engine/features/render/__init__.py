"""Render: the presets registry (styles found in engine/styles), voices, sound, and the render tools
(render_reel, preview_reel, check_reel, render_cover, render_thumbnail, render_image, render_slides)."""
from . import presets, voice, sound, reels, pictures, check  # noqa: F401  (each registers its routes and tools)
