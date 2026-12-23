#!/usr/bin/env python3
"""
ZEDHELLKING — animated contribution-grid identity banner.

Simulates a segmented neon worm that hunts glowing energy orbs, eats them
(with particle bursts), grows longer, and cycles through a rotating neon
palette. The whole simulation is baked into a seamlessly looping GIF that
renders natively on GitHub profile READMEs.

Usage:
    python3 generate_animation.py            # writes assets/zedhellking-contribution-grid.gif
    python3 generate_animation.py --preview  # also writes a PNG of frame 0
"""

from __future__ import annotations

import argparse
import math
import os
import random
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

# ---------------------------------------------------------------- config ---

W, H = 1120, 480
FPS = 25
DURATION_SECONDS = 10.0
FRAMES = int(FPS * DURATION_SECONDS)          # 250 frames
GIF_DURATION_MS = 40                          # per-frame delay -> 25 fps
MAX_PALETTE_COLORS = 96                       # adaptive palette per animation
EASE = lambda t: t * t * (3 - 2 * t)          # smoothstep for color blending

BG = (13, 17, 23)                             # GitHub dark #0D1117
GRID_X, GRID_Y = 122, 230
GRID_COLUMNS, GRID_ROWS = 53, 7
CELL_SIZE, CELL_GAP = 13, 4
CELL_STEP = CELL_SIZE + CELL_GAP
GRID_RIGHT = GRID_X + GRID_COLUMNS * CELL_STEP - CELL_GAP
GRID_BOTTOM = GRID_Y + GRID_ROWS * CELL_STEP - CELL_GAP

# Rotating neon palette (name, head, core body, glow)
PALETTE = [
    ("electric purple", (202, 96, 255), (128, 32, 214), (58, 10, 110)),
    ("cyber blue",      (86, 170, 255), (28, 96, 214),  (10, 34, 108)),
    ("neon green",      (110, 255, 140), (22, 190, 80), (8, 66, 28)),
    ("blood red",       (255, 92, 84),  (196, 30, 34),  (84, 8, 12)),
    ("hot pink",        (255, 96, 176), (214, 34, 110), (88, 10, 48)),
    ("cyan",            (86, 240, 255), (20, 170, 200), (8, 62, 78)),
    ("golden yellow",   (255, 208, 92), (214, 148, 28), (86, 54, 10)),
]

FONT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                         "fonts", "Orbitron-Black.ttf")

rng = random.Random(90210)  # fixed seed => deterministic, reproducible GIF


def build_contribution_grid():
    grid_rng = random.Random(2026)
    levels = []
    for _ in range(GRID_ROWS):
        row = []
        for _ in range(GRID_COLUMNS):
            roll = grid_rng.random()
            row.append(0 if roll < 0.55 else 1 if roll < 0.78 else 2 if roll < 0.91 else 3 if roll < 0.98 else 4)
        levels.append(row)
    return levels


CONTRIBUTIONS = build_contribution_grid()

# ------------------------------------------------------------- utilities ---


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def lerp_color(c1: tuple, c2: tuple, t: float) -> tuple:
    return (
        round(lerp(c1[0], c2[0], t)),
        round(lerp(c1[1], c2[1], t)),
        round(lerp(c1[2], c2[2], t)),
    )


def clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def ease_in_out(t: float) -> float:
    t = clamp(t, 0.0, 1.0)
    return t * t * (3 - 2 * t)


# ------------------------------------------------------------ simulation ---

class Particle:
    __slots__ = ("x", "y", "vx", "vy", "life", "max_life", "size", "color")

    def __init__(self, x, y, color):
        ang = rng.uniform(0, 2 * math.pi)
        spd = rng.uniform(0.4, 2.4)
        self.x, self.y = x, y
        self.vx, self.vy = math.cos(ang) * spd, math.sin(ang) * spd
        self.max_life = rng.randint(14, 30)
        self.life = self.max_life
        self.size = rng.uniform(1.0, 3.2)
        self.color = color

    def step(self):
        self.x += self.vx
        self.y += self.vy
        self.vx *= 0.92
        self.vy *= 0.92
        self.life -= 1

    @property
    def dead(self):
        return self.life <= 0


class Orb:
    __slots__ = ("x", "y", "phase", "spawn_t", "alive", "radius")

    def __init__(self, x, y, spawn_t):
        self.x, self.y = x, y
        self.phase = rng.uniform(0, 2 * math.pi)
        self.spawn_t = spawn_t
        self.alive = True
        self.radius = rng.uniform(5.5, 7.5)

    def pos(self, t):
        # gentle floating drift so orbs feel alive
        return (self.x + 3.0 * math.sin(t * 0.9 + self.phase),
                self.y + 3.0 * math.cos(t * 1.15 + self.phase * 1.7))


def bolt_points(x1, y1, x2, y2, seed, steps=7, jitter=5.0):
    points = [(x1, y1)]
    dx, dy = x2 - x1, y2 - y1
    length = max(1.0, math.hypot(dx, dy))
    nx, ny = -dy / length, dx / length
    for i in range(1, steps):
        progress = i / steps
        wave = math.sin(seed * 1.7 + i * 2.41) * jitter
        points.append((x1 + dx * progress + nx * wave,
                       y1 + dy * progress + ny * wave))
    points.append((x2, y2))
    return points


def draw_bolt(draw, x1, y1, x2, y2, color, alpha, seed, width=1):
    points = bolt_points(x1, y1, x2, y2, seed)
    draw.line(points, fill=color + (alpha,), width=width)
    for i in range(1, len(points) - 1, 2):
        x, y = points[i]
        r = 1.5 if width > 1 else 1.0
        draw.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, alpha))


class Worm:
    def __init__(self):
        self.x, self.y = GRID_X + GRID_COLUMNS * CELL_STEP * 0.5, GRID_Y + GRID_ROWS * CELL_STEP * 0.55
        self.angle = rng.uniform(0, 2 * math.pi)
        self.speed = 3.6
        self.base_speed = 3.6
        self.growth = 0.0          # accumulates when eating orbs
        self.trail: list[tuple] = []   # (x, y) history
        self.turn_boost = 0.0
        self.wobble_phase = rng.uniform(0, 2 * math.pi)
        self.cell_heat = {}

    @property
    def length(self):
        # starts at 26 segments, +3 segments per orb eaten, capped
        return min(26 + int(self.growth // 1) * 3, 88)

    def steer_toward(self, tx, ty, intensity=1.0):
        desired = math.atan2(ty - self.y, tx - self.x)
        diff = (desired - self.angle + math.pi) % (2 * math.pi) - math.pi
        self.angle += diff * 0.085 * intensity
        self.turn_boost = min(1.0, self.turn_boost + abs(diff) * 0.12)

    def wander(self, t):
        # slow serpentine idle motion so it never looks robotic
        self.angle += math.sin(t * 0.35 + self.wobble_phase) * 0.022
        self.turn_boost *= 0.97

    def step(self):
        # slight speed-up while turning for organic feel
        self.speed = self.base_speed + self.turn_boost * 1.4
        self.x += math.cos(self.angle) * self.speed
        self.y += math.sin(self.angle) * self.speed

        # reflect softly inside the contribution grid so the activity cells stay alive
        left, right = GRID_X - 14, GRID_RIGHT + 14
        top, bottom = GRID_Y - 14, GRID_BOTTOM + 14
        if self.x < left:
            self.x = left
            self.angle = math.pi - self.angle + rng.uniform(-0.25, 0.25)
        elif self.x > right:
            self.x = right
            self.angle = math.pi - self.angle + rng.uniform(-0.25, 0.25)
        if self.y < top:
            self.y = top
            self.angle = -self.angle + rng.uniform(-0.25, 0.25)
        elif self.y > bottom:
            self.y = bottom
            self.angle = -self.angle + rng.uniform(-0.25, 0.25)

        for key in list(self.cell_heat):
            self.cell_heat[key] *= 0.93
            if self.cell_heat[key] < 0.03:
                del self.cell_heat[key]
        column = int((self.x - GRID_X) / CELL_STEP)
        row = int((self.y - GRID_Y) / CELL_STEP)
        if 0 <= column < GRID_COLUMNS and 0 <= row < GRID_ROWS:
            self.cell_heat[(column, row)] = 1.0

        self.trail.append((self.x, self.y))
        if len(self.trail) > 2000:
            self.trail = self.trail[-2000:]

    def segments(self, spacing=6.2, count=None):
        n = count if count is not None else self.length
        segs = []
        hist = self.trail
        if len(hist) < 2:
            return [(self.x, self.y)]
        idx = len(hist) - 1
        target_d = 0.0
        acc = 0.0
        prev = hist[idx]
        segs.append(prev)
        while len(segs) < n and idx > 0:
            cur = hist[idx - 1]
            d = math.hypot(cur[0] - prev[0], cur[1] - prev[1])
            acc += d
            while acc >= target_d and len(segs) < n:
                f = 1.0 if d == 0 else (target_d - (acc - d)) / d
                f = clamp(f, 0.0, 1.0)
                segs.append((lerp(prev[0], cur[0], f),
                             lerp(prev[1], cur[1], f)))
                target_d += spacing
            prev = cur
            idx -= 1
        # not enough history yet -> extrapolate backwards
        while len(segs) < n:
            last = segs[-1]
            first = segs[0]
            ang = math.atan2(first[1] - last[1], first[0] - last[0]) if len(segs) > 1 else self.angle
            segs.append((last[0] - math.cos(ang) * spacing,
                         last[1] - math.sin(ang) * spacing))
        return segs


# ------------------------------------------------------------ rendering ---

def segment_radius(i: int, n: int) -> float:
    """Tapered body: chunky head, slim tail."""
    head = 10.5
    tail = 3.0
    if n <= 1:
        return head
    f = i / (n - 1)
    return head + (tail - head) * (f ** 0.85)


def draw_worm_layer(segs, base_col, core_col, glow_col, t):
    """Draw the worm on its own RGBA layer (glow pass + body pass)."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    n = len(segs)

    # --- wide soft glow pass ---
    for i in range(n - 1, -1, -1):
        x, y = segs[i]
        r = segment_radius(i, n)
        fade = 1.0 - (i / n) * 0.55
        col = lerp_color(core_col, glow_col, 0.45)
        a = int(46 * fade)
        d.ellipse([x - r * 2.5, y - r * 2.5, x + r * 2.5, y + r * 2.5],
                  fill=col + (a,))

    # --- body pass (tail -> head so head overlaps on top) ---
    for i in range(n - 1, 0, -1):
        x, y = segs[i]
        px, py = segs[i - 1]
        r = segment_radius(i, n)
        pr = segment_radius(i - 1, n)
        # alternating faint banding for a scaled/segmented look
        band = 0.82 if (i % 2 == 0) else 1.0
        col = lerp_color(core_col, base_col, 0.35 * band)
        a = 255 if i < n * 0.65 else int(255 * (1 - (i - n * 0.65) / (n * 0.35)))
        a = int(a)
        d.line([px, py, x, y], fill=col + (a,), width=max(2, int(r * 2)))
        d.ellipse([x - r, y - r, x + r, y + r], fill=col + (a,))

    # head
    hx, hy = segs[0]
    hr = segment_radius(0, n)
    head_col = lerp_color(core_col, base_col, 0.55)
    d.ellipse([hx - hr, hy - hr, hx + hr, hy + hr], fill=head_col + (255,))
    # inner head highlight
    d.ellipse([hx - hr * 0.55, hy - hr * 0.55, hx + hr * 0.55, hy + hr * 0.55],
              fill=lerp_color(base_col, (255, 255, 255), 0.25) + (200,))

    # --- eyes (white hot with colored pupil), facing travel direction ---
    ang = math.atan2(segs[1][1] - hy, segs[1][0] - hx) if n > 1 else 0.0
    er = hr * 0.30
    for side in (-1, 1):
        ox = math.cos(ang + side * math.pi / 2) * hr * 0.52
        oy = math.sin(ang + side * math.pi / 2) * hr * 0.52
        ex, ey = hx + ox, hy + oy
        # glow behind the eyes
        d.ellipse([ex - er * 2.4, ey - er * 2.4, ex + er * 2.4, ey + er * 2.4],
                  fill=(255, 255, 255, 40))
        d.ellipse([ex - er, ey - er, ex + er, ey + er], fill=(255, 255, 255, 255))
        # pupil looking where it's heading
        pxo = math.cos(ang) * er * 0.4
        pyo = math.sin(ang) * er * 0.4
        pr = er * 0.52
        d.ellipse([ex + pxo - pr, ey + pyo - pr, ex + pxo + pr, ey + pyo + pr],
                  fill=lerp_color(base_col, (0, 0, 0), 0.35) + (255,))

    # --- motion-blur streaks behind the head (subtle) ---
    for k in range(1, 5):
        if n > k + 2:
            x2, y2 = segs[k * 3]
            x1, y1 = segs[0]
            a = int(30 - k * 6)
            if a > 0:
                d.line([x1, y1, x2, y2],
                       fill=lerp_color(base_col, (255, 255, 255), 0.3) + (a,),
                       width=max(2, int(hr * (1.2 - k * 0.2))))

    return layer


def draw_orb_layer(orbs, t, color):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for orb in orbs:
        if not orb.alive:
            continue
        ox, oy = orb.pos(t)
        # pop-in scale right after spawn
        age = t - orb.spawn_t
        scale = ease_in_out(clamp(age / 0.5, 0, 1))
        pulse = 0.85 + 0.15 * math.sin(t * 3.1 + orb.phase)
        r = orb.radius * scale * pulse
        # outer glow
        glow = lerp_color(color, (255, 255, 255), 0.15)
        d.ellipse([ox - r * 3.2, oy - r * 3.2, ox + r * 3.2, oy + r * 3.2],
                  fill=glow + (int(34 * scale),))
        d.ellipse([ox - r * 1.9, oy - r * 1.9, ox + r * 1.9, oy + r * 1.9],
                  fill=color + (int(120 * scale),))
        # hot white core
        cr = max(1.0, r * 0.45)
        d.ellipse([ox - cr, oy - cr, ox + cr, oy + cr],
                  fill=(255, 255, 255, int(235 * scale)))
        # orbiting sparkle ring
        for k in range(3):
            a = t * 2.2 + orb.phase + k * 2 * math.pi / 3
            sx = ox + math.cos(a) * r * 2.1
            sy = oy + math.sin(a) * r * 2.1
            sr = max(0.6, r * 0.18)
            d.ellipse([sx - sr, sy - sr, sx + sr, sy + sr],
                      fill=(255, 255, 255, int(150 * scale)))
    return layer


def draw_electric_layer(segs, head_col, core_col, t, flashes):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    n = len(segs)
    transform = max(0.0, math.sin(t * math.pi / 2.5)) ** 10
    plasma = lerp_color(head_col, (255, 45, 216), transform)

    # Fine discharges jump between alternating body segments.
    for i in range(2, n - 2, 4):
        x, y = segs[i]
        px, py = segs[i + 1]
        angle = math.atan2(py - y, px - x) + math.pi / 2
        reach = 5 + 3 * math.sin(t * 4.0 + i)
        ex = x + math.cos(angle) * reach
        ey = y + math.sin(angle) * reach
        draw_bolt(d, x, y, ex, ey, plasma, 155, t * 2 + i, 1)

    # Fast, delicate arcs around the head make the creature feel charged.
    hx, hy = segs[0]
    for i in range(4):
        angle = t * 1.8 + i * math.pi / 2 + math.sin(t + i) * 0.2
        reach = 22 + 8 * math.sin(t * 2.4 + i)
        draw_bolt(d, hx, hy, hx + math.cos(angle) * reach,
                  hy + math.sin(angle) * reach, plasma, 170, t * 3 + i, 1)

    # Small plasma sparks hover alongside the moving trail.
    for i in range(3, n, 5):
        x, y = segs[i]
        phase = t * 3.0 + i * 1.9
        sx = x + math.sin(phase) * 8
        sy = y + math.cos(phase * 1.2) * 8
        r = 1.2 + 0.7 * math.sin(phase * 1.8)
        d.ellipse([sx - r, sy - r, sx + r, sy + r], fill=plasma + (180,))

    # A restrained transformation pulse briefly shifts the electric signature.
    if transform > 0.45:
        halo = int(80 * transform)
        d.ellipse([hx - 18, hy - 18, hx + 18, hy + 18],
                  outline=plasma + (halo,), width=1)

    # Orb consumption creates an expanding wave and radial electrical burst.
    for flash_index, (fx, fy, age) in enumerate(flashes):
        progress = age / 16
        radius = 10 + age * 3.0
        alpha = max(0, int(180 * (1 - progress)))
        d.ellipse([fx - radius, fy - radius, fx + radius, fy + radius],
                  outline=plasma + (alpha,), width=2)
        for bolt_index in range(6):
            angle = bolt_index * math.pi / 3 + flash_index
            reach = radius + 16 + math.sin(age + bolt_index) * 4
            draw_bolt(d, fx, fy, fx + math.cos(angle) * reach,
                      fy + math.sin(angle) * reach, plasma, alpha, age + bolt_index, 1)

    return layer


def draw_contribution_grid_layer(worm, head_col, t):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    label_font = ImageFont.truetype(FONT_PATH, 12)
    month_font = ImageFont.truetype(FONT_PATH, 12)
    levels = [(22, 28, 35), (12, 74, 39), (18, 112, 48), (37, 157, 62), (78, 211, 89)]

    months = [(0, "DEC"), (5, "JAN"), (9, "FEB"), (14, "MAR"), (18, "APR"),
              (23, "MAY"), (27, "JUN"), (32, "JUL"), (36, "AUG"), (41, "SEP"),
              (45, "OCT"), (49, "NOV")]
    for column, label in months:
        d.text((GRID_X + column * CELL_STEP, GRID_Y - 28), label,
               font=month_font, fill=(154, 166, 180, 210))

    for row, label in ((0, "MON"), (2, "WED"), (4, "FRI")):
        y = GRID_Y + row * CELL_STEP + 1
        d.text((52, y), label, font=label_font, fill=(126, 140, 156, 210))

    for row in range(GRID_ROWS):
        for column in range(GRID_COLUMNS):
            x = GRID_X + column * CELL_STEP
            y = GRID_Y + row * CELL_STEP
            heat = worm.cell_heat.get((column, row), 0.0)
            base = levels[CONTRIBUTIONS[row][column]]
            pulse = 0.5 + 0.5 * math.sin(t * 3.0 + column * 0.7 + row)
            cell_col = lerp_color(base, head_col, min(1.0, heat * 0.72 + pulse * heat * 0.2))
            d.rounded_rectangle([x, y, x + CELL_SIZE, y + CELL_SIZE], radius=2,
                                fill=cell_col + (255,))
            if heat > 0.06:
                alpha = int(80 + min(160, heat * 160))
                d.rounded_rectangle([x - 2, y - 2, x + CELL_SIZE + 2, y + CELL_SIZE + 2],
                                    radius=3, outline=head_col + (alpha,), width=1)

    legend_y = GRID_BOTTOM + 27
    d.text((GRID_RIGHT - 120, legend_y + 1), "LESS", font=label_font,
           fill=(126, 140, 156, 210))
    for index, color in enumerate(levels):
        x = GRID_RIGHT - 82 + index * CELL_STEP
        d.rounded_rectangle([x, legend_y, x + CELL_SIZE, legend_y + CELL_SIZE],
                            radius=2, fill=color + (255,))
    d.text((GRID_RIGHT + 4, legend_y + 1), "MORE", font=label_font,
           fill=(126, 140, 156, 210))
    return layer


def draw_particle_layer(particles):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for p in particles:
        if p.dead:
            continue
        lf = p.life / p.max_life
        r = max(0.5, p.size * lf)
        a = int(215 * lf)
        col = lerp_color(p.color, (255, 255, 255), 0.35 * (1 - lf))
        d.ellipse([p.x - r, p.y - r, p.x + r, p.y + r], fill=col + (a,))
        # faint glow
        gr = r * 2.6
        d.ellipse([p.x - gr, p.y - gr, p.x + gr, p.y + gr], fill=col + (a // 5,))
    return layer


def palette_at(t: float):
    """Continuous rotation through the neon palette."""
    total = len(PALETTE)
    pos = (t / 5.0) % total            # full cycle every 5 * total seconds -> 50s; too slow for 10s loop
    # for a 10s seamless loop we need the palette to return to its start:
    # use (t / DURATION_SECONDS) * total so after 10s we've gone full circle
    pos = (t / DURATION_SECONDS) * total
    i0 = int(pos) % total
    i1 = (i0 + 1) % total
    frac = pos - int(pos)
    e = EASE(frac)
    name = PALETTE[i0][0]
    head = lerp_color(PALETTE[i0][1], PALETTE[i1][1], e)
    core = lerp_color(PALETTE[i0][2], PALETTE[i1][2], e)
    glow = lerp_color(PALETTE[i0][3], PALETTE[i1][3], e)
    return name, head, core, glow


def draw_background_layer(t):
    """Dark gradient + faint grid + subtle vignette, all static-ish."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    # vertical gradient
    top = (13, 17, 23)
    bot = (6, 8, 12)
    for y in range(H):
        f = y / (H - 1)
        c = lerp_color(top, bot, f)
        d.line([(0, y), (W, y)], fill=c + (255,))
    # faint tech grid on a transparent overlay so the opaque gradient stays intact
    grid_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grid_layer)
    grid = (145, 190, 220, 20)
    for x in range(0, W, 56):
        gd.line([(x, 0), (x, H)], fill=grid, width=1)
    for y in range(0, H, 56):
        gd.line([(0, y), (W, y)], fill=grid, width=1)
    layer = Image.alpha_composite(layer, grid_layer)
    # soft edge vignette on its own overlay
    vignette = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    vd = ImageDraw.Draw(vignette)
    for (cx, cy, r) in ((0, 0, 260), (W, 0, 260), (0, H, 260), (W, H, 260)):
        for i in range(18, 0, -1):
            a = int(2.2)
            vd.ellipse([cx - r * i / 18, cy - r * i / 18,
                        cx + r * i / 18, cy + r * i / 18],
                       fill=(0, 0, 0, a))
    return Image.alpha_composite(layer, vignette)


def draw_title_layer(color, t):
    """ZEDHELLKING wordmark with animated glow + scanline shimmer."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    font = ImageFont.truetype(FONT_PATH, 78)
    text = "ZEDHELLKING"
    bbox = d.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    tx = (W - tw) // 2 - bbox[0]
    ty = 58 - bbox[1]

    # animated glow intensity
    pulse = 0.6 + 0.4 * math.sin(t * 1.6)

    # wide soft outer glow (cheap: draw text several times with blur later)
    glow_col = lerp_color(color, (120, 220, 255), 0.25)
    for off, a in ((6, int(38 * pulse)), (3, int(60 * pulse))):
        d.text((tx, ty), text, font=font, fill=glow_col + (a,),
               stroke_width=off, stroke_fill=glow_col + (a,))

    # mid glow
    d.text((tx, ty), text, font=font, fill=glow_col + (int(110 * pulse),),
           stroke_width=1, stroke_fill=glow_col + (int(120 * pulse),))

    # hot core: near-white with the current neon tint
    core = lerp_color(color, (255, 255, 255), 0.72)
    d.text((tx, ty), text, font=font, fill=core + (255,))

    # animated diagonal shimmer sweeping across the letters
    sweep_pos = (t / DURATION_SECONDS) * (W + 300) - 150
    for i, ch in enumerate(text):
        # approximate per-character x via cumulative bbox
        pass
    # cheaper shimmer: translucent white band multiplied via mask
    shimmer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shimmer)
    band_w = 130
    alpha_grad = [int(70 * (1 - abs(k - band_w / 2) / (band_w / 2))) for k in range(band_w)]
    for k, a in enumerate(alpha_grad):
        x = int(sweep_pos) + k - band_w // 2
        if 0 <= x < W:
            sd.line([(x, ty - 8), (x, ty + th + 20)], fill=(255, 255, 255, a))
    layer = Image.alpha_composite(layer, shimmer)
    return layer


def draw_subtitle_layer(color):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    font = ImageFont.truetype(FONT_PATH, 17)
    d = ImageDraw.Draw(layer)
    text = "C O N T R I B U T I O N   G R I D   //   L I V I N G   S I G N A L"
    bbox = d.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    tx = (W - tw) // 2 - bbox[0]
    ty = 168 - bbox[1]
    col = lerp_color(color, (200, 220, 235), 0.55)
    d.text((tx, ty), text, font=font, fill=col + (165,))
    return layer


def draw_underline_layer(color, t):
    """Thin animated divider under the subtitle."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    y = 196
    w_seg = 300
    x0 = (W - w_seg) // 2
    # base line
    d.line([(x0, y), (x0 + w_seg, y)], fill=lerp_color(color, (255, 255, 255), 0.2) + (90,), width=2)
    # travelling bright segment
    travel = (t / DURATION_SECONDS) * (w_seg + 90)
    bx = x0 + travel - 45
    for k in range(90):
        xx = bx + k
        if x0 <= xx <= x0 + w_seg:
            a = int(200 * (1 - abs(k - 45) / 45))
            d.point([(xx, y), (xx, y + 1)], fill=(255, 255, 255, a))
    return layer


# --------------------------------------------------------------- frame ----

def render_frame(worm, orbs, particles, t, bg_cache, title_cache, subtitle_cache,
                 underline_cache, eat_flash):
    name, head_col, core_col, glow_col = palette_at(t)
    frame = bg_cache.copy()

    # ---- GitHub-style contribution grid ----
    grid_layer = draw_contribution_grid_layer(worm, head_col, t)
    frame = Image.alpha_composite(frame, grid_layer)

    # ---- worm trail (fading history path = motion blur field) ----
    trail_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    td = ImageDraw.Draw(trail_layer)
    hist = worm.trail[-120:]
    if len(hist) > 2:
        for i in range(1, len(hist)):
            x1, y1 = hist[i - 1]
            x2, y2 = hist[i]
            f = i / len(hist)
            a = int(26 * f)
            td.line([x1, y1, x2, y2], fill=lerp_color(core_col, (255, 255, 255), 0.25) + (a,),
                    width=2)
    frame = Image.alpha_composite(frame, trail_layer)

    electric_layer = draw_electric_layer(worm.segments(), head_col, core_col, t, eat_flash)
    frame = Image.alpha_composite(frame, electric_layer.filter(ImageFilter.GaussianBlur(4)))
    frame = Image.alpha_composite(frame, electric_layer)

    # ---- orbs ----
    orb_layer = draw_orb_layer(orbs, t, head_col)
    frame = Image.alpha_composite(frame, orb_layer)

    # ---- particles ----
    if particles:
        part_layer = draw_particle_layer(particles)
        frame = Image.alpha_composite(frame, part_layer)

    # ---- worm with bloom ----
    segs = worm.segments()
    worm_layer = draw_worm_layer(segs, head_col, core_col, glow_col, t)
    bloom = worm_layer.filter(ImageFilter.GaussianBlur(6))
    frame = Image.alpha_composite(frame, bloom)
    frame = Image.alpha_composite(frame, worm_layer)

    # ---- title stack ----
    frame = Image.alpha_composite(frame, title_cache)
    frame = Image.alpha_composite(frame, subtitle_cache)
    frame = Image.alpha_composite(frame, underline_cache)
    return frame


# ---------------------------------------------------------------- main ----

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", action="store_true", help="also save PNG of a middle frame")
    args = ap.parse_args()

    here = os.path.dirname(os.path.abspath(__file__))
    assets = os.path.join(here, "assets")
    os.makedirs(assets, exist_ok=True)

    worm = Worm()
    particles: list[Particle] = []
    orbs: list[Orb] = []

    ORB_TARGET = 4
    EAT_DIST = 15.0

    def spawn_orb(t):
        margin = 70
        column = rng.randrange(1, GRID_COLUMNS - 1)
        row = rng.randrange(GRID_ROWS)
        return Orb(GRID_X + column * CELL_STEP + CELL_SIZE / 2,
                   GRID_Y + row * CELL_STEP + CELL_SIZE / 2, t)

    # pre-seed some orbs
    for _ in range(ORB_TARGET):
        orbs.append(spawn_orb(0))

    # static layers rendered once
    bg_cache = draw_background_layer(0)
    _, c_head, c_core, _ = palette_at(0)
    title_cache = draw_title_layer(c_head, 0)
    subtitle_cache = draw_subtitle_layer(c_head)
    underline_cache = draw_underline_layer(c_head, 0)

    frames = []
    dt = 1.0 / FPS
    eat_flash = []   # (x, y, age) flash rings on eat
    eaten_total = 0

    for f in range(FRAMES):
        t = f * dt

        # ensure target orb count
        alive = [o for o in orbs if o.alive]
        while len(alive) < ORB_TARGET:
            o = spawn_orb(t)
            orbs.append(o)
            alive.append(o)

        name, head_col, core_col, glow_col = palette_at(t)

        # steer toward nearest orb
        if alive:
            nearest = min(alive, key=lambda o: math.hypot(o.pos(t)[0] - worm.x,
                                                          o.pos(t)[1] - worm.y))
            nx, ny = nearest.pos(t)
            dist = math.hypot(nx - worm.x, ny - worm.y)
            worm.steer_toward(nx, ny, intensity=1.0)
        worm.wander(t)
        worm.step()

        # eat check
        for o in orbs:
            if not o.alive:
                continue
            ox, oy = o.pos(t)
            if math.hypot(ox - worm.x, oy - worm.y) < EAT_DIST:
                o.alive = False
                worm.growth += 1
                eaten_total += 1
                for _ in range(26):
                    particles.append(Particle(ox, oy, head_col))
                eat_flash.append([ox, oy, 0])

        # advance particles
        for p in particles:
            p.step()
        particles = [p for p in particles if not p.dead]

        # flash rings
        for fl in eat_flash:
            fl[2] += 1
        eat_flash = [fl for fl in eat_flash if fl[2] < 16]

        # --- render ---
        title_cache = draw_title_layer(head_col, t)
        subtitle_cache = draw_subtitle_layer(head_col)
        underline_cache = draw_underline_layer(head_col, t)
        frame = render_frame(worm, orbs, particles, t, bg_cache, title_cache,
                             subtitle_cache, underline_cache, eat_flash)

        frames.append(frame.convert("RGB"))

    # ---------------- encode GIF ----------------
    out_path = os.path.join(assets, "zedhellking-contribution-grid.gif")
    print(f"quantizing {len(frames)} frames ...")
    quanted = []
    for i, fr in enumerate(frames):
        q = fr.quantize(colors=MAX_PALETTE_COLORS, method=Image.MEDIANCUT,
                        dither=Image.FLOYDSTEINBERG)
        quanted.append(q)
        if i % 50 == 0:
            print(f"  quantized {i}/{len(frames)}")

    print("saving GIF ...")
    quanted[0].save(
        out_path,
        save_all=True,
        append_images=quanted[1:],
        duration=GIF_DURATION_MS,
        loop=0,
        optimize=False,
        disposal=2,
    )
    size_kb = os.path.getsize(out_path) / 1024
    print(f"wrote {out_path}  ({size_kb:.0f} KB, {len(frames)} frames @ {FPS} fps)")

    if args.preview:
        png_path = os.path.join(assets, "preview.png")
        frames[len(frames) // 2].save(png_path)
        print(f"wrote {png_path}")

    print("palette cycle check: t=0 color", palette_at(0)[1], " t=end color",
          palette_at(DURATION_SECONDS)[1])
    print(f"orb consumption check: {eaten_total} orbs consumed")


if __name__ == "__main__":
    main()
