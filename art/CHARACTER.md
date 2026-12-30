# Moka: character design and game contract

The hero of every mode. One model, one rig, one clip library, sculpted and animated in Blender.

## Who Moka is
Small, nosy, a little too sure of themself. Moka listens before looking: the ears arrive first in every pose, the eyes second, the body last. Mischief shows as one raised lid, a lopsided smile and one small fang.

## Design
Read at gameplay distance (about 45 px tall) from three shapes: **two very big ears, one round charcoal ruff, one wide wing**.

- **Proportions:** about 2 heads tall. Head and body flow into each other through the ruff; no neck, no ball-on-ball. Head is a soft, wide heart shape: full cheeks, short muzzle, small chin.
- **Ears:** as tall as head plus body together, a soft S-curve from a broad cupped base to a rounded tip, with real thickness, a rolled rim and an inner fold. Not matching: Moka's left ear tip flops outward, the right has one small healed nick.
- **Eyes:** large, set low and wide, slightly almond, warm amber with a deep plum rim and one clean highlight. Thick upper lid that cuts the iris for attitude. They are the only strongly warm thing on the body, so the face is always the focus.
- **Muzzle:** short, small soft nose with a hint of a folded leaf, lopsided smile, two short fangs that only just show.
- **Fur:** sculpted overlapping clumps in three sizes. Big: ruff, cheek tufts, crest between the ears. Medium: chest, hips, back of the head. Small: brow, wing shoulder. The clumps follow the form and break the outline. No feather shapes, no lines of spikes.
- **Wings:** bat anatomy. Short humerus, long forearm, wrist with a hooked thumb, four long fingers that curve and taper, elbow and knuckle joints you can see. The membrane runs from fingertips to ankle, cups between fingers (about 8% billow), has a slack scalloped trailing edge, faint veins, and is lighter and warmer where light would pass through it.
- **Feet:** small, long-toed, gripping.
- **Colour (sRGB):** body plum #5B4668 to #43344F, charcoal #2B2833 on ruff, limbs, wing bones and ear backs, mask and belly dusty mauve #A48C9C, ear inner dusky rose #9A5E6C to violet #5A3F63, membrane wine #5C3A55 lit to #8B566B, eyes amber #E8A23C.
- **Light:** 5 to 7 small soft freckles along each ear rim, and one at each finger knuckle, pale teal #8FE3D2. Dim at rest, bright when Moka calls. Nothing else glows.

Avoid: spheres and cones that read as spheres and cones, ruler-straight wings, symmetrical ears, neon, a permanently open mouth, likeness to any existing character.

## Game contract
- Metres, Blender Z-up, facing -Y. Origin at the body centre in flight. Wingspan about 1.6, ear tip to toe about 0.85. In `hang` and `perch` the soles are 0.37 from the origin.
- Armature `Moka_Rig`. Deform bones keep these names: root, body, chest, head, tuft, mouth, ear1/ear2.L/R, eye/lidU/lidD.L/R, upper, fore, f2, f3a, f3b, f4a, f4b, f5a, f5b .L/.R, leg, foot .L/.R. Extra bones are welcome: ear3, thumb, ruff, membrane slack (mem1, mem2), brow.L/R, cheek.L/R, jawC. Control bones and IK stay in the .blend and are baked out.
- Budget: 14,000 triangles for LOD0 (`moka.glb`), 3,500 for LOD1 (`moka_lod1.glb`, same skeleton, same clips), at most 60 deform bones, 4 weights. Colour lives in the `Col` attribute (linear; alpha is 0); materials: fur, membrane (double sided), eye, gloss, mark (the freckles, emissive), mouth, teeth, nose. One optional 1024 texture.
- Shape keys for the bat creator: `ears_round, ears_long, ears_tufted, ears_wide, wing_scalloped, wing_tattered, wing_dragon, smile, frown, cheeks`.

## Clips (30 fps, same names as the game uses)
Loops: hover, fly_slow, fly_fast, glide, dive, brake, bank_L, bank_R, hang, perch, sleep, victory_loop, defeat_loop.
One-shots: takeoff, land, hang_grab, grab, squeak, call, bite, hit, surprise, boost, victory, defeat.
`squeak, call, bite, surprise, grab` are authored from the neutral pose because the game adds them on top of flight.

Wing mechanics: the downstroke is slower to start and leads from the shoulder, then elbow, wrist, fingertips. The upstroke folds at the wrist and elbow and slips up close to the body. Body rises on the downstroke, sinks on the upstroke. Ears lag 2 to 4 frames, ruff 2, membrane tips 3. Left and right wings are never exact mirrors: offset 1 frame and vary amplitude 4 to 8% across a loop of at least 3 beats. Every action has anticipation, a held extreme and a settle.
