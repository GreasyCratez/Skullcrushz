# Skullcrushz design notes

- Weapons: Club = Pade tanh approximation, Blade = hard clip, Hammer = triangle wavefolder (input scaled 0.7).
- 2x oversampling: 23-tap Blackman-windowed halfband for both interpolation and decimation, latency 11 samples at the base rate; the dry path is delayed by the same amount. Measured alias reduction is in tests/dsp_test.cpp.
- Meter: envelope of the pre-clip drive level, attack 50 ms, release 220 ms, mapped -18..+24 dB over the clip threshold to 0..1. Published by a screen thread into a read-only parameter.
- BENT bends are our own invention for this circuit: Rectify (full-wave blend), Chatter (random gate dropouts), Block (blocking distortion from an envelope-driven bias), Caw (delayed high-passed output fed back to the input), Finger (60 Hz hum + noise wandering under a body contact), Mud (Body shelf lower and boosted), Rails (output clip level 1.0 / 0.6 / 0.3). Sources of inspiration: circuitbenders.co.uk, general blocking-distortion and rail-sag descriptions. Own RNG; everything is gated by Bend.
- Inspired by the concept of Freakshow Industries' DICKSMASHER; no manual or measurement of the original was used.
- Skin 0.4.0 (3D PEDAL page, same route as Weepz): `tools/face_geom.py` (positions), `face_paint.py` (the flat print), `render_pedal.py` (Blender bake, checked in as `tools/chassis/pedal.png`, `anchors.json`, `tog_weapon_*.png`), `make_skin.py` (live parts and the control deck), `gc_mark.py` + `brand/` (Greasy.wtf mark), `led_glow.py`. Q-Links.json is byte-identical to 0.3.2. The BENT page is unchanged (`fs_bent.py`).
