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
                 windowed: bool = False, overlap: float = 5.0):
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
        # EXPERIMENTAL, off: batched window decoding is 3-4x faster but dropped ~60 of 531 FLEURS words.
        # Kept for the speed investigation (HANDOFF backlog item 1); re-measure before enabling.
        self.batch_windows = False
        self.lead = 0.0              # fallback hand-over offset after the next window's start
        self.tail_guard = 2.0        # never hand over within this many seconds of a window's end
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
        """Fixed windows of `chunk_length` s, each starting `chunk_length - overlap` s after the last.

        Ownership: window k keeps the words whose middle lies between its own start and the next
        window's start. Found on the creator's clip: the model under-decodes the last few seconds
        of a window and stretches its final word over them, so the overlap must come from the
        NEXT window's start, where decoding is strong (midpoint stitching kept the stretched word).

        Speed: windows alternate into two groups whose members never overlap, and each group is
        decoded as one batch (BatchedInferencePipeline with clip_timestamps), so every segment maps
        to exactly one window by time.
        """
        from faster_whisper import BatchedInferencePipeline, decode_audio

        import numpy as np

        rate = 16000
        samples = decode_audio(str(audio), sampling_rate=rate)
        total = len(samples) / rate
        # Pad with silence so the last window's weak tail falls on silence, not on the last words
        # (without it the clip's final 5 s came back as two stretched words).
        samples = np.concatenate([samples, np.zeros(int(self.overlap * rate), dtype=samples.dtype)])
        padded = len(samples) / rate
        size = float(self.chunk_length or 10)
        step = max(size - self.overlap, 1.0)
        starts = [0.0]
        while starts[-1] + size < padded:
            starts.append(starts[-1] + step)
        windows = [(s0, min(s0 + size, padded)) for s0 in starts]
        # Hand-over points. Measured: on a music bed (no pauses) the next window's start is best
        # (clip 141 -> 197 words); on speech with pauses that cuts sentences at window starts and
        # costs accuracy (FLEURS CER 9.8% -> 14.8%). So hand over in a pause when the overlap has one.
        from reels.asr.refine import silent_spans

        spans = silent_spans(Path(audio)) if len(starts) > 1 else []
        bounds = []
        for k in range(len(starts) - 1):
            lo, hi = starts[k + 1], windows[k][1] - self.tail_guard
            best = max(((max(lo, a), min(hi, b)) for a, b in spans if b > lo and a < hi),
                       key=lambda iv: iv[1] - iv[0], default=None)
            bounds.append((best[0] + best[1]) / 2 if best and best[1] - best[0] >= 0.15 else lo + self.lead)
        owned = [(0.0 if k == 0 else bounds[k - 1], bounds[k] if k < len(bounds) else total + 1)
                 for k in range(len(windows))]

        pipe = BatchedInferencePipeline(self._model)
        per_window: dict[int, list[Word]] = {k: [] for k in range(len(windows))}
        detected = None

        def keep(k: int, w, offset: float = 0.0) -> None:
            text = w.word.strip().replace("�", "")   # half a character from a cut window
            start, end = float(w.start) + offset, float(w.end) + offset
            if text and owned[k][0] <= (start + end) / 2 < min(owned[k][1], total):
                per_window[k].append(Word("", text, round(start, 3), round(min(end, total), 3),
                                          round(float(w.probability), 3), ""))

        if not self.batch_windows:
            for k, (s0, s1) in enumerate(windows):
                segs, info = self._model.transcribe(
                    samples[int(s0 * rate):int(s1 * rate)], language=language, beam_size=self.beam_size,
                    word_timestamps=True, vad_filter=False, condition_on_previous_text=False,
                    hotwords=self.hotwords, temperature=0.0)
                detected = detected or info.language
                for seg in segs:
                    for w in seg.words or []:
                        keep(k, w, s0)
        for group in ((range(0, len(windows), 2), range(1, len(windows), 2)) if self.batch_windows else ()):
            idx = list(group)
            if not idx:
                continue
            # One deterministic pass per window. With Whisper's temperature fallback eight 10 s
            # windows took 348 s and looped; no_repeat_ngram_size / repetition_penalty turned
            # Telugu (many byte tokens per character) into gibberish, so loops are collapsed after.
            segs, info = pipe.transcribe(
                samples, language=language, beam_size=self.beam_size, batch_size=self.batch_size,
                word_timestamps=True, vad_filter=False, hotwords=self.hotwords, temperature=0.0,
                clip_timestamps=[{"start": windows[k][0], "end": windows[k][1]} for k in idx])
            detected = detected or info.language
            for seg in segs:
                k = next((k for k in idx if windows[k][0] - 0.01 <= float(seg.start) < windows[k][1]), None)
                if k is None:
                    continue
                for w in seg.words or []:
                    keep(k, w)

        words: list[Word] = []
        segments: list[Segment] = []
        for k in range(len(windows)):
            kept = collapse_repeats(sorted(per_window[k], key=lambda w: w.start))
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
                  "mode": f"windowed({size:g}s, overlap {self.overlap:g}s, {'batched' if self.batch_windows else 'sequential'})"})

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
