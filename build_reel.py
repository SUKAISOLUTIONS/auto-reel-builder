import os
import re
import glob
import json
import argparse
import subprocess

IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp")
VIDEO_EXTENSIONS = (".mp4", ".mov", ".mkv")


def natural_sort_key(path):
    """Sort filenames naturally so 1, 2, 10 stays in numerical order."""
    filename = os.path.basename(path)
    return [int(text) if text.isdigit() else text.lower() for text in re.split(r"(\d+)", filename)]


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


def parse_args():
    parser = argparse.ArgumentParser(
        description="Auto Reel Builder v4.0 - Automated 9:16 Reel/Short builder powered by Python + FFmpeg."
    )
    parser.add_argument("--clips-dir", default="clips", help="Folder containing video/image clips")
    parser.add_argument("--audio-dir", default="audio", help="Folder containing voiceover .mp3 files")
    parser.add_argument("--music-dir", default="music", help="Folder containing background music .mp3 file")
    parser.add_argument("--output-dir", default="output", help="Folder to save the final Reel")
    parser.add_argument("--output-file", default="final_reel.mp4", help="Output filename")
    parser.add_argument("--fit", choices=["blur", "crop"], default="blur", help="Fit mode for non-9:16 clips")
    parser.add_argument("--img-duration", type=float, default=4.0, help="Seconds per image clip")
    parser.add_argument("--fade", type=float, default=0.5, help="Fade-in/out duration in seconds")
    parser.add_argument("--fps", type=int, default=30, help="Output frames per second")
    parser.add_argument("--music-volume", type=float, default=0.15, help="Background music volume (0.0 to 1.0)")
    return parser.parse_args()


def main():
    args = parse_args()
    os.makedirs(args.output_dir, exist_ok=True)
    os.makedirs(args.music_dir, exist_ok=True)
    output_path = os.path.join(args.output_dir, args.output_file)

    all_files = sorted(glob.glob(os.path.join(args.clips_dir, "*")), key=natural_sort_key)
    media_files = [
        f for f in all_files
        if f.lower().endswith(VIDEO_EXTENSIONS + IMAGE_EXTENSIONS)
    ]

    if not media_files:
        print(f"[WARNING] No supported video or image files found in '{args.clips_dir}/'.")
        return

    print(f"[INFO] Found {len(media_files)} media file(s). Fit mode: {args.fit}")

    temp_files = []
    concat_list_path = os.path.join(args.output_dir, "concat_list.txt")

    # 1. Process each media file into a 1080x1920 clip with fades
    for i, mf in enumerate(media_files):
        temp_out = os.path.join(args.output_dir, f"temp_{i}.mp4")
        is_image = mf.lower().endswith(IMAGE_EXTENSIONS)

        if is_image:
            print(f"[INFO] Converting image to animated clip (Ken Burns zoom): {os.path.basename(mf)}")
            total_frames = int(args.img_duration * args.fps)
            fade_out_start = max(0, args.img_duration - args.fade)
            vf_filter = (
                f"scale=1080:1920:force_original_aspect_ratio=increase,"
                f"crop=1080:1920,"
                f"zoompan=z='min(zoom+0.0015,1.15)':d={total_frames}:"
                f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps={args.fps},"
                f"setsar=1,"
                f"fade=t=in:st=0:d={args.fade},"
                f"fade=t=out:st={fade_out_start}:d={args.fade}"
            )
            cmd = [
                "ffmpeg", "-y",
                "-loop", "1", "-i", mf,
                "-vf", vf_filter,
                "-t", str(args.img_duration),
                "-c:v", "libx264", "-preset", "fast", "-crf", "23",
                "-pix_fmt", "yuv420p",
                "-an",
                temp_out
            ]
        else:
            print(f"[INFO] Normalizing video clip ({args.fit}): {os.path.basename(mf)}")
            duration = get_video_duration(mf)
            fade_out_start = max(0, duration - args.fade)

            if args.fit == "blur":
                filter_complex = (
                    f"[0:v]scale=1080:1920:force_original_aspect_ratio=increase,"
                    f"crop=1080:1920,boxblur=20:10[bg];"
                    f"[0:v]scale=1080:1920:force_original_aspect_ratio=decrease[fg];"
                    f"[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1,"
                    f"fade=t=in:st=0:d={args.fade},"
                    f"fade=t=out:st={fade_out_start}:d={args.fade}[outv]"
                )
                cmd = [
                    "ffmpeg", "-y", "-i", mf,
                    "-filter_complex", filter_complex,
                    "-map", "[outv]",
                    "-r", str(args.fps),
                    "-c:v", "libx264", "-preset", "fast", "-crf", "23",
                    "-pix_fmt", "yuv420p",
                    "-an",
                    temp_out
                ]
            else:
                vf_filter = (
                    f"scale=1080:1920:force_original_aspect_ratio=increase,"
                    f"crop=1080:1920,setsar=1,"
                    f"fade=t=in:st=0:d={args.fade},"
                    f"fade=t=out:st={fade_out_start}:d={args.fade}"
                )
                cmd = [
                    "ffmpeg", "-y", "-i", mf,
                    "-vf", vf_filter,
                    "-r", str(args.fps),
                    "-c:v", "libx264", "-preset", "fast", "-crf", "23",
                    "-pix_fmt", "yuv420p",
                    "-an",
                    temp_out
                ]

        run_cmd(cmd)
        temp_files.append(temp_out)

    # 2. Concatenate normalized clips
    with open(concat_list_path, "w", encoding="utf-8") as f:
        for tf in temp_files:
            abs_path = os.path.abspath(tf).replace("\\", "/")
            f.write(f"file '{abs_path}'\n")

    merged_video = os.path.join(args.output_dir, "merged_temp.mp4")
    run_cmd([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0",
        "-i", concat_list_path, "-c", "copy", merged_video
    ])

    # 3. Gather voiceover (.mp3) and background music (.mp3)
    audio_files = sorted(glob.glob(os.path.join(args.audio_dir, "*.mp3")), key=natural_sort_key)
    music_files = sorted(glob.glob(os.path.join(args.music_dir, "*.mp3")), key=natural_sort_key)
    temp_audio_list = os.path.join(args.output_dir, "audio_list.txt")
    merged_audio = os.path.join(args.output_dir, "merged_audio.mp3")

    final_voice = None
    if audio_files:
        print(f"[INFO] Found {len(audio_files)} voiceover file(s).")
        if len(audio_files) == 1:
            final_voice = audio_files[0]
        else:
            with open(temp_audio_list, "w", encoding="utf-8") as f:
                for af in audio_files:
                    abs_path = os.path.abspath(af).replace("\\", "/")
                    f.write(f"file '{abs_path}'\n")
            run_cmd([
                "ffmpeg", "-y", "-f", "concat", "-safe", "0",
                "-i", temp_audio_list, "-c", "copy", merged_audio
            ])
            final_voice = merged_audio

    bg_music = music_files[0] if music_files else None
    if bg_music:
        print(f"[INFO] Found background music: {os.path.basename(bg_music)} (volume: {args.music_volume})")

    # 4. Merge video + voiceover + background music
    if final_voice and bg_music:
        print("[INFO] Mixing voiceover and background music...")
        run_cmd([
            "ffmpeg", "-y",
            "-i", merged_video,
            "-i", final_voice,
            "-stream_loop", "-1", "-i", bg_music,
            "-filter_complex",
            f"[1:a]volume=1.0[voice];[2:a]volume={args.music_volume}[bgm];[voice][bgm]amix=inputs=2:duration=first:dropout_transition=2[aout]",
            "-map", "0:v", "-map", "[aout]",
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k",
            output_path
        ])
    elif final_voice:
        run_cmd([
            "ffmpeg", "-y",
            "-i", merged_video,
            "-i", final_voice,
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k",
            output_path
        ])
    elif bg_music:
        video_duration = get_video_duration(merged_video)
        run_cmd([
            "ffmpeg", "-y",
            "-i", merged_video,
            "-stream_loop", "-1", "-i", bg_music,
            "-t", str(video_duration),
            "-filter_complex", f"[1:a]volume={args.music_volume}[aout]",
            "-map", "0:v", "-map", "[aout]",
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k",
            output_path
        ])
    else:
        print("[INFO] No audio or music files found. Saving video without audio...")
        os.replace(merged_video, output_path)

    # 5. Clean up temporary files
    for fpath in temp_files + [concat_list_path, merged_video, temp_audio_list, merged_audio]:
        if os.path.exists(fpath):
            os.remove(fpath)

    print(f"\n[SUCCESS] Your v4.0 Reel is ready at: {output_path}")


if __name__ == "__main__":
    main()
