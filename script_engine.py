import json
import random
import re
from dataclasses import dataclass, asdict
from typing import List, Dict

@dataclass
class DialogueBeat:
    speaker: str
    text: str
    emotion: str          # neutral, urgent, calm, tense, excited
    duration_sec: float
    pause_after: float

@dataclass
class SceneNode:
    scene_id: int
    setting: str          # rainy_city_night, modern_office, sunset_rooftop, misty_forest
    lighting_mood: str    # moody_neon, warm_golden, cool_daylight, dramatic_contrast
    camera_move: str      # dolly_in, pan_right, pan_left, static_breath, handheld_tense
    shot_type: str        # wide, medium, close_up
    beats: List[DialogueBeat]
    total_duration: float

class ProceduralScriptEngine:
    """
    100% offline, zero-API narrative & cinematography beat generator.
    Expands a topic/prompt into a timed, camera-directed JSON Scene Graph.
    """

    SETTINGS_BY_GENRE = {
        "tech_drama": ["rainy_city_night", "modern_office", "sunset_rooftop"],
        "mystery": ["rainy_city_night", "misty_forest", "modern_office"],
        "motivational": ["sunset_rooftop", "modern_office", "misty_forest"],
    }

    LIGHTING_MAP = {
        "rainy_city_night": "moody_neon",
        "modern_office": "cool_daylight",
        "sunset_rooftop": "warm_golden",
        "misty_forest": "dramatic_contrast",
    }

    def __init__(self, words_per_second: float = 2.4):
        self.wps = words_per_second

    def _estimate_duration(self, text: str) -> float:
        words = len(re.findall(r"\w+", text))
        return round(max(1.8, words / self.wps), 2)

    def generate_script(
        self,
        topic: str,
        genre: str = "tech_drama",
        target_duration_sec: int = 20,
        character_a: str = "Tariq",
        character_b: str = "Ayesha"
    ) -> Dict:
        settings = self.SETTINGS_BY_GENRE.get(genre, self.SETTINGS_BY_GENRE["tech_drama"])
        
        # Narrative arc templates (Setup -> Escalation -> Turning Point -> Payoff)
        arc_beats = [
            {
                "shot": "wide",
                "cam": "pan_right",
                "speaker": character_a,
                "emotion": "tense",
                "line": f"Everyone said building {topic} without outside backing was impossible."
            },
            {
                "shot": "medium",
                "cam": "dolly_in",
                "speaker": character_b,
                "emotion": "calm",
                "line": f"Let them doubt. Look at the live telemetry—{topic} is already outperforming their benchmarks."
            },
            {
                "shot": "close_up",
                "cam": "handheld_tense",
                "speaker": character_a,
                "emotion": "urgent",
                "line": "We only get one shot to prove this works in real time. Are the core systems locked?"
            },
            {
                "shot": "medium",
                "cam": "static_breath",
                "speaker": character_b,
                "emotion": "excited",
                "line": f"Every module is green. Start the sequence—tonight {topic} changes everything."
            }
        ]

        scenes: List[SceneNode] = []
        accumulated_time = 0.0
        idx = 0

        while accumulated_time < target_duration_sec:
            template = arc_beats[idx % len(arc_beats)]
            setting = settings[idx % len(settings)]
            lighting = self.LIGHTING_MAP[setting]

            dur = self._estimate_duration(template["line"])
            pause = 0.45

            beat = DialogueBeat(
                speaker=template["speaker"],
                text=template["line"],
                emotion=template["emotion"],
                duration_sec=dur,
                pause_after=pause
            )

            scene_total = round(dur + pause, 2)
            scene = SceneNode(
                scene_id=idx + 1,
                setting=setting,
                lighting_mood=lighting,
                camera_move=template["cam"],
                shot_type=template["shot"],
                beats=[beat],
                total_duration=scene_total
            )
            scenes.append(scene)
            accumulated_time += scene_total
            idx += 1

        return {
            "project_title": f"Story: {topic.title()}",
            "genre": genre,
            "fps": 30,
            "resolution":,
            "total_duration_sec": round(accumulated_time, 2),
            "cast": [character_a, character_b],
            "scenes": [asdict(s) for s in scenes]
        }

if __name__ == "__main__":
    engine = ProceduralScriptEngine()
    script_data = engine.generate_script(
        topic="an autonomous real-time cinema engine",
        genre="tech_drama",
        target_duration_sec=18
    )
    print(json.dumps(script_data, indent=2))
