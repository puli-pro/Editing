"""faster-whisper adapter (English, and the Telugu baseline in the bake-off)."""

from __future__ import annotations

import gc
from pathlib import Path

from reels.asr.base import Segment, Transcript, Word, segment_id, word_id


class FasterWhisperEngine:
    name = "faster-whisper"

    def __init__(self, model: str = "large-v3-turbo", device: str = "cuda",
                 compute_type: str | None = None, beam_size: int = 5, hotwords: str | None = None):
        self.model = model
        self.device = device
        # Prepended to every 30 s window (unlike initial_prompt, which only primes the first):
        # carries spelling of names and nudges consistent casing and punctuation.
        self.hotwords = hotwords
        # int8_float16 on GPU fits 6 GB comfortably; int8 is the fast CPU path.
        self.compute_type = compute_type or ("int8_float16" if device == "cuda" else "int8")
        self.beam_size = beam_size
        self._model = None

    def load(self) -> None:
        from reels.winenv import add_nvidia_dll_dirs

        add_nvidia_dll_dirs()
        from faster_whisper import WhisperModel

        self._model = WhisperModel(self.model, device=self.device, compute_type=self.compute_type)

    def transcribe(self, audio: Path, language: str | None) -> Transcript:
        if self._model is None:
            self.load()
        segments_iter, info = self._model.transcribe(
            str(audio),
            language=language,
            beam_size=self.beam_size,
            word_timestamps=True,
            vad_filter=True,
            vad_parameters={"min_silence_duration_ms": 500},
            # Measured in Phase 0: without these, a warm int8 run invented ~50 words of
            # text after the speech ended (WER 0.6% -> 31.8%). Not feeding the previous
            # window back in breaks repetition loops; the silence threshold drops
            # hallucinated segments inside long pauses.
            condition_on_previous_text=False,
            hallucination_silence_threshold=2.0,
            hotwords=self.hotwords,
        )
        words: list[Word] = []
        segments: list[Segment] = []
        for seg in segments_iter:  # generator: decoding happens while iterating
            sid = segment_id(len(segments) + 1)
            segments.append(Segment(sid, round(seg.start, 3), round(seg.end, 3), seg.text.strip()))
            for w in seg.words or []:
                text = w.word.strip()
                if text:
                    words.append(Word(word_id(len(words) + 1), text, round(w.start, 3),
                                      round(w.end, 3), round(w.probability, 3), sid))
        return Transcript(
            engine=self.name,
            model=self.model,
            language=info.language,
            audio=str(audio),
            duration=round(info.duration, 3),
            words=words,
            segments=segments,
            word_timestamps="native",
            meta={"device": self.device, "compute_type": self.compute_type, "hotwords": self.hotwords,
                  "language_probability": round(info.language_probability, 3)},
        )

    def unload(self) -> None:
        self._model = None
        gc.collect()
