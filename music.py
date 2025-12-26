import numpy as np
import sounddevice as sd
import pygame
import sys
import math


#sound
SAMPLE_RATE = 44100

frequency = 440.0
target_frequency = 440.0
phase = 0.0


last_note_time = 0.0  # last time we updated the note


tempo = 130  # BPM
note_length = 0.25 # 8th notes
NOTE_INTERVAL = 60.0 / tempo * note_length
current_midi = None    # current note



time = 0.0


def audio_callback(outdata, frames, time, status):
    global phase, frequency, target_frequency

    # Smooth frequency (prevents crackles)
    #frequency += (target_frequency - frequency) * 0.1
    frequency = target_frequency


    t = np.arange(frames, dtype=np.float32) / SAMPLE_RATE
    samples = np.sin(phase + 2 * np.pi * frequency * t)

    outdata[:, 0] = 0.3 * samples

    # Advance and wrap phase
    phase += 2 * np.pi * frequency * frames / SAMPLE_RATE
    phase %= 2 * np.pi

stream = sd.OutputStream(
    samplerate=SAMPLE_RATE,
    channels=1,
    dtype='float32',
    callback=audio_callback
)
stream.start()




# single pygame init and display already set above

pygame.init()
WIDTH, HEIGHT = 1200, 800
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Interactive Music")
font = pygame.font.SysFont(None, 24)

# -- Orbit configuration (easy to edit) --
# orbits is a dict where key 0 is the fixed root center (screen center),
# and keys 1..N are circles that orbit their parent.

# Each orbit has only: radius (pixels), speed (radians/sec)
orbits = {
    0: {"radius": 0, "speed": 0.0},
    1: {"radius": 140, "speed": 0.7},
    2: {"radius": 100, "speed": -1.3},
    3: {"radius": 30, "speed": -3},
    4: {"radius": 70, "speed": 1.8},
    5: {"radius": 45, "speed": -2.6},
    6: {"radius": 28, "speed": 3.6},
    7: {"radius": 18, "speed": -4.5},
    8: {"radius": 30, "speed": 5.2}
}

# internal angles tracked separately (not part of user-editable config)
orbit_angles = {k: 0.0 for k in orbits.keys()}

# trail: list of (x, y, timestamp_seconds)
trail = []
TRAIL_FADE = 2.0


player = {"radius": 18, "speed": 4.2, "angle": 0.0, "vis_radius": 8, "color": (255, 255, 255)}

clock = pygame.time.Clock()
running = True

def compute_orbits(dt):
    """Compute centers for each orbit key based on parent centers.
    Returns dict centers[key] = (x,y)
    """
    keys = sorted(orbits.keys())
    centers = {}

    centers[keys[0]] = (WIDTH / 2, HEIGHT / 2)

    for i in range(1, len(keys)):
        key = keys[i]
        parent_key = keys[i - 1]
        o = orbits[key]

        # update internal angle for this orbit (orbit_angles is separate from config)
        orbit_angles[key] += o["speed"] * dt
        angle = orbit_angles[key]
        px, py = centers[parent_key]
        cx = px + math.cos(angle) * o["radius"]
        cy = py + math.sin(angle) * o["radius"]
        centers[key] = (cx, cy)

    return centers

while running:
    dt = clock.tick(60) / 1000.0
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

    screen.fill((0, 0, 0))


    centers = compute_orbits(dt)


    keys = sorted(orbits.keys())
    for i in range(1, len(keys)):
        key = keys[i]
        parent_key = keys[i - 1]
        o = orbits[key]
        px, py = centers[parent_key]
        cx, cy = centers[key]

        if o["radius"] > 0:
            pygame.draw.circle(screen, (80, 80, 80), (int(px), int(py)), int(o["radius"]), 1)
            pygame.draw.circle(screen, (80, 80, 80), (int(px), int(py)), 2, 1)


    last_key = max(orbits.keys())
    last_center = centers[last_key]
    player["angle"] += player["speed"] * dt
    player_x = last_center[0] + math.cos(player["angle"]) * player["radius"]
    player_y = last_center[1] + math.sin(player["angle"]) * player["radius"]


    # update trail with current player position (timestamp in seconds)
    now = pygame.time.get_ticks() / 1000.0
    trail.append((player_x, player_y, now))
    # discard old trail points older than TRAIL_FADE
    while trail and trail[0][2] < now - TRAIL_FADE:
        trail.pop(0)

    # render trail on an alpha surface so we can fade segments
    if len(trail) >= 2:
        trail_surf = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        for i in range(1, len(trail)):
            x0, y0, t0 = trail[i - 1]
            x1, y1, t1 = trail[i]
            age = now - t1
            alpha = max(0, min(255, int(255 * (1 - age / TRAIL_FADE))))
            color = (0, 120, 255, alpha)
            pygame.draw.line(trail_surf, color, (int(x0), int(y0)), (int(x1), int(y1)), 3)
        screen.blit(trail_surf, (0, 0))

    # draw player as a filled circle
    pygame.draw.circle(screen, player["color"], (int(player_x), int(player_y)), player["vis_radius"]) 


    pygame.draw.rect(screen, (255, 255, 255), (0, 0, WIDTH, HEIGHT), 1)


        # --- inside main loop ---
    dist = math.hypot(player_x - (WIDTH / 2), player_y - (HEIGHT / 2))
    dist *= 2
    dist += 100
    freq_raw = max(20.0, min(2000.0, dist))

    midi = 69 + 12 * math.log2(freq_raw / 440.0)
    midi_round = int(round(midi))
    note_freq = 440.0 * (2.0 ** ((midi_round - 69) / 12.0))

    # update note only every NOTE_INTERVAL seconds
    if now - last_note_time >= NOTE_INTERVAL:
        target_frequency = note_freq
        current_midi = midi_round
        last_note_time = now

    # note name (C C# D ...), MIDI octave
    names = ['C','C#','D','D#','E','F','F#','G','G#','A','A#','B']
    note_name = names[midi_round % 12] + str((midi_round // 12) - 1)

    # draw frequency and closest note in top-left
    text_s = f"{note_freq:.1f} Hz  {note_name}"
    text_surf = font.render(text_s, True, (255, 255, 255))
    screen.blit(text_surf, (8, 8))



    pygame.display.flip()

stream.stop()
stream.close()
pygame.quit()
sys.exit()
