# Auto Reel Builder (v4.0)

An open-source, unlimited, agent-ready **Python + FFmpeg** automation tool that builds **1080×1920 (9:16)** vertical Reels/Shorts from mixed video clips, images, voiceovers, and background music.

## Features
- **Mixed Media Support:** Combine `.mp4`, `.mov`, `.mkv`, `.jpg`, `.jpeg`, `.png`, and `.webp` files in one folder.
- **Image-to-Video (Ken Burns Zoom):** Automatically converts static images into smooth animated zoom clips.
- **Blurred Background (`--fit blur`):** Keeps 16:9 landscape videos uncropped with a blurred vertical background.
- **Smooth Transitions:** Automatic fade-in and fade-out transitions on every clip.
- **Natural Sorting:** Orders files properly (`1`, `2`, `10` instead of `1`, `10`, `2`).
- **Voiceover + Background Music Mixing:** Automatically mixes voiceovers from `audio/` with background music from `music/`.
- **Agent-Ready CLI:** Full command-line flags for integration into AI agents and automation pipelines.

## Requirements
- Python 3.8+
- FFmpeg (`winget install Gyan.FFmpeg` on Windows, `brew install ffmpeg` on macOS)

## Quick Start
1. Place videos/images in `clips/`
2. Place voiceover `.mp3` files in `audio/` (optional)
3. Place a background music `.mp3` file in `music/` (optional)
4. Run:
   ```bash
   python build_reel.py
