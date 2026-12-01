from pydub import AudioSegment
import subprocess
import os


def get_duration(path):
    result = subprocess.run(
        [
            "ffprobe",
            "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            path,
        ],
        capture_output=True,
        text=True,
        check=True,
    )

    return float(result.stdout.strip())


def synchronize_audio(audio_path, video_path, output_path):
    """
    Preserve the narration exactly.

    No tempo modification.
    No trimming.
    No silence padding.

    The renderer will instead extend the video to match this audio.
    """

    AudioSegment.from_mp3(audio_path).export(output_path, format="mp3")