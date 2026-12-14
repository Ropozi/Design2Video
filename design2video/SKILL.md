---
name: design2video
description: Direct and render industrial design films from static GLB, glTF or OBJ products using Blender and FFmpeg. Use for product turntables, feature closeups, exploded assembly sequences, competition storyboards and shot-level revisions. Handles Chinese and English briefs.
---

# Design2Video

Work in the user's project directory. Resolve `scripts/d2v.py` relative to this file. Run it with Python 3.10+ and Pillow 10.1+. Use `doctor` to locate Blender, FFmpeg and FFprobe. Set BLENDER, FFMPEG or FFPROBE to executable paths when needed.

## Direct

Identify the audience, product promise, visible evidence, delivery format and duration. Distinguish design intent from tested performance. Translate the brief into a short shot list with a visual purpose, framing, movement and duration for each cut. Favor a single legible action per shot. For example, reveal the silhouette, isolate the interaction detail, then show how related parts fit. Preserve requested timing and copy.

Use the supplied model. For unsupported CAD formats, export a static GLB copy with separate named parts via available CAD tools, preserving the source. If no conversion is available, request GLB/OBJ and complete any possible storyboard work. The built-in demo is for examples only. Use trusted assets and keep private outputs local unless publication is requested.

## Stage

Copy [dial.json](assets/dial.json) into the working project as a starting point, then replace the example content. Use the model path relative to that JSON. For a new model start with one simple shot. Run `python <script> inspect project.json -o work` to get source bounds and object names. Use the actual names in parts. An imported single mesh can orbit but needs segmentation for independent movements.

- Set size [width,height] in even pixels, fps, samples and shots. Set font to a local TTF/TTC with the needed glyphs, especially for Chinese.
- Each shot needs unique id and seconds. For yaw, pitch, width, lift and spread use [start,end] with smooth interpolation. Yaw 0 faces the model from -Y, pitch is elevation in degrees between 0 and 90. Use unwrapped angles for continuous travel.
- The longest bounding dimension is normalized to 4. The floor is Z=0. Default target is the center. Override target [x,y,z] to isolate a feature. Width is the visible span of the shorter frame dimension. Start at 7.4 and tighten after preview. Shift moves the subject right as a fraction of screen width. Lift moves the camera target vertically.
- Parts maps exact object or group names to world-space [dx,dy,dz] in normalized units. Spread scales these offsets. Avoid moving both a parent and its child unless cumulative motion is intentional. Pair spread [0,1] with [1,0] for return. Match pose, camera and lift at the cut. Use confirmed directions or label as conceptual.
- Label and caption sit at left. Reserve negative space using shift. Set ink to light on dark backgrounds or clean to true for a clean frame. The renderer produces a silent film.

## Review and deliver

Run `python <script> board project.json -o work`. View work/board/board.jpg, one row per shot. Check first, middle and last frames for cropping, collisions, legibility, contrast, continuity and faithfulness. Adjust framing before full rendering. A board-only request ends here.

Run `python <script> render project.json -o work` for the full film. Use --cpu on incompatible GPUs. Use compose for text-only revisions and render --shot ID for one changed shot with other shots cached. Re-render all when model contents, textures or renderer change. Use separate output directories for separate projects.

Read work/render/report.json and inspect work/render/board.jpg plus relevant frames. Check duration against the brief. Frame counts and near-black checks cannot certify engineering accuracy or aesthetics. Repair observed issues and verify the result. Return links to film.mp4, board.jpg, the editable project JSON and per-shot scene.blend files. Disclose assumptions, omitted deliverables and remaining review needs.
