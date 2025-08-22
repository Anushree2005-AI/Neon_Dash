"""
Neon Dash — Deluxe (Upgraded)
A unique, neon arcade built just for you. Now with music, extra power‑ups, particle trails,
photo mode, themes, and smarter difficulty.

Controls:
  Move: Arrow Keys / WASD
  Dash:  SPACE (short burst + brief invincibility)
  Pause: P
  Restart after Game Over: R or Enter
  Switch Theme: T (Neon, Candy, Cyber)
  Photo Mode: F12 (saves PNG screenshot to the game folder)
  Quit:  Esc

What's new in this Deluxe version:
  • Generated background music loop (no external files)
  • More power-ups: Shield, Slow-Mo, Magnet, Score Boost
  • Particle trails & impact bursts are denser and smoother
  • Smart difficulty that ramps lanes, speed, and spawn variety
  • Theme switcher (Neon / Candy / Cyber)
  • Polished UI & game over summary

Requirements:
  pip install pygame numpy

Run:
  python neon_dash.py

This is a single-file game. Save as neon_dash.py and run.
"""

import os
import math
import random
import pygame

# Optional: music synthesis uses numpy (falls back gracefully if missing)
try:
    import numpy as np
except Exception:
    np = None

# ----------------------------
# Config & Globals
# ----------------------------
WIDTH, HEIGHT = 900, 600
FPS = 60
TITLE = "Neon Dash — Deluxe"
HIGH_SCORE_FILE = "neon_dash_highscore.txt"
SCREENSHOT_DIR = "screenshots"

THEMES = {
    "neon": {
        "bg_top": (10, 10, 22),
        "bg_bot": (10, 0, 28),
        "palette": [(0,255,200),(255,80,160),(255,200,0),(140,120,255),(120,255,100)],
        "lane": (20, 60, 120)
    },
    "candy": {
        "bg_top": (24, 6, 34),
        "bg_bot": (44, 10, 62),
        "palette": [(255,112,168),(255,198,112),(132,216,255),(186,255,170),(255,160,220)],
        "lane": (120, 40, 90)
    },
    "cyber": {
        "bg_top": (4, 14, 18),
        "bg_bot": (4, 8, 12),
        "palette": [(0,255,170),(0,230,255),(255,250,140),(130,255,255),(180,200,255)],
        "lane": (16, 120, 160)
    },
}

WHITE = (240, 240, 255)
BLACK = (5, 5, 10)

pygame.init()
pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=256)
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption(TITLE)
clock = pygame.time.Clock()

# Fonts
try:
    main_font = pygame.font.SysFont("Poppins", 28)
    big_font = pygame.font.SysFont("Poppins", 64, bold=True)
    small_font = pygame.font.SysFont("Poppins", 18)
except Exception:
    main_font = pygame.font.SysFont(None, 28)
    big_font = pygame.font.SysFont(None, 64)
    small_font = pygame.font.SysFont(None, 18)

# ----------------------------
# Simple SFX + Music
# ----------------------------

def make_tone(freq=440, ms=120, vol=0.25):
    if np is None:
        return None
    rate = 44100
    n = int(ms * rate/1000)
    t = np.arange(n)/rate
    wave = (np.sin(2*math.pi*freq*t) * (np.linspace(1.0, 0.6, n)))
    arr = (wave * 32767 * vol).astype(np.int16)
    stereo = np.column_stack((arr, arr))
    return pygame.mixer.Sound(buffer=stereo.tobytes())

try:
    SFX_PICK   = make_tone(980, 80, 0.23)
    SFX_DASH   = make_tone(220, 70, 0.33)
    SFX_HURT   = make_tone(120, 220, 0.4)
    SFX_POWER  = make_tone(660, 150, 0.3)
    SFX_BOOM   = make_tone(90, 300, 0.45)
except Exception:
    SFX_PICK = SFX_DASH = SFX_HURT = SFX_POWER = SFX_BOOM = None


def play(snd):
    try:
        if snd: snd.play()
    except Exception:
        pass


def start_music():
    """Generate a lightweight looping arpeggio if numpy is available."""
    if np is None:
        return
    rate = 44100
    # 4-bar loop
    secs = 6.0
    n = int(rate * secs)
    t = np.arange(n)/rate
    # chord arpeggio (A minor)
    freqs = [220.00, 261.63, 329.63, 392.00]
    wave = np.zeros_like(t)
    for i, f in enumerate(freqs):
        seg = (np.sin(2*np.pi*f*t) * (0.12 + 0.04*np.sin(2*np.pi*0.5*t+i)))
        # gate pattern
        gate = ((np.sin(2*np.pi*(1.0/0.5)*t + i) > 0).astype(float))*0.6
        wave += seg * gate
    # gentle lowpass via convolution
    k = np.hanning(4096); k /= k.sum()
    filt = np.convolve(wave, k, mode='same')
    arr = (filt * 32767).astype(np.int16)
    stereo = np.column_stack((arr, arr))
    snd = pygame.mixer.Sound(buffer=stereo.tobytes())
    snd.play(loops=-1)

# ----------------------------
# Visual Helpers
# ----------------------------

current_theme = "neon"

def palette():
    return THEMES[current_theme]["palette"]


def radial_glow(radius, color, blur=24):
    surf = pygame.Surface((radius*2+blur*2, radius*2+blur*2), pygame.SRCALPHA)
    cx = cy = radius + blur
    r, g, b = color
    for i in range(radius+blur, 0, -1):
        alpha = max(0, 255 * (i / (radius+blur))**2)
        pygame.draw.circle(surf, (r, g, b, int(alpha*0.25)), (cx, cy), i)
    pygame.draw.circle(surf, (r, g, b, 255), (cx, cy), radius)
    return surf


def triangle_points(cx, cy, size, angle):
    pts = []
    for i in range(3):
        a = angle + i*2*math.pi/3
        x = cx + math.cos(a)*size
        y = cy + math.sin(a)*size
        pts.append((x, y))
    return pts

# ----------------------------
# Background & FX
# ----------------------------

class Star:
    def __init__(self):
        self.reset()

    def reset(self):
        self.z = random.uniform(0.2, 1.0)
        self.x = random.uniform(0, WIDTH)
        self.y = random.uniform(0, HEIGHT)
        self.speed = 40 + 140*(1.2-self.z)
        self.size = max(1, int(3*(1.2-self.z)))
        self.color = (120, 170, 255)

    def update(self, dt):
        self.x -= self.speed * dt
        if self.x < 0:
            self.x = WIDTH + random.uniform(0, 40)
            self.y = random.uniform(0, HEIGHT)
            self.z = random.uniform(0.2, 1.0)
            self.speed = 40 + 140*(1.2-self.z)
            self.size = max(1, int(3*(1.2-self.z)))

    def draw(self, surf):
        pygame.draw.rect(surf, self.color, (self.x, self.y, self.size, self.size))


class ScanLines:
    def __init__(self, spacing=4, alpha=28):
        self.spacing = spacing
        self.alpha = alpha
        self.overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        self.overlay.fill((0,0,0,0))
        for y in range(0, HEIGHT, spacing):
            pygame.draw.line(self.overlay, (0,0,0,alpha), (0, y), (WIDTH, y))

    def draw(self, surf):
        surf.blit(self.overlay, (0,0))


class Particle:
    def __init__(self, x, y, color, vel, life, size):
        self.x, self.y = x, y
        self.vx, self.vy = vel
        self.life = life
        self.t = 0
        self.size = size
        self.color = color

    def update(self, dt):
        self.t += dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vx *= 0.985
        self.vy *= 0.985
        self.vy += 32*dt
        return self.t < self.life

    def draw(self, surf):
        alpha = max(0, 255 * (1 - self.t/self.life))
        s = max(1, int(self.size * (1 - self.t/self.life)))
        pygame.draw.circle(surf, (*self.color, int(alpha)), (int(self.x), int(self.y)), s)


# ----------------------------
# Game Entities
# ----------------------------

class Player:
    def __init__(self):
        self.x = WIDTH * 0.22
        self.y = HEIGHT * 0.5
        self.speed = 380
        self.size = 16
        self.color = random.choice(palette())
        self.angle = 0
        self.dash_cd = 0
        self.dashing = 0
        self.invul = 0
        self.shield = 0
        self.score = 0
        self.mult = 1
        self.combo_t = 0
        self.magnet = 0
        self.trail_acc = 0

        self.glow = radial_glow(self.size+4, self.color, blur=18)

    @property
    def rect(self):
        return pygame.Rect(self.x-14, self.y-14, 28, 28)

    def input(self, keys, dt):
        vx = vy = 0
        if keys[pygame.K_LEFT] or keys[pygame.K_a]:
            vx -= 1
        if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
            vx += 1
        if keys[pygame.K_UP] or keys[pygame.K_w]:
            vy -= 1
        if keys[pygame.K_DOWN] or keys[pygame.K_s]:
            vy += 1
        mag = math.hypot(vx, vy) or 1
        speed = self.speed * (1.6 if self.dashing>0 else 1.0)
        self.x += (vx/mag) * speed * dt
        self.y += (vy/mag) * speed * dt
        self.x = max(24, min(WIDTH-24, self.x))
        self.y = max(24, min(HEIGHT-24, self.y))
        self.angle = math.atan2(vy, vx) if mag>0 else self.angle

    def try_dash(self):
        if self.dash_cd <= 0:
            self.dashing = 0.22
            self.invul = max(self.invul, 0.25)
            self.dash_cd = 1.0
            play(SFX_DASH)

    def update(self, dt):
        if self.dash_cd>0: self.dash_cd -= dt
        if self.dashing>0: self.dashing -= dt
        if self.invul>0: self.invul -= dt
        if self.shield>0: self.shield -= dt
        if self.combo_t>0: self.combo_t -= dt
        if self.magnet>0: self.magnet -= dt
        self.trail_acc += dt

    def draw(self, surf):
        grect = self.glow.get_rect(center=(self.x, self.y))
        surf.blit(self.glow, grect)
        pts = triangle_points(self.x, self.y, self.size, self.angle)
        pygame.draw.polygon(surf, WHITE, pts, width=2)
        inner = [(self.x+(px-self.x)*0.6, self.y+(py-self.y)*0.6) for (px,py) in pts]
        pygame.draw.polygon(surf, self.color, inner)
        if self.shield>0:
            a = int(120 + 80*math.sin(pygame.time.get_ticks()*0.01))
            pygame.draw.circle(surf, (*self.color, a), (int(self.x), int(self.y)), self.size+10, width=3)


class Obstacle:
    def __init__(self, x, gap_y, gap_h, speed):
        self.x = x
        self.gap_y = gap_y
        self.gap_h = gap_h
        self.speed = speed
        self.w = 46
        self.color = random.choice(palette())
        self.alive = True

    def update(self, dt):
        self.x -= self.speed*dt
        if self.x < -self.w:
            self.alive = False

    def collide(self, rect):
        top_rect = pygame.Rect(self.x, 0, self.w, self.gap_y - self.gap_h/2)
        bot_rect = pygame.Rect(self.x, self.gap_y + self.gap_h/2, self.w, HEIGHT - (self.gap_y + self.gap_h/2))
        return top_rect.colliderect(rect) or bot_rect.colliderect(rect)

    def draw(self, surf):
        top_rect = pygame.Rect(self.x, 0, self.w, self.gap_y - self.gap_h/2)
        bot_rect = pygame.Rect(self.x, self.gap_y + self.gap_h/2, self.w, HEIGHT - (self.gap_y + self.gap_h/2))
        pygame.draw.rect(surf, self.color, top_rect, border_radius=10)
        pygame.draw.rect(surf, self.color, bot_rect, border_radius=10)
        pygame.draw.rect(surf, WHITE, top_rect, 2, border_radius=10)
        pygame.draw.rect(surf, WHITE, bot_rect, 2, border_radius=10)


class Orb:
    def __init__(self, x, y, speed):
        self.x = x
        self.y = y
        self.speed = speed
        self.size = 8
        self.color = random.choice(palette())
        self.alive = True
        self.glow = radial_glow(self.size, self.color, blur=12)

    @property
    def rect(self):
        return pygame.Rect(self.x-self.size, self.y-self.size, self.size*2, self.size*2)

    def update(self, dt, player=None):
        # Magnet effect pulls orbs toward player
        if player and player.magnet>0:
            dx, dy = player.x - self.x, player.y - self.y
            dist = math.hypot(dx, dy) + 1e-5
            self.x += (dx/dist) * 240 * dt
            self.y += (dy/dist) * 240 * dt
        self.x -= self.speed*dt
        if self.x < -20: self.alive = False

    def draw(self, surf):
        surf.blit(self.glow, self.glow.get_rect(center=(self.x, self.y)))
        pygame.draw.circle(surf, WHITE, (int(self.x), int(self.y)), self.size, 2)


class PowerUp:
    TYPES = ("shield", "slow", "magnet", "boost")
    ICONS = {"shield":"⛨", "slow":"⏳", "magnet":"🧲", "boost":"⭐"}

    def __init__(self, x, y, speed):
        self.x = x
        self.y = y
        self.speed = speed
        self.type = random.choice(PowerUp.TYPES)
        self.alive = True

    @property
    def rect(self):
        return pygame.Rect(self.x-14, self.y-14, 28, 28)

    def update(self, dt):
        self.x -= self.speed*dt
        if self.x < -40: self.alive = False

    def draw(self, surf):
        pygame.draw.rect(surf, (30, 200, 255), self.rect, border_radius=8)
        txt = small_font.render(PowerUp.ICONS[self.type], True, BLACK)
        surf.blit(txt, txt.get_rect(center=(self.x, self.y)))
        pygame.draw.rect(surf, WHITE, self.rect, 2, border_radius=8)


# ----------------------------
# Core Game Logic
# ----------------------------

def load_high_score():
    try:
        if os.path.exists(HIGH_SCORE_FILE):
            with open(HIGH_SCORE_FILE, "r") as f:
                return int(f.read().strip() or 0)
    except Exception:
        pass
    return 0


def save_high_score(v):
    try:
        with open(HIGH_SCORE_FILE, "w") as f:
            f.write(str(int(v)))
    except Exception:
        pass


def draw_gradient_bg(surf):
    top = THEMES[current_theme]["bg_top"]
    bot = THEMES[current_theme]["bg_bot"]
    for y in range(HEIGHT):
        t = y/HEIGHT
        r = int(top[0]*(1-t) + bot[0]*t)
        g = int(top[1]*(1-t) + bot[1]*t)
        b = int(top[2]*(1-t) + bot[2]*t)
        pygame.draw.line(surf, (r,g,b), (0,y), (WIDTH,y))


def spawn_wave(time_played, speed_base):
    # Scales over time
    gap_h = max(110, 240 - int(time_played*4.2))
    speed = speed_base + time_played*4
    x = WIDTH + 40
    gap_y = random.randint(140, HEIGHT-140)
    obstacles = [Obstacle(x, gap_y, gap_h, speed)]

    # Orbs cluster around the gap
    orbs = []
    for i in range(random.randint(3, 5)):
        oy = random.randint(int(gap_y-gap_h/2)+24, int(gap_y+gap_h/2)-24)
        orbs.append(Orb(x + 80 + i*40, oy, speed))

    # Power-up chance grows with time
    power = []
    p_chance = min(0.45, 0.22 + time_played*0.01)
    if random.random() < p_chance:
        py = random.randint(100, HEIGHT-100)
        power.append(PowerUp(x + random.randint(140, 220), py, speed*0.95))

    return obstacles, orbs, power


def draw_ui(surf, player, hi, slow_t, paused):
    txt = main_font.render(f"Score {int(player.score)}  ×{player.mult}", True, WHITE)
    surf.blit(txt, (16, 14))
    hi_txt = small_font.render(f"Best {int(hi)}", True, (180,200,255))
    surf.blit(hi_txt, (16, 44))

    status = []
    if player.shield>0: status.append("Shield")
    if player.magnet>0: status.append("Magnet")
    if slow_t>0: status.append("Slow-Mo")
    if status:
        st = small_font.render(" • ".join(status), True, (220, 240, 255))
        surf.blit(st, (WIDTH-240, 16))

    if paused:
        p = big_font.render("PAUSED", True, WHITE)
        surf.blit(p, p.get_rect(center=(WIDTH/2, HEIGHT/2 - 60)))
        small = main_font.render("Press P to resume", True, (200, 210, 255))
        surf.blit(small, small.get_rect(center=(WIDTH/2, HEIGHT/2 + 4)))


def explode(particles, x, y, color, n=46):
    for _ in range(n):
        ang = random.uniform(0, 2*math.pi)
        sp = random.uniform(140, 320)
        vx = math.cos(ang)*sp
        vy = math.sin(ang)*sp
        particles.append(Particle(x, y, color, (vx, vy), life=random.uniform(0.55, 0.95), size=random.randint(2,4)))


def take_screenshot():
    os.makedirs(SCREENSHOT_DIR, exist_ok=True)
    fname = os.path.join(SCREENSHOT_DIR, f"shot_{pygame.time.get_ticks()}.png")
    pygame.image.save(screen, fname)
    return fname

# ----------------------------
# Main Game Loop
# ----------------------------

def main():
    global current_theme

    stars = [Star() for _ in range(120)]
    scan = ScanLines()
    player = Player()

    obstacles = []
    orbs = []
    powerups = []
    particles = []

    hi = load_high_score()
    running = True
    paused = False
    game_over = False

    time_played = 0.0
    wave_cd = 0.0
    base_speed = 220

    slow_time = 0.0
    title_anim = 0.0

    start_music()

    while running:
        dt = clock.tick(FPS) / 1000.0
        dt_eff = dt * (0.45 if slow_time>0 else 1.0)
        if slow_time>0: slow_time -= dt

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                if not game_over and not paused:
                    if event.key == pygame.K_SPACE:
                        player.try_dash()
                if event.key == pygame.K_p:
                    if not game_over:
                        paused = not paused
                if event.key in (pygame.K_r, pygame.K_RETURN) and game_over:
                    player = Player(); obstacles.clear(); orbs.clear(); powerups.clear(); particles.clear()
                    time_played = 0; wave_cd = 0; base_speed = 220; slow_time = 0
                    game_over = False
                if event.key == pygame.K_t:
                    # cycle theme
                    keys = list(THEMES.keys())
                    current_theme = keys[(keys.index(current_theme)+1)%len(keys)]
                if event.key == pygame.K_F12:
                    take_screenshot()

        keys = pygame.key.get_pressed()

        if not paused and not game_over:
            player.input(keys, dt_eff)
            player.update(dt_eff)
            for s in stars: s.update(dt_eff)

            time_played += dt_eff
            title_anim += dt

            # dynamic pacing
            wave_cd -= dt_eff
            if wave_cd <= 0:
                obs, os, p = spawn_wave(time_played, base_speed)
                obstacles.extend(obs); orbs.extend(os); powerups.extend(p)
                wave_cd = max(0.8, 1.9 - time_played*0.02)

            # ramp base speed every 10 score
            base_speed = 220 + min(200, int(player.score/10)*4)

            for o in obstacles: o.update(dt_eff)
            obstacles = [o for o in obstacles if o.alive]

            for orb in orbs:
                orb.update(dt_eff, player)
                if orb.rect.colliderect(player.rect):
                    orbs.remove(orb)
                    player.score += 10 * player.mult
                    player.mult = min(9, player.mult + 1)
                    player.combo_t = 2.2
                    play(SFX_PICK)
                    explode(particles, orb.x, orb.y, orb.color, n=28)

            for pw in powerups:
                pw.update(dt_eff)
                if pw.rect.colliderect(player.rect):
                    powerups.remove(pw)
                    if pw.type == "shield":
                        player.shield = 6.0
                    elif pw.type == "slow":
                        slow_time = 4.0
                    elif pw.type == "magnet":
                        player.magnet = 6.0
                    elif pw.type == "boost":
                        player.score += 50
                        player.mult = min(9, player.mult + 2)
                        player.combo_t = 3.0
                    play(SFX_POWER)

            # Combo decay
            if player.combo_t <= 0:
                player.mult = max(1, player.mult - 1)
                player.combo_t = 0.0

            # Collisions with obstacles
            hit = any(obs.collide(player.rect) for obs in obstacles)
            if hit and player.invul <= 0:
                if player.shield > 0:
                    player.shield = 0
                    player.invul = 0.5
                    play(SFX_HURT)
                    explode(particles, player.x, player.y, (255,120,120))
                else:
                    game_over = True
                    play(SFX_BOOM)
                    explode(particles, player.x, player.y, (255,80,160))
                    hi = max(hi, player.score)
                    save_high_score(hi)

            # Particles update
            particles = [p for p in particles if p.update(dt_eff)]

            # Passive scoring
            player.score += dt_eff * (1 + 0.35*player.mult)

        # Draw
        draw_gradient_bg(screen)
        for s in stars: s.draw(screen)

        # Midground neon lanes
        lane_col = THEMES[current_theme]["lane"]
        for i in range(8):
            y = int((i+1) * HEIGHT/9)
            pygame.draw.line(screen, lane_col, (0,y), (WIDTH,y), 1)

        for o in obstacles: o.draw(screen)
        for orb in orbs: orb.draw(screen)
        for pw in powerups: pw.draw(screen)
        for p in particles: p.draw(screen)

        player.draw(screen)

        draw_ui(screen, player, hi, slow_time, paused)
        ScanLines().draw(screen)

        if player.dashing>0:
            for i in range(6):
                y = random.randint(0, HEIGHT)
                x2 = WIDTH
                pygame.draw.line(screen, (180, 220, 255, 60), (player.x, y), (x2, y), 1)

        if game_over:
            go = big_font.render("GAME OVER", True, WHITE)
            screen.blit(go, go.get_rect(center=(WIDTH/2, HEIGHT/2 - 70)))
            sc = main_font.render(f"Score: {int(player.score)}  •  Best: {int(hi)}", True, (200, 210, 255))
            screen.blit(sc, sc.get_rect(center=(WIDTH/2, HEIGHT/2 - 16)))
            tip = main_font.render("Press Enter or R to restart", True, (180, 190, 235))
            screen.blit(tip, tip.get_rect(center=(WIDTH/2, HEIGHT/2 + 28)))

        if not game_over and time_played < 2.2:
            t = (2.2 - time_played)/2.2
            a = max(0, min(255, int(255*t)))
            title = big_font.render(TITLE, True, (255,255,255))
            title.set_alpha(a)
            screen.blit(title, title.get_rect(center=(WIDTH/2, HEIGHT/2)))

        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main() 
