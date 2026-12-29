---
name: design2video
description: Direct industrial product films in Blender and FFmpeg from Rhino 3DM, GLB, glTF or OBJ. Use for Rhino layer and part analysis, spatial storytelling, residential study and listening room shots, moving controls, KeyShot handoff, 4K posters, HDRI look development, product turntables, 3D callouts, CMF swatches, moving dimensions, tabletop self-assembly, numbered exploded assemblies, signal paths, Chinese subtitles, studio lighting and material variants, industrial design competition films, sketch reveals, moving cutaways, ergonomic references, CMF lineups, automatic camera fitting, visual checks and targeted shot repairs in Chinese or English.
---

# Design2Video

Work in the user's project directory. Resolve `scripts/d2v.py` relative to this file. Run it with Python 3.10+ and Pillow 11+. Use `doctor` to locate Blender, FFmpeg and FFprobe. Set BLENDER, FFMPEG or FFPROBE to executable paths when needed.

## STL sets and 3MF

Install repository requirements first. Convert one Core 3MF or an ordered set of STL files using `python scripts/kit.py base.stl cap.stl --unit millimeter -o kit.glb`. Verify units and the assembled pose before planning animation. A print layout or individually centered parts need explicit placement. Studio can extract text from DOCX, PDF, TXT or MD for ordering. Keep confidential data local unless the user explicitly opts into a cloud request.

## Local direction and revisions

Run `python <script> story project.json --prompt "12秒暗场，低机位慢推" -o proposals` in a fresh directory. Default parsing uses offline rules. Use --local for a requested installed Ollama model, --reference for visual pacing from a local clip, and --shot 2 to edit only the second shot. Compare proposals.json and option-*.json, retain locked shots and approved product bindings, then audit the chosen board. Do not treat proposed shot timings as measured camera paths or verified product claims.

## Project exchange and review

Ordinary projects use schemaVersion 1. Projects with a product profile use schemaVersion 2. Keep the editable project JSON, including framing, auto_detail, overlays, space, jury, section, lineup, transitions, layer visibility and tracks. Open advanced templates directly from Studio's Director and Templates panel. Review a shot with the Studio proof button or run python <script> board project.json --shot ID --audit -o review. Inspect the rendered board and resolve remaining issues before delivery. WebGL is approximate.

Migrate an older project to a new file with python <script> migrate old.json -o new.json. A Studio model ID needs --model with an explicit source. Prefer Studio's CLI export bundle when moving to a separate machine. It includes the original model and may contain confidential design data. Never publish it by default. Studio requires explicit model binding and accepts only built-in environments. Keep projects requiring external logos, drawings, fonts, HDRI files or linked glTF assets in the CLI. Never silently strip these dependencies. Runtime job.json and timeline.json are not exchange documents.

## Product understanding

Run python <script> analyze model.3dm -o analysis. Read inventory.json, product.json and review.md. Suggest modules and state candidates with reasons, preserving sourceFingerprint and original UIDs. Distinguish model facts, user-confirmed claims and suggestions. Keep suggestions pending until the designer confirms. Never infer motion between separate models or assert unverified performance. Confirm whether separated groups are states, design alternatives, or separate products. Select one activeState or use two confirmed states in a comparison. Leave uncertain claims as text notes.

Use direct or compete with --profile analysis/product.json and --seconds, or pass an editable v2 project. Do not pass a second brief. Review bindings.json and skipped items, inspect the actual target in Blender, preserve locks, and recheck stale references after source changes. Use [the editable example](assets/product-profile.json) for the field structure. Render and review events.json in final output frame coordinates.

## Scene and part tracks

For editable exploded views or custom part motion, start from [the Studio workspace example](assets/workspace.json). Each shot can use tracks with disjoint mesh members, a world-space pivot, and normalized times. Each key stores translation, XYZ Euler degrees and positive scale in v. Its ease pair gives the outgoing cubic progress controls. Studio and Blender apply the same world delta to each original mesh. Review hidden parts before export. Isolation is temporary. Keep assembly shots separate from manual tracks. Use Studio's scene editor (E) for automatic exploded views and per-key editing. Verify actual coverage, clearances and the final frame.

## Tabletop assembly

For parts starting on a table, use Studio's assembly dialog or render [the Dial example](assets/assembly.json). Keep a fixed base and review the first, in-flight, seated and final frames. Use rapid batches for short runtime requests with many parts. Studio defaults to a 10-second rapid shot sequence above 12 moving groups. Choose smooth or classic for strictly one-at-a-time motion and allocate enough time. Studio and Blender evaluate continuous tracks at playback and export time. Use 60 fps for smoother output when render time permits. Light motion blur is render-only. Preserve classic v1 sampled tracks for legacy exports unless the user requests retiming. Reorder with the dialog so timing and keys stay consistent. For custom static models use the inspected mesh hierarchy and assembly.generate. Require separate meshes, preserve the source and check assembly/alignment.json. Do not describe the default sequence as collision-free or manufacturable. Keep the existing parts/spread workflow for exploded views.

## Direct

Identify the audience, product promise, visible evidence, delivery format and duration. Distinguish design intent from tested performance. Translate the brief into a short shot list with a visual purpose, framing, movement and duration for each cut. Favor a single legible action per shot. For example, reveal the silhouette, isolate the interaction detail, then show how related parts fit. Preserve requested timing and copy.

Use the supplied model. For unsupported CAD formats, export a static GLB copy with separate named parts via available CAD tools, preserving the source. If no conversion is available, request GLB/OBJ and complete any possible storyboard work. The built-in demo is for examples only. Use trusted assets and keep private outputs local unless publication is requested.

## Plan and review automatically

Use the direct command for a new static-model film. Read supplied posters and design notes with available image or document tools. Extract the title, evidenced problem, concept, visible features and closing. Keep unsupported claims out of the script. Save a working brief following [brief.json](assets/brief.json). Use the exact mesh names from inspect for features. A role or layer may cover several parts, so select the actual visible mesh that demonstrates the claim. If an image or document is unreadable, state what was accessible. The CLI consumes the extracted brief, not raw poster pixels.

Run python <script> direct product.glb --brief brief.json --seconds 30 -o work. Choose 30, 60, 90 or 180 seconds for competition templates or specify 6–600 whole seconds. Omit the positional source only for the example Dial model. A JSON source supplies model, style, format and materials. Direct replaces the source shot list with a fresh plan in the new output directory. Use the normal render command for a supplied timeline that should be preserved.

Read work/storyboard.md, work/review.json and view work/board/board.jpg. For plan-only requests add --plan-only. The planner uses static orthographic camera fits and sampled visibility checks. Explicit feature choices remain unchanged even if hidden. Inspect remaining issues, technical labels, factual accuracy, continuity and visual quality. Edit work/project.json while preserving framing metadata. Then run python <script> direct --resume -o work --film for a full render. Direct allows one automatic repair pass per invocation and saves before-repair.json if needed. Reuse the same output folder only for that project. External textures or mesh dependencies changed in place require a fresh folder. Use normal commands for manual cinematic cameras and moving assemblies.

## Direct an industrial design competition film

Use the compete workflow for a design argument. Inspect the model, read the supplied brief, and choose one user problem and one visible response. Translate supported evidence into UTF-8 JSON following [competition-brief.json](assets/competition-brief.json). Include title, problem and solution. Use only verified mesh names in baseline, steps, measures, section and lineup. Avoid inferred performance, dimensions, research or mechanisms.

Run python <script> compete model.3dm --brief brief.json --seconds 30 -o work. A project JSON can supply materials and render settings instead of a model path. Use --plan-only to stop after planning. Omit model and brief for the built-in [competition film](assets/competition.json). The built-in cut runs for 24 seconds by default. Pass --seconds to retime it. Review project.json, storyboard.md, board/board.jpg and board/competition.json. Edit the generated project and run python <script> compete --resume --film -o work to encode. The board previews the individual shots. Verify wipes on the film.

- Use drawing for an aligned local PNG or JPEG, or label the generated contour pass as a model-derived study. Treat altered baseline finishes as proposed alternatives. Make one claim per frame. Do not represent a designed comparison as an observed user study.
- Use section only for stationary, closed meshes with actual internals. Name targets explicitly and inspect the exposed structure, cut-face color and topology. The Dial example uses an illustrative underside recess and spindle in its cutaway only.
- For ergonomics use a measure with target and axis x/y/z, or height from the normalized ground to the world bounding-box top. For two heights use relative_to and comparison. The measurements are design references. Use measurement_mm only for an explicitly declared assumed longest dimension. Do not infer human comfort or compliance. Report the unit source.
- Plan two or three CMF options in lineup. Use a centered orthographic shot, avoid overlays, and verify labels and assignments. The lineup duplicates visible static geometry in the shot, without editing the source.
- Deliver the silent video, storyboard, editable per-shot scenes, technical report and limitations. The presentation layer can be revised with compose. Compare source notes against the rendered output before delivery.

## Stage

Pass a model file directly to inspect, board or render for the default four-second orbit. For a custom timeline, inspect first. In model.json read parts, selectors and skipped records. Use the exact object field, including Blender suffixes for duplicate names. The role and evidence fields are keyword hints. Correct misclassifications with top-level roles mapping object names to role strings. Review a group's members before moving it.

Rhino import uses rhino3dm >=9.2,<10 in host Python. Use existing meshes first. On Windows, missing meshes can be generated with a locally licensed Rhino 8 in a separate process. Set rhino.quality to embedded to avoid launching Rhino. Keep partial imports off unless the user accepts missing parts. Nested in-file block instances are expanded. If conversion fails, inspect rhino.json and request a copy saved with render meshes or an exported mesh. Never substitute bounding boxes for missing parts. Display RGB is approximate and does not reconstruct production materials.

Use @layer:Body::Controls for a Rhino layer and descendants, or @role:control for a role. These work in parts, focus and palette. Focus is the center of the initial normalized group bounds, not tracking. Use lift for vertical tracking. Do not also set target. Movement selectors must be disjoint. Optional top-level palette maps selectors to #RRGGBB display colors, later matches win. Describe proposed color studies as such. Changing roles or palette requires a full render.

Copy [dial.json](assets/dial.json) into the working project as a starting point, then replace the example content. Use the model path relative to that JSON. For a new model start with one simple shot. Run `python <script> inspect project.json -o work` to get source bounds and object names. Use the actual names in parts. An imported single mesh can orbit but needs segmentation for independent movements.

- Set size [width,height] in even pixels, fps, samples and shots. Set font to a local TTF/TTC with the needed glyphs, especially for Chinese.
- Each shot needs unique id and seconds. For yaw, pitch, width, lift and spread use [start,end] with smooth interpolation. Yaw 0 faces the model from -Y, pitch is elevation in degrees between 0 and 90. Use unwrapped angles for continuous travel.
- The longest bounding dimension is normalized to 4. The floor is Z=0. Default target is the center. Override target [x,y,z] to isolate a feature. Width is the visible span of the shorter frame dimension. Start at 7.4 and tighten after preview. Shift moves the subject right as a fraction of screen width. Lift moves the camera target vertically.
- Parts maps exact object or group names to world-space [dx,dy,dz] in normalized units. Spread scales these offsets. Avoid moving both a parent and its child unless cumulative motion is intentional. Pair spread [0,1] with [1,0] for return. Match pose, camera and lift at the cut. Use confirmed directions or label as conceptual.
- Label and caption sit at left. Reserve negative space using shift. Set ink to light on dark backgrounds or clean to true for a clean frame. The renderer produces a silent film.

## Shoot and edit

For art direction, adapt [studio.json](assets/studio.json). Keep product geometry fixed for finish comparisons. Select style at project or shot level. Use tech for dark rim lighting with light text, nordic for warm furniture, industrial for hard highlights, competition for neutral presentation, classic for the original setup. Sweep is a moving strip light in watts. Start near 300 and check specular clipping.

Use a lens pair in mm to enable perspective. Width is still the intended short-edge span at the target. Reduce width to push in, animate slide to truck sideways, lift to crane and yaw to orbit. Fixed width with changing focal length gives a dolly zoom. A positive fstop enables depth of field with lens. Rack is a pair of offsets from target depth, in normalized units. Select smooth or linear ease. Omit lens for orthographic geometry views.

Materials maps mesh names or selectors to objects with type oak, linen, aluminum or matte, optional color #RRGGBB, roughness 0–1 and positive scale up to 50. Apply palette first, then project materials, then shot materials. Label procedural finishes as studies. Use matched angles and framing across a material wipe.

Put transition on the incoming shot with type dissolve or wipe and integer frames. The first shot has no incoming transition. Plan exact output by subtracting all overlap frames from the summed shot lengths. Keep at least one unshared frame per shot. Boards show raw shots. Check transition frames in the encoded film. Compose can revise transitions without rendering. Re-render affected shots after lens, lighting or material changes.

## Light, finish and brand

For an editorial film or hero image adapt [orris.json](assets/orris.json). Replace orris with the user model, reframe, and remove unrelated example text. Set style atelier for warm directional light and architectural shade, nocturne for a cool dark field and amber rim. For scene-wide environment reflections use hdri with path builtin:studio or a trusted local HDR/EXR, strength and rotation in degrees. Check that HDRI sources may be shared before distributing packed scenes. Cinematic ease uses a quintic ramp for camera and parts.

Use auto_materials product or furniture only for proposed finishes. Inspect finish_proposal in model.json. Name and layer hints outrank semantic roles. Manual palette and materials override suggestions. Available finishes also include knit, bronze, anodized, ceramic, leather and walnut. Watch for weave aliasing, stretched grain and label occlusion at delivery size.

Brand takes series, edition, accent, display and sans font paths, plus a transparent PNG logo or a mark of wave, arch or none. Reserve the left third for a label. Caption alone draws a detail legend. Use a font that supports the script and verify the glyphs. The brand layer can change via compose.

Run python <script> poster project.json --shot ID --frame N -o work for a fresh Cycles render with a 3840-pixel long edge. Choose a frame numbered from one. Return poster/ID/cover.png and clean.png. Cover includes typography but omits technical overlays.

For KeyShot, run python <script> handoff project.json -o work. If KeyShot MCP is available, check status, import handoff/product.fbx to a new BIP in the allowed KeyShot output directory, center and ground it, then render a square proof. Inspect the result for framing, texture and color drift. FBX transfers static geometry and approximate materials, not the Cycles node graphs, studio lights or animation. Keep the BIP with any linked files. If the plugin is unavailable, deliver the FBX and OBJ package and disclose that no KeyShot render was verified.

## Place a product in a room

Use [listening.json](assets/listening.json) for tabletop staging. For the furniture preset use space.set study. Keep room-set shots separate from studio lighting presets. Exterior shots are outside these presets. When planning with direct, specify space in the input project JSON. Opening and closing shots establish context and the final shot shifts into evening. Hand-author interaction shots against real mesh names and pivots, especially for VFX or close-ups. The project is silent by default.

Read inspect/model.json to choose actual supports. Known Rhino units determine length. For other sources give space.long_edge_m, the longest product dimension in metres. If scale is unknown use an explicitly labeled estimate or request dimensions when necessary. Listening places the original product base on a 0.74 m credenza. Study keeps furniture on the floor. Surface and rest are optional exact mesh names in study, used to stage a notebook and cup on a desktop and a stylized sleeping cat on a fixed cushion. Omit unsuitable cues. Props use bounding-box tops, not collision solving. Only use stationary supports. Check whether the chosen anchors align with actual contact surfaces.

Use one action per shot. Set daylight and lamp to pairs between 0 and 1. Set spin on a known pivot, with axis x/y/z and degrees [start,end]. Use parts and spread for translations. Carry end positions explicitly into later shots, even when outside the frame. A chapter with title and optional note adds a lower third without changing 3D frames. Keep it away from other graphics.

Read space.json for scale and placement, and story.json for the timed cues. Check state_changes at cuts and fix unintended resets. Verify saved frames for room occlusions, collisions, support, legibility and continuity. Distinguish staged stories from observed behavior and verified ergonomics. Deliver project JSON, film and relevant stills.

## Explain a product

Adapt [annotated.json](assets/annotated.json) for technical graphics. Add overlays to each shot. Use compose with existing clean frame sequences, scene.blend and model.json when only annotations change. Projection uses saved cameras and mesh bounding boxes. Use trusted local files. Screen graphics are in the film, not baked into Blender meshes.

- For callout set target, text, optional detail, swatch hex and side left/right. Order each side from top to bottom. Numbering follows list order unless numbered is false on the shot. Use clean to suppress the large title near callouts. Confirm material descriptions or identify them as proposals.
- Anchor is a fraction [x,y,z] in the current world-axis-aligned bounding box, default center. Choose a visible region. These points can be hidden by other meshes and need visual review. Dimension takes target, axis x/y/z, optional anchor and signed offset as a fraction of layout height. Label as bounding-box reference. Only known Rhino units are mapped. Never claim manufacturing accuracy or infer millimeters from u.
- Flow takes two or more points, each with target and optional anchor. Process takes 2–5 short steps. Use these as conceptual paths or sequences. Both default to native. Use engine manim only in an environment with the optional Manim dependency. Subtitle takes a single line of text. Keep process and subtitle ranges disjoint.
- Optional start/end are seconds local to each shot. Match subtitles to shot timing. For captions, return subtitles.srt alongside the burned-in MP4. Check legibility at the start, middle, end and overlaps, plus any off-screen warnings. Manually adjust anchors, timing and framing for any occlusion or crossing.

## Review and deliver

Run `python <script> board project.json -o work`. View work/board/board.jpg, one row per shot. Check first, middle and last frames for cropping, collisions, legibility, contrast, continuity and faithfulness. Adjust framing before full rendering. A board-only request ends here.

Run `python <script> render project.json -o work` for the full film. Add --resume to reuse complete shots after an interruption. Partial shots restart from the beginning. Use --cpu on incompatible GPUs. Use compose for text-only revisions and render --shot ID for one changed shot with other shots cached. Re-render all when model contents, textures or renderer change. Use separate output directories for separate projects.

Read work/render/report.json and work/render/quality.json. Contrast and brightness flags are diagnostic hints. Use visual inspection to assess the actual output. Compare the silhouette and finish against the reference, inspect full-size detail crops for texture or glyph issues, and compare adjacent frames around suspected exposure jumps. State observed flaws, changes and remaining limits. Inspect work/render/board.jpg plus relevant frames. Check duration against the brief. Frame counts and near-black checks cannot certify engineering accuracy or aesthetics. Repair observed issues and verify the result. Return links to film.mp4, board.jpg, the editable project JSON and per-shot scene.blend files. Disclose assumptions, omitted deliverables and remaining review needs.
