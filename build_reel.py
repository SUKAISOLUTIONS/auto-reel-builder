import os
import glob
import subprocess
import json

CLIPS_DIR = "clips"
AUDIO_DIR = "audio"
OUTPUT_DIR = "output"
OUTPUT_FILE = os.path.join(OUTPUT_DIR, "final_reel.mp4")

IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png")
VIDEO_EXTENSIONS = (".mp4", ".mov", ".mkv")

IMAGE_DURATION = 4  # seconds per image clip
FPS = 30
FADE_DURATION = 0.5  # seconds for fade-in/out transition
FIT_MODE = "blur"    # "blur" (blurred background for 16:9) or "crop" (center crop to fill)

def run_cmd(cmd):
    print(f"[INFO] Running: {' '.join(cmd)}")
    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if result.returncode != 0:
        print("[ERROR] FFmpeg stderr:\n", result.stderr)
        raise RuntimeError("FFmpeg command failed.")

def get_video_duration(file_path):
    """Get exact video duration in seconds using ffprobe."""
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "json",
        file_path
    ]
    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if result.returncode != 0:
        return 0.0
    data = json.loads(result.stdout)
    return float(data["format"]["duration"])

def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    
    all_files = sorted(glob.glob(os.path.join(CLIPS_DIR, "*")))
    media_files = [
        f for f in all_files
        if f.lower().endswith(VIDEO_EXTENSIONS + IMAGE_EXTENSIONS)
    ]
    
    if not media_files:
        print(f"[WARNING] No supported video or image files found in '{CLIPS_DIR}/'.")
        return

    print(f"[INFO] Found {len(media_files)} media file(s). Fit mode: {FIT_MODE}")

    temp_files = []
    concat_list_path = os.path.join(OUTPUT_DIR, "concat_list.txt")

    # 1. Process each media file into a 1080x1920, 30fps clip with fades
    for i, mf in enumerate(media_files):
        temp_out = os.path.join(OUTPUT_DIR, f"temp_{i}.mp4")
        is_image = mf.lower().endswith(IMAGE_EXTENSIONS)

        if is_image:
            print(f"[INFO] Converting image to animated clip (Ken Burns zoom): {os.path.basename(mf)}")
            total_frames = IMAGE_DURATION * FPS
            fade_out_start = max(0, IMAGE_DURATION - FADE_DURATION)
            vf_filter = (
                f"scale=1080:1920:force_original_aspect_ratio=increase,"
                f"crop=1080:1920,"
                f"zoompan=z='min(zoom+0.0015,1.15)':d={total_frames}:"
                f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps={FPS},"
                f"setsar=1,"
                f"fade=t=in:st=0:d={FADE_DURATION},"
                f"fade=t=out:st={fade_out_start}:d={FADE_DURATION}"
            )
            cmd = [
                "ffmpeg", "-y",
                "-loop", "1", "-i", mf,
                "-vf", vf_filter,
                "-t", str(IMAGE_DURATION),
                "-c:v", "libx264", "-preset", "fast", "-crf", "23",
                "-pix_fmt", "yuv420p",
                "-an",
                temp_out
            ]
        else:
            print(f"[INFO] Normalizing video clip ({FIT_MODE}): {os.path.basename(mf)}")
            duration = get_video_duration(mf)
            fade_out_start = max(0, duration - FADE_DURATION)

            if FIT_MODE == "blur":
                filter_complex = (
                    f"[0:v]scale=1080:1920:force_original_aspect_ratio=increase,"
                    f"crop=1080:1920,boxblur=20:10[bg];"
                    f"[0:v]scale=1080:1920:force_original_aspect_ratio=decrease[fg];"
                    f"[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1,"
                    f"fade=t=in:st=0:d={FADE_DURATION},"
                    f"fade=t=out:st={fade_out_start}:d={FADE_DURATION}[outv]"
                )
                cmd = [
                    "ffmpeg", "-y", "-i", mf,
                    "-filter_complex", filter_complex,
                    "-map", "[outv]",
                    "-r", str(FPS),
                    "-c:v", "libx264", "-preset", "fast", "-crf", "23",
                    "-pix_fmt", "yuv420p",
                    "-an",
                    temp_out
                ]
            else:
                vf_filter = (
                    f"scale=1080:1920:force_original_aspect_ratio=increase,"
                    f"crop=1080:1920,setsar=1,"
                    f"fade=t=in:st=0:d={FADE_DURATION},"
                    f"fade=t=out:st={fade_out_start}:d={FADE_DURATION}"
                )
                cmd = [
                    "ffmpeg", "-y", "-i", mf,
                    "-vf", vf_filter,
                    "-r", str(FPS),
                    "-c:v", "libx264", "-preset", "fast", "-crf", "23",
                    "-pix_fmt", "yuv420p",
                    "-an",
                    temp_out
                ]

        run_cmd(cmd)
        temp_files.append(temp_out)

    # 2. Create concat list file for merging videos
    with open(concat_list_path, "w", encoding="utf-8") as f:
        for tf in temp_files:
            abs_path = os.path.abspath(tf).replace("\\", "/")
            f.write(f"file '{abs_path}'\n")

    merged_video = os.path.join(OUTPUT_DIR, "merged_temp.mp4")
    run_cmd([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0",
        "-i", concat_list_path, "-c", "copy", merged_video
    ])

    # 3. Find any .mp3 audio files in the audio folder
    audio_files = sorted(glob.glob(os.path.join(AUDIO_DIR, "*.mp3")))
    temp_audio_list = os.path.join(OUTPUT_DIR, "audio_list.txt")
    merged_audio = os.path.join(OUTPUT_DIR, "merged_audio.mp3")

    if audio_files:
        print(f"[INFO] Found {len(audio_files)} audio file(s). Merging audio...")
        if len(audio_files) == 1:
            final_audio = audio_files[0]
        else:
            with open(temp_audio_list, "w", encoding="utf-8") as f:
                for af in audio_files:
                    abs_path = os.path.abspath(af).replace("\\", "/")
                    f.write(f"file '{abs_path}'\n")
            run_cmd([
                "ffmpeg", "-y", "-f", "concat", "-safe", "0",
                "-i", temp_audio_list, "-c", "copy", merged_audio
            ])
            final_audio = merged_audio

        run_cmd([
            "ffmpeg", "-y",
            "-i", merged_video,
            "-i", final_audio,
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k",
            OUTPUT_FILE
        ])
    else:
        print(f"[INFO] No .mp3 files found in '{AUDIO_DIR}/'. Saving video without audio...")
        os.replace(merged_video, OUTPUT_FILE)

    # 4. Clean up temporary files
    for fpath in temp_files + [concat_list_path, merged_video, temp_audio_list, merged_audio]:
        if os.path.exists(fpath):
            os.remove(fpath)

    print(f"\n[SUCCESS] Your v3.0 Reel is ready at: {OUTPUT_FILE}")

if __name__ == "__main__":
    main()