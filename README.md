# Auto Reel Builder (v3.0)
A lightweight, unlimited, open-source Python + FFmpeg tool that automatically merges multiple video clips into a 9:16 vertical Reel/Short with voiceover.

## Requirements
- Python 3.8+
- FFmpeg (`winget install Gyan.FFmpeg` on Windows, `brew install ffmpeg` on macOS)

## Quick Start
1. Put your `.mp4` clips inside the `clips/` folder.
2. Put your voiceover as `audio/voice.mp3`.
3. Run:
   ```bash
   python build_reel.py
