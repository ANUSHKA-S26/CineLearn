from gtts import gTTS
from pathlib import Path


def text_to_speech(text, output_file, voice=None):
    """
    Generate free English narration using Google Text-to-Speech.
    Saves the generated speech as an MP3 file.
    """

    if not text or not text.strip():
        raise ValueError("Narration text cannot be empty.")

    output_path = Path(output_file)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    tts = gTTS(
        text=text,
        lang="en",
        slow=False
    )

    tts.save(str(output_path))

    print(f"Audio generated successfully: {output_path}")