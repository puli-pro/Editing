"""faster-whisper adapter (English, and the Telugu baseline in the bake-off)."""

from __future__ import annotations

import gc
from pathlib import Path

from reels.asr.base import Segment, Transcript, Word, segment_id, word_id


def collapse_repeats(words: list[Word], max_run: int = 2) -> list[Word]:
    """Decoder loops repeat a word ("ఓపెన్ ఓపెన్ ఓపెన్ ఓపెన్"). People do say a word twice
    ("click చేయండి, click చేయండి"), so runs up to `max_run` stay; longer runs keep the first
    `max_run`, and the last kept word absorbs the looped time so no gap opens in the timeline."""
    out: list[Word] = []
    run = 0
    for w in words:
        if out and w.text == out[-1].text:
            run += 1
            if run >= max_run:
                out[-1].end = w.end
                continue
        else:
            run = 0
        out.append(w)
    return out


class FasterWhisperEngine:
    name = "faster-whisper"

    def __init__(self, model: str = "large-v3-turbo", device: str = "cuda",
                 compute_type: str | None = None, beam_size: int = 5, hotwords: str | None = None,
                 batched: bool = False, chunk_length: int | None = None, batch_size: int = 4,
                 windowed: bool = False, overlap: float = 2.0):
        self.model = model
        self.device = device
        # Batched mode cuts the audio at speech pauses (VAD) into chunks of up to `chunk_length`
        # seconds and decodes each on its own. Fine-tunes trained on short utterances
        # (IndicWhisper) skip whole sentences in long-form mode; this mode fixes that.
        self.batched = batched
        self.chunk_length = chunk_length
        self.batch_size = batch_size
        self.vad_parameters = {"min_silence_duration_ms": 100, "speech_pad_ms": 200}
        # Windowed mode: fixed windows of `chunk_length` s overlapping by `overlap` s, stitched at
        # the middle of each overlap. Needed when the voice never pauses (music under it): VAD
        # chunks then end mid-word. Words cut by a window edge are dropped; the neighbour has them.
        self.windowed = windowed
        self.overlap = overlap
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
        if self.windowed:
            return self._transcribe_windowed(audio, language)
        if self.batched:
            from faster_whisper import BatchedInferencePipeline

            segments_iter, info = BatchedInferencePipeline(self._model).transcribe(
                str(audio),
                language=language,
                beam_size=self.beam_size,
                batch_size=self.batch_size,
                word_timestamps=True,
                vad_filter=True,
                # Short pauses become split points, so chunks end between phrases. With music under
                # the voice there are no long pauses, and chunks were cut through words (and even
                # through Telugu characters, leaving U+FFFD) on the creator's first real clip.
                vad_parameters=self.vad_parameters,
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

    def _transcribe_windowed(self, audio: Path, language: str | None) -> Transcript:
        from faster_whisper import decode_audio

        rate = 16000
        samples = decode_audio(str(audio), sampling_rate=rate)
        total = len(samples) / rate
        size = float(self.chunk_length or 10)
        step = max(size - self.overlap, 1.0)
        starts = [0.0]
        while starts[-1] + size < total:
            starts.append(starts[-1] + step)

        words: list[Word] = []
        segments: list[Segment] = []
        detected = None
        for k, s0 in enumerate(starts):
            s1 = min(s0 + size, total)
            # Keep words whose middle lies between the overlap midpoints with the neighbours.
            keep_from = s0 + self.overlap / 2 if k > 0 else 0.0
            keep_to = s1 - self.overlap / 2 if k < len(starts) - 1 else total + 1
            chunk = samples[int(s0 * rate):int(s1 * rate)]
            # One deterministic pass per window. Measured on the creator's clip: with Whisper's
            # temperature fallback (re-decoding "unreliable" windows at rising randomness) eight
            # 10 s windows took 348 s and produced loops ("ఓపెన్ ఓపెన్ ఓపెన్ ఓపెన్").
            # No no_repeat_ngram_size / repetition_penalty: Telugu is many byte-level tokens per
            # character, and banning repeated token 3-grams turned the output into gibberish.
            # Loops are collapsed after decoding instead (collapse_repeats).
            segs, info = self._model.transcribe(
                chunk, language=language, beam_size=self.beam_size, word_timestamps=True,
                vad_filter=False, condition_on_previous_text=False, hotwords=self.hotwords,
                temperature=0.0)
            detected = detected or info.language
            kept: list[Word] = []
            for seg in segs:
                for w in seg.words or []:
                    text = w.word.strip().replace("�", "")
                    start, end = float(w.start) + s0, float(w.end) + s0
                    if not text or not keep_from <= (start + end) / 2 < keep_to:
                        continue
                    kept.append(Word("", text, round(start, 3), round(end, 3), round(float(w.probability), 3), ""))
            kept = collapse_repeats(kept)
            if not kept:
                continue
            sid = segment_id(len(segments) + 1)
            segments.append(Segment(sid, kept[0].start, kept[-1].end, " ".join(w.text for w in kept)))
            for w in kept:
                w.id, w.segment = word_id(len(words) + 1), sid
                words.append(w)
        return Transcript(
            engine=self.name, model=self.model, language=detected or language, audio=str(audio),
            duration=round(total, 3), words=words, segments=segments, word_timestamps="native",
            meta={"device": self.device, "compute_type": self.compute_type, "hotwords": self.hotwords,
                  "mode": f"windowed({size:g}s, overlap {self.overlap:g}s)"})

    def _collect(self, audio: Path, segments_iter, info) -> Transcript:
        words: list[Word] = []
        segments: list[Segment] = []
        for seg in segments_iter:  # generator: decoding happens while iterating
            sid = segment_id(len(segments) + 1)
            # float(): batched mode returns NumPy scalars, which json cannot write.
            segments.append(Segment(sid, round(float(seg.start), 3), round(float(seg.end), 3), seg.text.strip()))
            for w in seg.words or []:
                text = w.word.strip().replace("�", "")   # half a character from a cut chunk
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
