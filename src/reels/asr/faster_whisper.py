"""faster-whisper adapter (English, and the Telugu baseline in the bake-off)."""

from __future__ import annotations

import gc
from pathlib import Path

from reels.asr.base import Segment, Transcript, Word, segment_id, word_id


class FasterWhisperEngine:
    name = "faster-whisper"

    def __init__(self, model: str = "large-v3-turbo", device: str = "cuda",
                 compute_type: str | None = None, beam_size: int = 5, hotwords: str | None = None,
                 batched: bool = False, chunk_length: int | None = None, batch_size: int = 4):
        self.model = model
        self.device = device
        # Batched mode cuts the audio at speech pauses (VAD) into chunks of up to `chunk_length`
        # seconds and decodes each on its own. Fine-tunes trained on short utterances
        # (IndicWhisper) skip whole sentences in long-form mode; this mode fixes that.
        self.batched = batched
        self.chunk_length = chunk_length
        self.batch_size = batch_size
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
        if self.batched:
            from faster_whisper import BatchedInferencePipeline

            segments_iter, info = BatchedInferencePipeline(self._model).transcribe(
                str(audio),
                language=language,
                beam_size=self.beam_size,
                batch_size=self.batch_size,
                word_timestamps=True,
                vad_filter=True,
                chunk_length=self.chunk_length,
                hotwords=self.hotwords,
            )
            return self._collect(audio, segments_iter, info)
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
        return self._collect(audio, segments_iter, info)

    def _collect(self, audio: Path, segments_iter, info) -> Transcript:
        words: list[Word] = []
        segments: list[Segment] = []
        for seg in segments_iter:  # generator: decoding happens while iterating
            sid = segment_id(len(segments) + 1)
            # float(): batched mode returns NumPy scalars, which json cannot write.
            segments.append(Segment(sid, round(float(seg.start), 3), round(float(seg.end), 3), seg.text.strip()))
            for w in seg.words or []:
                text = w.word.strip()
                if text:
                    words.append(Word(word_id(len(words) + 1), text, round(float(w.start), 3),
                                      round(float(w.end), 3), round(float(w.probability), 3), sid))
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
                  "mode": f"batched(chunk={self.chunk_length or 30})" if self.batched else "sequential",
                  "language_probability": round(info.language_probability, 3)},
        )

    def unload(self) -> None:
        self._model = None
        gc.collect()
