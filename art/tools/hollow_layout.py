"""Layout of "The Hollow", the first immersive 3D cavern of Echo Caves.

All coordinates are Blender world space in metres: X east, Y north, Z up.
(The game is Y-up; the exporters convert: game = (x, z, -y).)

The cave is described as *air*: caverns (noisy ellipsoids) and tunnels
(chains of spheres swept along a path, radius per point).  build_cave.py
turns this into a signed distance field, a mesh and a collision grid.
"""

BOUNDS_MIN = (-12.0, -88.0, -42.0)
BOUNDS_MAX = (182.0, 54.0, 92.0)

# name: (centre, radii, floor_z or None, noise amplitude)
CAVERNS = {
    "roost":        ((0, 0, 2),        (5.5, 4.8, 4.2),  -0.8, 0.6),
    "great_hollow": ((95, 0, -1),      (46, 35, 23),     -15.5, 2.4),
    "pool_basin":   ((92, 21, -16),    (15, 10, 4.5),    None, 0.8),
    "falls_alcove": ((92, 38.5, -12),  (4.6, 3.6, 3.4),  -14.6, 0.5),
    "geode":        ((29, -7.5, -14),  (3.8, 3.2, 2.8),  -15.8, 0.35),
    "mural_room":   ((43, 0, 12.5),    (5.5, 4.4, 3.4),  10.0, 0.4),
    "fungal_garden":((60, -63, -23),   (20, 16, 11),     -31.0, 1.6),
    "crystal_crown":((128, 17, 72),    (9.5, 8.5, 6.5),  67.0, 0.8),
    "moon_landing": ((161, -5, 8),     (6, 5.5, 5),      4.0, 0.7),
}

# Tunnels: list of (x, y, z, radius)
TUNNELS = {
    # winding entry passage, with a tight squeeze in the middle
    "passage": [(2.5, 0, 1.2, 2.6), (8, 2.5, 0.6, 2.5), (14, 3.2, 0.0, 2.2),
                (19, 0.0, -1.0, 1.75), (24, -3.0, -2.0, 1.9), (29, -4.0, -2.4, 2.5),
                (35, -1.0, -3.0, 3.1), (41, 2.5, -3.6, 3.5), (47, 3.5, -4.0, 4.3),
                (53, 2.0, -4.5, 6.0)],
    # look down: a hole in the passage floor drops to a geode
    "geode_drop": [(24.5, -3.2, -3.0, 1.25), (24.8, -4.2, -7.5, 1.3),
                   (26.5, -5.8, -11.5, 1.6), (28.5, -7.0, -13.5, 2.2)],
    # look up: a chimney in the passage ceiling to the mural room
    "mural_chimney": [(40, 2.2, -1.0, 1.5), (40.6, 1.6, 4.0, 1.45),
                      (41.6, 0.8, 8.0, 1.6), (43, 0.2, 11.5, 2.4)],
    # the waterfall's source, high in the north wall
    "falls_source": [(91.8, 26, 11.5, 3.0), (92, 31, 13.5, 2.8), (92.5, 37, 15.0, 2.4), (93, 45, 17.0, 2.0)],
    # the gap behind the falling water into the alcove
    "falls_gap": [(92, 30.5, -13.0, 2.3), (92, 35.5, -12.5, 2.4)],
    # a crack in the ceiling of the Great Hollow: a moonbeam and a secret
    "moon_crack": [(79, -9, 20, 1.6), (78, -10, 28, 1.25), (77, -10.5, 36, 1.1),
                   (77.5, -10.0, 41, 1.6)],
    # down into the fungal garden
    "fungal_slope": [(72, -26, -12.5, 3.6), (69, -36, -17, 3.5), (66, -45, -21, 3.8),
                     (63, -52, -23, 5.0)],
    # a second, narrow way from the garden back up (a loop, for curiosity)
    "root_crawl": [(46, -56, -24, 1.7), (40, -44, -20, 1.6), (40, -32, -15, 1.7),
                   (46, -20, -13.5, 1.8), (54, -14, -12.5, 2.5)],
    # the Chimney: a deep vertical shaft up to the Crystal Crown
    "chimney": [(127, 14, 6, 4.4), (129, 15.5, 20, 3.9), (130.5, 17, 34, 3.5),
                (127.5, 18.5, 48, 3.3), (128, 17, 60, 3.0), (128, 17, 67, 3.4)],
    # Moon Gate: from behind the monument, up and out to the night sky
    "moon_gate": [(134, -10, -9.0, 3.0), (142, -9, -6.5, 3.0), (151, -7, -2, 3.2),
                  (158, -5.5, 4.0, 3.6), (164, -4, 14, 3.5), (167, -3, 30, 3.5),
                  (168, -3, 50, 3.8), (168, -3, 70, 4.4), (168, -3, 96, 6.0)],
}

# Solid additions (subtracted from the air): (centre, half size, rounding)
SOLID_BOXES = {
    # the raised ruin terrace on the east side of the Great Hollow
    "ruin_terrace": ((124, -12, -14.5), (12, 14, 4.0), 2.5),
}

# Gameplay markers (Blender coordinates)
MARKERS = {
    "spawn":        (0.0, 0.0, 4.6),
    "glyph_falls":  (92.0, 39.5, -13.2),   # behind the waterfall
    "glyph_garden": (52.0, -72.5, -29.0),  # deep in the fungal garden
    "glyph_crown":  (133.8, 18.5, 69.6),   # top of the Chimney, behind a crystal veil
    "monument":     (124.0, -12.0, -10.5),
    "moon_gate":    (135.0, -10.0, -9.0),
    "exit":         (168.0, -3.0, 84.0),
    "veil":         (128.0, 17.0, 64.5),
    "lurker_den":   (64.0, -60.0, -14.5),
    "waterfall_top":(92.0, 31.5, 13.0),
    "waterfall_bottom": (92.0, 29.5, -15.5),
    "pool":         (92.0, 21.0, -15.6),
}

# Starseeds: hidden collectibles that reward looking up, down and around.
STARSEEDS = [
    (29.5, -7.8, -14.6),    # geode under the passage floor
    (44.5, -0.5, 12.0),     # mural room above the passage
    (77.5, -10.0, 40.0),    # top of the moon crack
    (93.0, 43.5, 16.6),     # inside the waterfall source tunnel
    (40.5, -32.0, -15.5),   # root crawl
    (73.0, -73.0, -29.5),   # behind the biggest mushroom
    (124.0, 16.0, 75.5),    # the Crystal Crown ceiling
    (156.0, -6.5, 0.5),     # a nook on the way out
]

# Discoveries (named places, logged in the journal the first time Moka enters)
DISCOVERIES = [
    ("The Roost", (0, 0, 2), 7, "Where Moka woke. The colony is gone. Only the echo answers."),
    ("The Squeeze", (19, 0, -1), 4, "Wings in, ears back. Something old scratched marks here."),
    ("The Great Hollow", (95, 0, -2), 30, "So big that a squeak takes its time to come home."),
    ("Weeping Falls", (92, 27, -10), 9, "Water out of the dark, into the dark."),
    ("Behind the Falls", (92, 38.5, -12), 4.5, "A dry room behind the water, a stone that hums."),
    ("The Geode", (29, -7.5, -14), 4, "Look down, and the floor opens like a seed."),
    ("Painted Roost", (43, 0, 12.5), 5, "Bats, painted in pale clay. Hundreds of them. Very old."),
    ("Moonlit Crack", (77.5, -10, 36), 3, "A thread of moonlight. The world is still up there."),
    ("Glowcap Garden", (60, -63, -23), 17, "Mushrooms taller than owls, breathing light. Something sleeps here."),
    ("The Root Crawl", (42, -38, -17), 4, "Roots of a tree that must be enormous, far above."),
    ("The Old Song", (124, -12, -9), 10, "The singers built this for sound, not for eyes."),
    ("The Chimney", (129, 16, 34), 6, "Up, and up. Look down, if you dare."),
    ("Crystal Crown", (128, 17, 72), 9, "Every crystal sings back a different note."),
]

# Side view guide: the main route, used by the side-scrolling camera.
GUIDE = [(-4, 0, 2), (2.5, 0, 1.2), (14, 3, 0), (24, -3, -2), (35, -1, -3),
         (47, 3.5, -4), (60, 2, -6), (80, 0, -8), (100, -2, -8), (114, -8, -6),
         (124, -11, -7), (134, -10, -8), (151, -7, -2), (164, -4, 14),
         (168, -3, 50), (168, -3, 90)]
