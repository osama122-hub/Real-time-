import os
import wave
import tempfile
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, lfilter
from typing import Dict, List, Tuple

try:
    import pyttsx3
    HAS_TTS = True
except ImportError:
    HAS_TTS = False


class RealTimeAudioEngine:
    """
    100% offline audio, voice, ambient soundscape, and 30fps lip-sync engine.
    Outputs a mastered WAV file + frame-by-frame mouth openness envelope.
    """

    def __init__(self, sample_rate: int = 24000, fps: int = 30):
        self.sr = sample_rate
        self.fps = fps
        self.samples_per_frame = int(self.sr / self.fps)

    def _synthesize_procedural_voice(self, duration_sec: float, pitch_hz: float, emotion: str) -> np.ndarray:
        """
        Pure-math fallback formant voice synthesizer if OS TTS is unavailable.
        Produces rhythmic syllable pulses with emotional pitch inflection.
        """
        t = np.linspace(0, duration_sec, int(self.sr * duration_sec), endpoint=False)
        
        # Syllable modulation (~4.5 syllables per second)
        syllable_env = np.maximum(0, np.sin(2 * np.pi * 4.5 * t)) ** 1.5
        
        # Emotional pitch contour
        if emotion == "urgent" or emotion == "excited":
            freq_mod = pitch_hz * (1.12 + 0.08 * np.sin(2 * np.pi * 2.5 * t))
        elif emotion == "tense":
            freq_mod = pitch_hz * (0.95 + 0.04 * np.sin(2 * np.pi * 6.0 * t))
        else:
            freq_mod = pitch_hz * (1.0 - 0.05 * (t / max(duration_sec, 0.1)))

        phase = 2 * np.pi * np.cumsum(freq_mod) / self.sr
        carrier = 0.6 * np.sin(phase) + 0.3 * np.sin(2 * phase) + 0.1 * np.sin(3 * phase)
        
        # Bandpass filter to human vocal range (300Hz - 3000Hz)
        b, a = butter(3, [300 / (0.5 * self.sr), 3000 / (0.5 * self.sr)], btype="band")
        vocal = lfilter(b, a, carrier * syllable_env)
        
        max_val = np.max(np.abs(vocal)) or 1.0
        return (vocal / max_val * 0.75).astype(np.float32)

    def _render_speech_clip(self, text: str, speaker_idx: int, emotion: str, target_duration: float) -> np.ndarray:
        """
        Renders offline speech via local OS engine and conforms it to target_duration.
        """
        target_samples = int(self.sr * target_duration)
        audio_data = None

        if HAS_TTS:
            tmp_path = tempfile.mktemp(suffix=".wav")
            try:
                engine = pyttsx3.init()
                voices = engine.getProperty("voices")
                if voices:
                    engine.setProperty("voice", voices[speaker_idx % len(voices)].id)
                
                # Adjust speech rate by emotion
                base_rate = 175 if emotion in ("urgent", "excited") else 155
                engine.setProperty("rate", base_rate)
                engine.save_to_file(text, tmp_path)
                engine.runAndWait()

                if os.path.exists(tmp_path) and os.path.getsize(tmp_path) > 44:
                    sr_in, wav = wavfile.read(tmp_path)
                    if wav.ndim > 1:
                        wav = wav.mean(axis=1)
                    wav = wav.astype(np.float32)
                    if np.max(np.abs(wav)) > 0:
                        wav /= np.max(np.abs(wav))
                    
                    # Resample to engine sample rate
                    x_old = np.linspace(0, 1, len(wav))
                    x_new = np.linspace(0, 1, int(len(wav) * (self.sr / sr_in)))
                    audio_data = np.interp(x_new, x_old, wav).astype(np.float32)
            except Exception:
                audio_data = None
            finally:
                if os.path.exists(tmp_path):
                    os.remove(tmp_path)

        if audio_data is None or len(audio_data) < 100:
            pitch = 135.0 if speaker_idx == 0 else 210.0
            audio_data = self._synthesize_procedural_voice(target_duration, pitch, emotion)

        # Pad or trim cleanly to match the exact scene beat timing
        if len(audio_data) < target_samples:
            pad = np.zeros(target_samples - len(audio_data), dtype=np.float32)
            audio_data = np.concatenate([audio_data, pad])
        else:
            audio_data = audio_data[:target_samples]

        return audio_data

    def _generate_ambience(self, total_samples: int, setting: str) -> np.ndarray:
        """
        Synthesizes procedural background ambience (rain, wind, or subtle room tone).
        """
        rng = np.random.default_rng(42)
        white = rng.standard_normal(total_samples).astype(np.float32)

        if setting == "rainy_city_night":
            # Soft rain hiss + distant low rumble
            b, a = butter(2, [400 / (0.5 * self.sr), 4500 / (0.5 * self.sr)], btype="band")
            amb = lfilter(b, a, white) * 0.14
        elif setting == "misty_forest":
            # Gentle wind swell
            t = np.linspace(0, total_samples / self.sr, total_samples)
            swell = 0.5 + 0.5 * np.sin(2 * np.pi * 0.15 * t)
            b, a = butter(2, 600 / (0.5 * self.sr), btype="low")
            amb = lfilter(b, a, white) * swell * 0.16
        else:
            # Warm indoor/rooftop room tone
            b, a = butter(2, 250 / (0.5 * self.sr), btype="low")
            amb = lfilter(b, a, white) * 0.08

        return amb.astype(np.float32)

    def build_audio_track(self, script_data: Dict, output_wav_path: str = "master_audio.wav") -> Dict:
        """
        Generates the complete vocal + ambient audio track and returns
        a 30fps lip-sync timeline for the visual renderer.
        """
        cast = script_data.get("cast", ["Character A", "Character B"])
        voice_timeline: List[np.ndarray] = []
        ambience_timeline: List[np.ndarray] = []
        speaker_per_frame: List[str] = []

        for scene in script_data["scenes"]:
            setting = scene["setting"]
            for beat in scene["beats"]:
                speaker = beat["speaker"]
                speaker_idx = cast.index(speaker) if speaker in cast else 0

                # 1. Vocal clip + trailing silence pause
                speech = self._render_speech_clip(
                    text=beat["text"],
                    speaker_idx=speaker_idx,
                    emotion=beat["emotion"],
                    target_duration=beat["duration_sec"]
                )
                pause_samples = int(self.sr * beat["pause_after"])
                pause_zeros = np.zeros(pause_samples, dtype=np.float32)

                beat_vocal = np.concatenate([speech, pause_zeros])
                beat_ambience = self._generate_ambience(len(beat_vocal), setting)

                voice_timeline.append(beat_vocal)
                ambience_timeline.append(beat_ambience)

                # Track active speaker per 30fps frame
                num_frames = int(np.ceil(len(beat_vocal) / self.samples_per_frame))
                speaker_per_frame.extend([speaker] * num_frames)

        full_voice = np.concatenate(voice_timeline)
        full_ambience = np.concatenate(ambience_timeline)

        # 2. Extract 30fps Lip-Sync RMS envelope & apply auto-ducking
        total_frames = int(np.ceil(len(full_voice) / self.samples_per_frame))
        lip_sync_envelope: List[float] = []
        ducking_curve = np.ones_like(full_voice)

        for f in range(total_frames):
            start = f * self.samples_per_frame
            end = min(start + self.samples_per_frame, len(full_voice))
            chunk = full_voice[start:end]

            rms = float(np.sqrt(np.mean(chunk ** 2))) if len(chunk) > 0 else 0.0
            # Normalize RMS to 0.0 - 1.0 mouth openness
            mouth_open = min(1.0, round(rms * 4.5, 3))
            lip_sync_envelope.append(mouth_open)

            # Duck background ambience by 70% (~ -10 dB) when speaking
            if mouth_open > 0.08:
                ducking_curve[start:end] = 0.30

        # 3. Mix & Master to 16-bit PCM WAV
        mixed = full_voice * 0.90 + (full_ambience * ducking_curve)
        mixed = np.clip(mixed, -0.98, 0.98)
        pcm_int16 = (mixed * 32767).astype(np.int16)

        wavfile.write(output_wav_path, self.sr, pcm_int16)

        return {
            "wav_path": output_wav_path,
            "sample_rate": self.sr,
            "fps": self.fps,
            "total_frames": total_frames,
            "lip_sync_envelope": lip_sync_envelope,
            "active_speaker_per_frame": speaker_per_frame[:total_frames]
        }


if __name__ == "__main__":
    from script_engine import ProceduralScriptEngine

    script = ProceduralScriptEngine().generate_script(
        topic="an autonomous real-time cinema engine",
        target_duration_sec=12
    )
    audio_engine = RealTimeAudioEngine()
    audio_meta = audio_engine.build_audio_track(script, "test_master.wav")

    print(f"Generated WAV: {audio_meta['wav_path']}")
    print(f"Total 30fps Frames: {audio_meta['total_frames']}")
    print(f"Sample Lip-Sync Envelope (first 15 frames): {audio_meta['lip_sync_envelope'][:15]}")

