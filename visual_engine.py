import math
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from typing import Dict, Generator, List, Tuple


class RealTimeVisualEngine:
    """
    100% offline, zero-disk procedural image & cinematography renderer.
    Streams raw 1280x720 RGB numpy frames in real time from the Scene Graph + Lip-Sync data.
    """

    PALETTES = {
        "moody_neon": {
            "sky_top": (12, 18, 36),
            "sky_bot": (28, 45, 78),
            "midground": (18, 24, 42),
            "accent": (0, 210, 255),
            "rim": (255, 80, 140),
            "particle": (160, 210, 255, 110),
        },
        "cool_daylight": {
            "sky_top": (45, 75, 115),
            "sky_bot": (135, 175, 210),
            "midground": (38, 52, 70),
            "accent": (220, 240, 255),
            "rim": (255, 245, 220),
            "particle": (255, 255, 255, 45),
        },
        "warm_golden": {
            "sky_top": (58, 28, 52),
            "sky_bot": (235, 130, 65),
            "midground": (42, 22, 34),
            "accent": (255, 195, 90),
            "rim": (255, 160, 70),
            "particle": (255, 220, 140, 80),
        },
        "dramatic_contrast": {
            "sky_top": (14, 22, 20),
            "sky_bot": (44, 68, 62),
            "midground": (16, 28, 25),
            "accent": (120, 220, 180),
            "rim": (190, 245, 220),
            "particle": (200, 230, 220, 60),
        },
    }

    CHARACTER_STYLES = [
        {"skin": (218, 172, 138), "hair": (28, 24, 26), "coat": (34, 48, 74), "shirt": (230, 235, 240)},
        {"skin": (226, 182, 148), "hair": (52, 30, 24), "coat": (92, 38, 54), "shirt": (242, 228, 215)},
    ]

    def __init__(self, width: int = 1280, height: int = 720, fps: int = 30):
        self.w = width
        self.h = height
        self.fps = fps
        self._bg_cache: Dict[str, Image.Image] = {}
        self.font_sub = self._load_font(26)
        self.font_tag = self._load_font(18)

    def _load_font(self, size: int) -> ImageFont.FreeTypeFont:
        for name in ("arial.ttf", "DejaVuSans.ttf", "Helvetica.ttc"):
            try:
                return ImageFont.truetype(name, size)
            except Exception:
                continue
        return ImageFont.load_default()

    def _build_environment_plate(self, setting: str, lighting_mood: str) -> Image.Image:
        """
        Procedurally paints a wide 1600x900 multi-layer backdrop plate so camera pans
        and zooms never show black borders.
        """
        key = f"{setting}_{lighting_mood}"
        if key in self._bg_cache:
            return self._bg_cache[key]

        pw, ph = int(self.w * 1.25), int(self.h * 1.25)
        pal = self.PALETTES.get(lighting_mood, self.PALETTES["moody_neon"])

        # 1. Smooth vertical sky gradient
        y_ratio = np.linspace(0, 1, ph)[:, None, None]
        top = np.array(pal["sky_top"], dtype=np.float32)
        bot = np.array(pal["sky_bot"], dtype=np.float32)
        grad = (top * (1 - y_ratio) + bot * y_ratio).astype(np.uint8)
        grad_img = np.repeat(grad, pw, axis=1)
        plate = Image.fromarray(grad_img, mode="RGB")
        draw = ImageDraw.Draw(plate, "RGBA")

        # 2. Architectural / Environmental Midground Silhouettes
        rng = np.random.default_rng(abs(hash(key)) % (2**32))
        if setting in ("rainy_city_night", "sunset_rooftop"):
            x = 0
            while x < pw:
                bw = int(rng.integers(75, 165))
                bh = int(rng.integers(180, 440))
                by = ph - bh - 60
                draw.rectangle([x, by, x + bw, ph], fill=pal["midground"] + (255,))
                # Procedural lit windows
                for wy in range(by + 20, ph - 120, 28):
                    for wx in range(x + 14, x + bw - 18, 22):
                        if rng.random() > 0.62:
                            alpha = int(rng.integers(90, 210))
                            draw.rectangle(
                                [wx, wy, wx + 10, wy + 15],
                                fill=pal["accent"] + (alpha,)
                            )
                x += bw + int(rng.integers(6, 22))
        elif setting == "modern_office":
            # Sleek glass mullions & warm interior depth
            draw.rectangle([0, int(ph * 0.68), pw, ph], fill=(24, 30, 40, 255))
            for gx in range(80, pw, 220):
                draw.rectangle([gx, 0, gx + 14, int(ph * 0.72)], fill=(20, 26, 36, 230))
                draw.line([gx + 16, 0, gx + 16, int(ph * 0.72)], fill=pal["accent"] + (90,), width=2)
        else:
            # Layered misty forest ridges
            for layer in range(3):
                pts = [(0, ph)]
                base_y = int(ph * (0.45 + layer * 0.12))
                for px in range(0, pw + 80, 60):
                    py = base_y + int(math.sin(px * 0.01 + layer) * 35 + rng.integers(-18, 18))
                    pts.append((px, py))
                pts.append((pw, ph))
                shade = tuple(max(8, c - layer * 6) for c in pal["midground"]) + (240,)
                draw.polygon(pts, fill=shade)

        # Subtle atmospheric depth blur
        plate = plate.filter(ImageFilter.GaussianBlur(radius=1.4))
        self._bg_cache[key] = plate
        return plate

    def _compute_camera_transform(
        self, camera_move: str, shot_type: str, progress: float, frame_idx: int
    ) -> Tuple[float, float, float]:
        """
        Returns (zoom_scale, offset_x, offset_y) for virtual cinematography.
        """
        # Smooth cubic ease-in-out
        ease = progress * progress * (3.0 - 2.0 * progress)

        base_zoom = {"wide": 1.0, "medium": 1.18, "close_up": 1.38}.get(shot_type, 1.1)
        zoom = base_zoom
        ox, oy = 0.0, 0.0

        if camera_move == "dolly_in":
            zoom = base_zoom + 0.12 * ease
        elif camera_move == "pan_right":
            ox = -60.0 + 120.0 * ease
        elif camera_move == "pan_left":
            ox = 60.0 - 120.0 * ease
        elif camera_move == "handheld_tense":
            ox = math.sin(frame_idx * 0.37) * 6.5 + math.cos(frame_idx * 0.19) * 4.0
            oy = math.cos(frame_idx * 0.43) * 5.0
            zoom = base_zoom + 0.04 * ease
        else:  # static_breath
            zoom = base_zoom + 0.025 * math.sin(progress * math.pi)

        return zoom, ox, oy

    def _draw_character(
        self,
        draw: ImageDraw.ImageDraw,
        cx: float,
        cy: float,
        scale: float,
        char_idx: int,
        is_speaking: bool,
        mouth_open: float,
        emotion: str,
        frame_idx: int,
        rim_color: Tuple[int, int, int],
    ):
        """
        Renders an articulated 2D character with idle breathing, natural eye-blinks,
        emotional brow angles, and 30fps lip-sync mouth geometry.
        """
        style = self.CHARACTER_STYLES[char_idx % len(self.CHARACTER_STYLES)]
        dim_factor = 1.0 if is_speaking else 0.78

        def shade(rgb: Tuple[int, int, int]) -> Tuple[int, int, int]:
            return tuple(int(c * dim_factor) for c in rgb)

        # Idle breathing cycle (~0.25 Hz)
        breath_y = math.sin(frame_idx * 0.08 + char_idx) * 4.5 * scale
        head_tilt = math.sin(frame_idx * 0.05 + char_idx) * 3.0 * scale if is_speaking else 0.0

        # Torso & shoulders
        torso_w = 190 * scale
        torso_h = 260 * scale
        ty = cy + 95 * scale + breath_y
        draw.rounded_rectangle(
            [cx - torso_w / 2, ty, cx + torso_w / 2, ty + torso_h],
            radius=int(48 * scale),
            fill=shade(style["coat"]),
            outline=rim_color if is_speaking else None,
            width=max(1, int(2 * scale)),
        )
        # Inner collar / shirt V-neck
        draw.polygon(
            [
                (cx - 32 * scale, ty),
                (cx + 32 * scale, ty),
                (cx, ty + 78 * scale),
            ],
            fill=shade(style["shirt"]),
        )

        # Neck
        draw.rectangle(
            [cx - 22 * scale, cy + 52 * scale + breath_y * 0.5, cx + 22 * scale, ty + 12 * scale],
            fill=shade(style["skin"]),
        )

        # Head
        hx = cx + head_tilt
        hy = cy + breath_y * 0.6
        hw, hh = 64 * scale, 78 * scale
        draw.ellipse(
            [hx - hw, hy - hh, hx + hw, hy + hh],
            fill=shade(style["skin"]),
        )

        # Hair silhouette
        draw.pieslice(
            [hx - hw * 1.04, hy - hh * 1.08, hx + hw * 1.04, hy + hh * 0.35],
            start=185,
            end=355,
            fill=shade(style["hair"]),
        )

        # Natural Eye Blink every ~3.2 seconds (96 frames)
        blink_cycle = (frame_idx + char_idx * 41) % 96
        is_blinking = blink_cycle in (0, 1, 2)

        eye_y = hy - 10 * scale
        for side in (-1, 1):
            ex = hx + side * 24 * scale
            if is_blinking:
                draw.line(
                    [ex - 10 * scale, eye_y, ex + 10 * scale, eye_y],
                    fill=(30, 25, 25),
                    width=max(2, int(3 * scale)),
                )
            else:
                draw.ellipse(
                    [ex - 10 * scale, eye_y - 7 * scale, ex + 10 * scale, eye_y + 7 * scale],
                    fill=(245, 245, 248),
                )
                pupil_shift = (3 * scale) if char_idx == 0 else (-3 * scale)
                draw.ellipse(
                    [
                        ex - 4.5 * scale + pupil_shift,
                        eye_y - 4.5 * scale,
                        ex + 4.5 * scale + pupil_shift,
                        eye_y + 4.5 * scale,
                    ],
                    fill=(22, 24, 30),
                )

            # Emotional Eyebrows
            brow_y = eye_y - 16 * scale
            tilt = 0.0
            if emotion in ("tense", "urgent"):
                tilt = 5.0 * scale * side
            elif emotion == "excited":
