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
    "moon_crack": [(79, -9, 20, 1.9), (78, -10, 28, 1.7), (77, -10.5, 36, 1.65),
                   (77.5, -10.0, 41, 1.9)],
    # down into the fungal garden
    "fungal_slope": [(72, -26, -12.5, 3.6), (69, -36, -17, 3.5), (66, -45, -21, 3.8),
                     (63, -52, -23, 5.0)],
    # a second, narrow way from the garden back up (a loop, for curiosity)
    "root_crawl": [(46, -56, -24, 2.0), (40, -44, -20, 1.9), (40, -32, -15, 1.9),
                   (46, -20, -13.5, 2.0), (54, -14, -12.5, 2.5)],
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

SOLID_BOXES.update({
    # stacked shelves either side of the falls: the stage the skylight plays on
    "ledge_w1": ((79, 28, -13.0), (6.5, 6.5, 2.0), 0.9), "ledge_w2": ((76.5, 30, -7.2), (6.0, 5.5, 1.3), 0.7),
    "ledge_w3": ((75, 31.5, -0.6), (5.0, 4.5, 1.1), 0.6),
    "ledge_e1": ((105, 28, -12.6), (6.0, 6.5, 2.2), 0.9), "ledge_e2": ((108, 29, -5.6), (6.5, 5.5, 1.4), 0.7),
    "ledge_e3": ((110, 29.5, 1.8), (5.0, 4.5, 1.1), 0.6),
    "step_1": ((84, 9, -15.4), (3.6, 2.6, 1.0), 0.5), "step_2": ((101, 8, -15.2), (4.2, 2.4, 1.2), 0.5),
})

# The skylight: a wide well in the roof above the falls (air, swept spheres)
SKYLIGHT = [(91, 13, 12, 7.0), (91, 15, 20, 7.4), (90, 17, 30, 8.6), (90, 18, 38, 10.0)]

# Natural arches (solid, swept spheres): they frame the view the way a painter would
ARCHES = {
    "threshold": [(64, -19, -18, 4.2), (65, -14.5, -5, 3.0), (66.5, -8, 6, 2.5), (67, 1, 10, 2.3),
                  (66.5, 10, 6.5, 2.6), (65, 16, -4, 3.2), (64, 20, -18, 4.4)],
    "bridge":    [(103, -34, -4, 3.6), (106, -24, 4.5, 2.6), (109, -12, 9, 2.1), (112, 1, 9.5, 2.0),
                  (115, 13, 5.5, 2.5), (117, 24, -5, 3.8)],
}

# How boldly the rock is chiselled: (centre, radii, strength).  Tunnels stay gentle.
CHISEL = [((95, 0, 0), (54, 44, 34), 1.0), ((91, 16, 28), (16, 16, 20), 0.9), ((60, -63, -23), (27, 23, 17), 0.7),
          ((128, 17, 72), (14, 13, 11), 0.5), ((20, 0, -1), (10, 7, 6), 0.3)]

# Painter's lights, baked into the rock with Cycles: (kind, position, aim, colour, watts, size)
LIGHTS = [
    ("SPOT",  (82, 23, 39), (100, 5, -15), (1.0, 0.80, 0.52), 90000, 0.62),     # the shaft of old moonlight
    ("AREA",  (90, 18, 37), (91, 14, 0), (0.62, 0.86, 1.0), 19800, 14),          # open sky above the well
    ("POINT", (117, -10, -6), None, (1.0, 0.46, 0.16), 3600, 0.8),               # lanterns at the ruins
    ("POINT", (131, -14, -7), None, (1.0, 0.42, 0.15), 2000, 0.6),
    ("POINT", (92, 36, -11.5), None, (0.25, 0.85, 0.9), 1040, 0.6),              # behind the falls
    ("POINT", (78, -10, 30), None, (0.55, 0.72, 1.0), 1040, 0.4),                # moon crack
    ("AREA",  (62, -60, -12), (60, -64, -31), (0.80, 0.86, 0.42), 6000, 7),     # garden: leaf light
    ("POINT", (47, -70, -26), None, (0.16, 0.60, 0.62), 1280, 1.5),
    ("POINT", (128, 17, 74), None, (0.66, 0.56, 1.0), 620, 1.0),                # crown
    ("POINT", (127, 14, 22), None, (0.30, 0.45, 0.85), 1040, 0.8),
    ("POINT", (43, 0, 13.5), None, (1.0, 0.55, 0.26), 520, 0.6),                # painted roost
    ("POINT", (-1.5, 1.5, 3.8), None, (0.35, 0.55, 1.0), 200, 0.5),              # roost
    ("POINT", (30, -3.4, -1.0), None, (0.16, 0.62, 0.72), 180, 0.5),
    ("POINT", (133, 21, 69), None, (1.0, 0.66, 0.40), 300, 0.8),                # a warm heart beside the crown stone
    ("POINT", (48, 3, -1.5), None, (0.95, 0.66, 0.36), 360, 0.6),                # glow at the end of the passage
    ("AREA",  (168, -3, 86), (168, -3, 0), (0.62, 0.74, 1.0), 19800, 9),         # the way out
    # fill: soft pools that turn the big forms, warm facing cool
    ("AREA",  (60, 2, 8), (72, 14, -8), (0.34, 0.58, 0.95), 2600, 9),
    ("AREA",  (118, 6, 10), (108, -20, -8), (0.40, 0.46, 0.92), 2600, 9),
    ("AREA",  (72, -14, 8), (84, 4, -14), (0.95, 0.62, 0.40), 1800, 7),
    ("POINT", (12, 3, 1.2), None, (0.30, 0.52, 0.95), 130, 0.8),
    ("POINT", (22, -2, -0.6), None, (0.95, 0.52, 0.28), 60, 0.6),
    ("POINT", (38, 1, -2.0), None, (0.22, 0.62, 0.80), 160, 0.8),
]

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
