import os
import shutil
import subprocess
import time
from typing import Callable, Dict, Generator, Optional
import numpy as np


class RealTimeMuxEngine:
    """
    Zero-disk FFmpeg raw-frame streaming multiplexer.
    Pipes in-memory RGB numpy frames directly into FFmpeg stdin and combines
    them with the mastered WAV audio track into a broadcast-ready MP4.
    """

    def __init__(self, width: int = 1280, height: int = 720, fps: int = 30):
        self.w = width
        self.h = height
        self.fps = fps
        self.ffmpeg_bin = shutil.which("ffmpeg")
        if not self.ffmpeg_bin:
            raise RuntimeError(
                "FFmpeg binary not found in PATH. Install FFmpeg first (e.g., 'winget install Gyan.FFmpeg' or 'brew install ffmpeg')."
            )

    def render_mp4(
        self,
        frame_generator: Generator[np.ndarray, None, None],
        wav_path: str,
        output_mp4_path: str = "final_cinema_output.mp4",
        total_frames: Optional[int] = None,
        progress_callback: Optional[Callable[[int, int], None]] = None,
    ) -> Dict:
        """
        Consumes raw RGB frames from frame_generator, pipes them directly to FFmpeg,
        and encodes H.264 + AAC audio into output_mp4_path in real time.
        """
        if not os.path.exists(wav_path):
            raise FileNotFoundError(f"Master audio file missing: {wav_path}")

        cmd = [
            self.ffmpeg_bin,
            "-y",
            # Input 0: Raw RGB24 video stream from Python stdin
            "-f", "rawvideo",
            "-vcodec", "rawvideo",
            "-pix_fmt", "rgb24",
            "-s", f"{self.w}x{self.h}",
            "-r", str(self.fps),
            "-i", "-",
            # Input 1: Pre-mastered WAV audio stream
            "-i", wav_path,
            # Video encoding settings (ultrafast + yuv420p for universal player compatibility)
            "-c:v", "libx264",
            "-preset", "ultrafast",
            "-crf", "20",
            "-pix_fmt", "yuv420p",
            # Audio encoding settings
            "-c:a", "aac",
            "-b:a", "192k",
            # End cleanly when shortest stream finishes
            "-shortest",
            "-movflags", "+faststart",
            output_mp4_path,
        ]

        t0 = time.time()
        process = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )

        rendered_frames = 0
        try:
            for frame in frame_generator:
                # Ensure contiguous uint8 RGB memory layout
                if frame.dtype != np.uint8 or not frame.flags["C_CONTIGUOUS"]:
                    frame = np.ascontiguousarray(frame, dtype=np.uint8)

                process.stdin.write(frame.tobytes())
                rendered_frames += 1

                if progress_callback and total_frames:
                    progress_callback(rendered_frames, total_frames)

            process.stdin.close()
            stderr_output = process.stderr.read().decode("utf-8", errors="ignore")
            return_code = process.wait()

            if return_code != 0:
                raise RuntimeError(f"FFmpeg encoding failed (code {return_code}):\n{stderr_output[-600:]}")

        except BrokenPipeError:
            stderr_output = process.stderr.read().decode("utf-8", errors="ignore")
            raise RuntimeError(f"FFmpeg pipe closed unexpectedly:\n{stderr_output[-600:]}")
        finally:
            if process.poll() is None:
                process.kill()

        elapsed = round(time.time() - t0, 2)
        fps_achieved = round(rendered_frames / max(elapsed, 0.01), 1)
        file_size_mb = round(os.path.getsize(output_mp4_path) / (1024 * 1024), 2)

        return {
            "mp4_path": output_mp4_path,
            "rendered_frames": rendered_frames,
            "render_time_sec": elapsed,
            "throughput_fps": fps_achieved,
            "file_size_mb": file_size_mb,
        }


if __name__ == "__main__":
    from script_engine import ProceduralScriptEngine
    from audio_engine import RealTimeAudioEngine
    from visual_engine import RealTimeVisualEngine

    # End-to-end CLI pipeline test (Steps 1 -> 2 -> 3 -> 4)
    print("1. Generating procedural script...")
    script = ProceduralScriptEngine().generate_script(
        topic="an autonomous real-time cinema engine",
        genre="tech_drama",
        target_duration_sec=10,
    )

    print("2. Synthesizing offline audio & lip-sync envelope...")
    audio_meta = RealTimeAudioEngine().build_audio_track(script, "test_master.wav")

    print("3. Streaming 2.5D frames directly into FFmpeg pipe...")
    visual_engine = RealTimeVisualEngine()
    mux_engine = RealTimeMuxEngine()

    result = mux_engine.render_mp4(
        frame_generator=visual_engine.stream_frames(script, audio_meta),
        wav_path=audio_meta["wav_path"],
        output_mp4_path="test_end_to_end.mp4",
        total_frames=audio_meta["total_frames"],
    )

    print("\n--- Render Complete ---")
    print(f"Output Video : {result['mp4_path']} ({result['file_size_mb']} MB)")
    print(f"Frames Muxed : {result['rendered_frames']} frames in {result['render_time_sec']}s ({result['throughput_fps']} FPS)")
