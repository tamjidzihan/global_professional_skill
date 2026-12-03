from pathlib import Path

from django.core.exceptions import ValidationError


MAX_AUDIO_FILE_SIZE = 50 * 1024 * 1024
ALLOWED_AUDIO_EXTENSIONS = {
    ".aac",
    ".flac",
    ".m4a",
    ".mp3",
    ".oga",
    ".ogg",
    ".opus",
    ".wav",
}


def validate_audio_file(value):
    extension = Path(value.name).suffix.lower()
    if extension not in ALLOWED_AUDIO_EXTENSIONS:
        raise ValidationError(
            "Unsupported audio format. Use MP3, M4A, AAC, WAV, OGG, OPUS, or FLAC."
        )
    if value.size > MAX_AUDIO_FILE_SIZE:
        raise ValidationError("Audio files cannot exceed 50 MB.")
