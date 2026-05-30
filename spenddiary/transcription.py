from __future__ import annotations

from groq import Groq


class GroqTranscriber:
    def __init__(self, api_key: str) -> None:
        self.client = Groq(api_key=api_key)

    def transcribe(self, audio_path: str) -> str:
        with open(audio_path, "rb") as audio_file:
            transcription = self.client.audio.transcriptions.create(
                file=audio_file,
                model="whisper-large-v3",
                temperature=0,
                language="ru",
                response_format="verbose_json",
            )
        return transcription.text.strip()

