import os
import json
import tempfile
import streamlit as st

from script_engine import ProceduralScriptEngine
from audio_engine import RealTimeAudioEngine
from visual_engine import RealTimeVisualEngine
from mux_engine import RealTimeMuxEngine


st.set_page_config(
    page_title="Real-Time Local Cinema Engine",
    page_icon="🎬",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Custom sleek dark studio styling
st.markdown(
    """
    <style>
    .block-container { padding-top: 1.5rem; padding-bottom: 2rem; }
    .metric-card {
        background-color: #111827;
        border: 1px solid #1f2937;
        border-radius: 10px;
        padding: 14px 18px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("🎬 Autonomous Real-Time Cinema Engine")
st.caption("100% Offline • Zero External APIs • Procedural Script, Voice, 2.5D Cinematography & FFmpeg Pipe")

# --- SIDEBAR: PRODUCTION CONTROLS ---
with st.sidebar:
    st.header("1. Story & Cast Setup")
    topic = st.text_input(
        "Core Story Topic / Concept",
        value="a clean-water sensor breakthrough in Islamabad",
    )
    genre = st.selectbox(
        "Visual & Narrative Genre",
        options=["tech_drama", "mystery", "motivational"],
        index=0,
    )
    target_duration = st.slider(
        "Target Runtime (Seconds)",
        min_value=8,
        max_value=60,
        value=16,
        step=2,
    )

    col_c1, col_c2 = st.columns(2)
    with col_c1:
        char_a = st.text_input("Lead Character A", value="Tariq")
    with col_c2:
        char_b = st.text_input("Lead Character B", value="Ayesha")

    st.header("2. Camera & Format")
    aspect_ratio = st.radio(
        "Output Resolution",
        options=["16:9 Widescreen (1280x720)", "9:16 Vertical (720x1280)"],
        index=0,
    )
    width, height = (1280, 720) if "16:9" in aspect_ratio else (720, 1280)

    generate_script_btn = st.button("📝 Generate / Refresh Scene Graph", use_container_width=True)

# --- SESSION STATE INITIALIZATION ---
if "script_data" not in st.session_state or generate_script_btn:
    script_engine = ProceduralScriptEngine()
    generated = script_engine.generate_script(
        topic=topic,
        genre=genre,
        target_duration_sec=target_duration,
        character_a=char_a.strip() or "Character A",
        character_b=char_b.strip() or "Character B",
    )
    generated["resolution"] = [width, height]
    st.session_state.script_data = generated
    st.session_state.render_result = None

script_data = st.session_state.script_data

# --- MAIN WORKSPACE: TABS ---
tab_studio, tab_script, tab_json = st.tabs(
    ["🎥 Real-Time Production Studio", "✏️ Editable Dialogue & Camera Beats", "🧬 Raw JSON Scene Graph"]
)

with tab_script:
    st.subheader("Director's Beat Sheet (Live Editable)")
    st.info("Edit any dialogue line, camera movement, or shot type below before rendering.")

    for idx, scene in enumerate(script_data["scenes"]):
        with st.expander(
            f"Scene {scene['scene_id']} — {scene['setting'].replace('_', ' ').title()} ({scene['total_duration']}s)",
            expanded=True,
        ):
            c1, c2, c3 = st.columns(3)
            with c1:
                scene["setting"] = st.selectbox(
                    "Environment",
                    ["rainy_city_night", "modern_office", "sunset_rooftop", "misty_forest"],
                    index=["rainy_city_night", "modern_office", "sunset_rooftop", "misty_forest"].index(scene["setting"]),
                    key=f"set_{idx}",
                )
            with c2:
                scene["camera_move"] = st.selectbox(
                    "Camera Rig",
                    ["dolly_in", "pan_right", "pan_left", "static_breath", "handheld_tense"],
                    index=["dolly_in", "pan_right", "pan_left", "static_breath", "handheld_tense"].index(scene["camera_move"]),
                    key=f"cam_{idx}",
                )
            with c3:
                scene["shot_type"] = st.selectbox(
                    "Shot Framing",
                    ["wide", "medium", "close_up"],
                    index=["wide", "medium", "close_up"].index(scene["shot_type"]),
                    key=f"shot_{idx}",
                )

            beat = scene["beats"][0]
            b1, b2 = st.columns([1, 3])
            with b1:
                beat["emotion"] = st.selectbox(
                    "Vocal Emotion",
                    ["neutral", "tense", "calm", "urgent", "excited"],
                    index=["neutral", "tense", "calm", "urgent", "excited"].index(beat["emotion"]),
                    key=f"emo_{idx}",
                )
            with b2:
                beat["text"] = st.text_input(
                    f"{beat['speaker']} Dialogue",
                    value=beat["text"],
                    key=f"txt_{idx}",
                )

with tab_json:
    st.subheader("Compiled Scene Graph Payload")
    st.code(json.dumps(script_data, indent=2), language="json")

with tab_studio:
    # Summary KPIs
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total Scenes", len(script_data["scenes"]))
    m2.metric("Estimated Runtime", f"{script_data['total_duration_sec']}s")
    m3.metric("Frame Rate", f"{script_data['fps']} FPS")
    m4.metric("Target Canvas", f"{width}×{height}")

    st.divider()

    render_btn = st.button("🚀 Render Real-Time Video Now", type="primary", use_container_width=True)

    if render_btn:
        work_dir = tempfile.mkdtemp(prefix="cinema_engine_")
        wav_out = os.path.join(work_dir, "master_audio.wav")
        mp4_out = os.path.join(work_dir, "cinema_production.mp4")

        progress_bar = st.progress(0, text="Initializing offline engines...")
        status_text = st.empty()

        try:
            # Stage 1: Audio & 30fps Lip-Sync Synthesis
            status_text.info("🔊 Synthesizing offline character voices, ambience, and 30fps lip-sync envelope...")
            audio_engine = RealTimeAudioEngine(sample_rate=24000, fps=30)
            audio_meta = audio_engine.build_audio_track(script_data, wav_out)
            progress_bar.progress(20, text="Audio track mastered. Starting real-time visual stream...")

            # Stage 2 & 3: In-Memory 2.5D Frame Generator -> FFmpeg Pipe
            visual_engine = RealTimeVisualEngine(width=width, height=height, fps=30)
            mux_engine = RealTimeMuxEngine(width=width, height=height, fps=30)

            total_frames = max(1, audio_meta["total_frames"])

            def on_frame_progress(current_f: int, total_f: int):
                pct = 20 + int((current_f / total_f) * 80)
                progress_bar.progress(
                    min(100, pct),
                    text=f"🎥 Rendering & encoding frame {current_f} / {total_f} in RAM...",
                )

            status_text.info("🎥 Streaming procedural 2.5D frames directly into FFmpeg pipe...")
            render_stats = mux_engine.render_mp4(
                frame_generator=visual_engine.stream_frames(script_data, audio_meta),
                wav_path=wav_out,
                output_mp4_path=mp4_out,
                total_frames=total_frames,
                progress_callback=on_frame_progress,
            )

            progress_bar.progress(100, text="✅ Production Complete!")
            status_text.success(
                f"Rendered {render_stats['rendered_frames']} frames in {render_stats['render_time_sec']}s "
                f"({render_stats['throughput_fps']} FPS) • File Size: {render_stats['file_size_mb']} MB"
            )

            with open(mp4_out, "rb") as f:
                video_bytes = f.read()
            with open(wav_out, "rb") as f:
                audio_bytes = f.read()

            st.session_state.render_result = {
                "video_bytes": video_bytes,
                "audio_bytes": audio_bytes,
                "stats": render_stats,
            }

        except Exception as e:
            st.error(f"Pipeline Error: {e}")

    # Display Final Video & Audio Player if rendered
    if st.session_state.get("render_result"):
        res = st.session_state.render_result
        st.subheader("🎞️ Final Master Output")

        v_col, a_col = st.columns([2, 1])
        with v_col:
            st.video(res["video_bytes"])
            st.download_button(
                label="⬇️ Download Master MP4",
                data=res["video_bytes"],
                file_name="autonomous_cinema_output.mp4",
                mime="video/mp4",
                use_container_width=True,
            )
        with a_col:
            st.markdown("**Mastered Audio Stem (WAV)**")
            st.audio(res["audio_bytes"], format="audio/wav")
            st.json(res["stats"])
