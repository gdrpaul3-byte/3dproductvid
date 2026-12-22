# Massage CG reference study (technique only — no footage, logos, music or designs to be reused)

Date 2026-12-22. Method: YouTube search (KR/JP/EN), then each video opened in the browser and sampled into
time-labelled contact sheets (saved in `frames/`). Limits: timestamps are from sampled frames (±1–2 s);
videos were sampled muted, so **sound was not assessed**; camera motion is inferred from frames ~1–2 s apart.
Already covered elsewhere and not redone: CERAGEM MASTER V11 (`repo/docs/vj9n_4ahwnc_analysis.md`).

## 1. Reference videos (all "viewed" = frames actually inspected)
| # | Title / channel | URL | CG part | Why useful | Frames |
|---|---|---|---|---|---|
| 1 | [MASTER V9] 제품소개영상 / 세라젬 CERAGEM Official (3:43) | https://www.youtube.com/watch?v=fYHd785MqPw | 0:28–1:10, 1:28–1:48, 2:06–2:40 | **Closest to our scene**: navy ghost body, glass spine, rollers pressing from behind, dotted skin mesh that dents, muscle shown silver-white | `ceragem_v9_*.jpg` |
| 2 | リアルプロ EP-MA121/MA110 技術紹介 / Panasonic Japan (1:45) | https://www.youtube.com/watch?v=ah1RZ2sBAXE | 0:14–0:38, 0:52–1:28 | Premium non-medical look: real person, chair removed, dark roller pressing **through clothing**; thumb→roller match cut | `panasonic_ma121_*.jpg` |
| 3 | リアルプロ EP-MA102「コリをとらえるモミ玉制御」/ Panasonic Japan (1:57) | https://www.youtube.com/watch?v=JE3yiIFbv0g | 0:00–0:35, 0:55–1:45 | Full-CG skin denting under a roller, "10 mm" micro-motion callout, mechanism fading in behind a bare CG body | `panasonic_ma102_overview.jpg` |
| 4 | Massage Chair Module Comparison / Bodyfriend USA (0:30) | https://www.youtube.com/watch?v=2terOH6JORY | whole clip, key 0:17–0:30 | Locked side profile, split screen, **ghost-trail of roller positions** + surface dent = reads as depth/strength | `bodyfriend_module_*.jpg` |
| 5 | OSIM uDream·AI Advanced Massage Technology & Mastery / OSIM North America (0:30) | https://www.youtube.com/watch?v=zd6dKVIJO40 | 0:08–0:21 | Glass-blue mechanism; real hands ↔ particle-body **alternating match cuts**; flow lines radiating from contact | `osim_udream_*.jpg` |
| 6 | Body and skin massage Device… / Dandelion Medical Animation (0:38) | https://www.youtube.com/watch?v=_srF-r5YRaY | 0:05–0:38 | Side cross-section: head presses, **every tissue layer bends together**, press/release cycle ~2–3 s | `dandelion_tissue_section.jpg` |
| 7 | Behind the Science: Hypervolt / Hyperice (1:48) | https://www.youtube.com/watch?v=gO68VqlYqxE | 0:33–0:42, 1:10–1:30 | Abstract muscle = glossy navy ribbons/fibres fanning apart (relief metaphor, not gore) | `hyperice_science_overview.jpg` |
| 8 | Realistic 3D Back Pain Relief… Product Animation / Glatexh Studio (0:36) | https://www.youtube.com/watch?v=8gtKweNAnKk | 0:05–0:27 | Skin "window" reveal onto muscle, teal light bars, ring pulses; also shows what red muscle looks like on pale bg (too medical) | `glatexh_backbelt_overview.jpg` |
| 9 | Meet the Human Touch Super Novo 3.0 / Human Touch (3:55) | https://www.youtube.com/watch?v=AErcFQo3KCY | 0:40–1:15, 1:55–2:00 | Glass body inside chair with violet/blue energy flow — a purple-family palette that still looks premium | `humantouch_supernovo_overview.jpg` |
| 10 | 3D Anatomy of the Erector Spinae Muscle Group / Brad Georgiev (3:08) | https://www.youtube.com/watch?v=0pInQJ6IssI | whole clip | Correct anatomy for our exact target: paraspinal columns beside the spinous processes, fibre direction, rib/vertebra readability | `anatomy_erector_spinae.jpg` |

Viewed but little anatomy CG (context only): Bodyfriend TVCF 소프트웨어 편 https://www.youtube.com/watch?v=CNkxSIDD0HA (blue hologram bodies);
Osaki DuoMax 4D https://www.youtube.com/watch?v=hXOL6-L3pKI (0:25–0:33 rollers on orange body, cutaway chair);
Infinity "Massage Chair Anatomy: 3D/4D" https://www.youtube.com/watch?v=aD8OEJdbBGk (real mechanism, 0:58–1:30);
Fujiiryoki JP-4000 https://www.youtube.com/watch?v=F5t2kyrtmbY (mechanism on white, 0:58–1:08);
Therabody Smart Percussive https://www.youtube.com/watch?v=TCn0dtnhknM and Ogawa AI 3.0 https://www.youtube.com/watch?v=shauoDykqJQ (pure live action, no CG).
Found via search only, not viewed: Alila "Myofascial Pain Syndrome and Trigger Points" https://www.youtube.com/watch?v=QY9ePL690Dk; CERAGEM V11 35" cut https://www.youtube.com/watch?v=fbzA3CTLIUQ.

## 2. Technique notes

**Headline finding:** none of the premium brand films renders muscle as realistic red/brown meat. They use (a) no muscle at all, only skin/cloth
deformation (Panasonic), (b) a navy ghost body with dotted mesh + glass spine (Ceragem), or (c) muscle as pale silver-blue glass fibres (Ceragem 2:23–2:27).
Realistic red muscle appears only in the low-budget/medical clips (#6, #8, #10) and immediately reads "clinic". Our tan/brown stripes sit in the worst
spot: neither anatomical nor stylised.

### Muscle material
- Go stylised-cool, like #1 at 2:23–2:27: muscle = **translucent pearl/silver-lavender**, fibres as fine bright lines along the fibre direction.
  Starting values: base HSV ≈ (255°, 0.15–0.25, 0.85); transmission 0.5–0.7, roughness 0.35, IOR 1.35; subsurface 0.2 tinted cool violet (#B9B4FF).
- Striation: anisotropic noise / wave texture stretched ~20:1 along the fibre, driving **bump + slight emission (0.2–0.4)**, not base-colour contrast.
  High-contrast colour stripes are what currently looks odd; keep colour contrast under ~10% and let the highlights carry the fibres.
- Fresnel rim (layer weight → emission, cool white) so the muscle silhouette reads against navy, as on the #1 ghost body.
- Only the two paraspinal columns + a hint of trapezius/lat sheet are needed (see #10). Everything else stays ghost shell.
- State change instead of heat: tense = slightly denser/duller violet-grey; released = brighter, clearer, fibres visibly spread (#7 fanning ribbons).

### Bones / spine
- #1 makes the spine the brightest, cleanest object: **frosted milky glass**, near-white, brighter than the body shell, with darker gaps between
  vertebrae; discs are a separate soft-glow element (blue in #1 at 2:11). Recipe: base #E8ECF5, transmission 0.3, roughness 0.25, emission 0.15–0.3,
  strong rim; discs #9FB8FF emission 0.5. Keep ribs as fainter (40–50% opacity) versions so the spine dominates.
- Put muscle *beside* the spinous processes, never over them (#10 at 2:15–2:35), so bone is never hidden. Back-light the spine from the camera-opposite side.

### Making the press feel strong
- **Deform, don't glow.** Every convincing clip shows material yielding: skin dent with raised rim (#3 0:20–0:32), cloth wrinkles radiating from the
  roller (#2 1:18–1:28), all layers bending in section (#6), dotted mesh points pushed inward and crowding (#1 1:06–1:09).
- Depth: dent ≈ 30–50% of roller radius in the macro shot, plus a **bulge ring** 1.3–1.6× the contact radius and bulge of muscle between the roller
  pair (the squeeze). Volume must look conserved — a dent without bulge reads as clipping.
- Dotted/particle skin layer (#1, #5): points displace along normals and bunch at the dent edge — cheap, very readable, and gives the "x-ray" look.
- Ghost trail (#4 0:25–0:30): 3–4 fading copies of the roller's past positions show travel and depth in a single locked frame.
- Rhythm (#6, #4): press ~0.4–0.6 s (ease-in, fast), hold 0.3–0.5 s, release ~0.8–1.0 s (slow) → ~2 s cycle. Asymmetric timing is what sells weight.
  Left/right pair offset by half a cycle for kneading; in sync for the "power" beat.
- Ripple: on each press send one thin ring outward through the mesh/fibres (#8 ring pulses, #5 radiating lines), speed so it crosses ~15 cm in 0.5 s, fade by 70%.
  Use displacement + brightness, 1 ring per press, never continuous strobing.
- Vibration response: 1–2 mm high-frequency shimmer limited to a ~6 cm radius around contact, plus a 3–5 mm low-frequency whole-torso settle on each press
  (Panasonic's person visibly gives slightly). Animate the *body*, keep the camera fixed.
- Relief: after the roller passes, fibres spread and brighten, a slow cool wash travels up the column, shell relaxes 2–3 mm (#1 orange→silver-white at 2:19→2:23;
  for us violet-grey → pearl). Then cut to the live-action face exhaling (#1 at 1:15, #2 at 0:42).
- Small numeric callout ("10 mm" in #2/#3) makes micro-motion feel engineered — we can use "41 mm" travel once.

### Camera
- Angles seen: straight rear (#1 0:55–1:00, #2 0:19–0:23), side profile/section (#1 0:53, 1:02; #4; #6), 3/4 macro on contact (#1 1:06–1:09, #2 1:18–1:28),
  under/behind looking past the mechanism (#1 1:29–1:40). No top view of the back in any of them.
- Rear and side shots are **locked** (consecutive samples frame-identical in #2 0:19–0:23, #4 0:24–0:30). Macros use at most a slow linear push-in.
- Shot length ~2–4 s for CG in #1, 4–8 s in #2. Motion comes from the subject and from cuts, not from the camera.
- Split screen (#1 2:19–2:23, #4): macro roller on one half, anatomy response on the other — more energy without moving any camera.

### Live action → CG transition
- **Match cut on identical framing**: #2 thumb pressing sweater (1:16) → same frame, roller replaces thumb (1:22); #5 real hands on back ↔ same pose as particle body.
- Chair removal: #2 keeps the real person and simply deletes the chair so rollers are visible behind the body (0:19–0:38).
- Vertical wipe / half-and-half: #1 1:04 (CG left, real face right). Dot-grid scan band sweeping up the back: #2 0:53–1:00.
- Best for us: match the live shot's rear framing, then a 0.5 s soft vertical scan band that leaves ghost shell + spine + muscle behind it.

### Palette and lighting
- Premium set A (#1): deep navy→indigo gradient background (#0B1030→#1B2350), cool white rim on body, one saturated accent on the working part.
  Their accent is orange; **ours is the rollers' purple** (#8A4DFF-ish) with contact light in cool white/lavender — no red/orange anywhere.
- Premium set B (#2): mid-grey studio, soft top light, matte black roller, beige/grey wardrobe — calm, expensive, zero "science".
- What reads medical/hospital and should be avoided: red meat muscle on white/pale-lilac bg (#8), labelled layer diagrams (#6), thermal-camera rainbow (#7 0:50–1:07),
  flat even lighting, anatomy-app UI look (#10). Use shallow depth of field, gradient backgrounds, 1 accent colour, generous negative space, small thin type.

### Sound
- Not assessed (frames were sampled muted). Suggested, not observed: low soft "whump" per press synced to the dent's deepest frame, airy release swell on the
  relief wash, no clinical beeps. Verify against #1 and #2 with audio before finalising.

## 3. Recommended 3D shot list (~20 s, 10 shots; all cameras locked unless stated)
Constraints honoured: 2×2 purple wheel rollers behind the back beside the spine; vertical travel ≈41 mm; no red/orange; no wobble.

| # | Dur | Camera | What moves | Technique source |
|---|---|---|---|---|
| 1 | 1.5 s | Straight rear, mid-torso, matches preceding live-action frame | Soft vertical scan band rises; clothing/skin → navy ghost shell, spine and paraspinal columns appear | #2 scan, #1 look |
| 2 | 2.5 s | Same rear framing, locked | Four rollers ease forward into contact, both pairs in sync; first dent + one ripple ring per roller; torso settles 3–5 mm | #1 0:55, #2 0:19 |
| 3 | 2.0 s | Side profile (90°), cross-section feel, spine left / rollers right | One full press–hold–release; shell, muscle and dotted skin bend together; ghost trail of roller depth | #4, #6 |
| 4 | 2.0 s | 3/4 rear macro on upper-left roller, linear push-in ≤5% | Deep dent, bulge ring, dotted points crowding, fibres bow around the wheel; wheel visibly rotates | #1 1:06, #3 0:20 |
| 5 | 2.0 s | Rear macro centred on spine, both upper rollers in frame | Alternating L/R kneading (half-cycle offset); muscle bulges toward spine between them; spine stays bright and still | #1 0:55–0:58 |
| 6 | 2.0 s | Split screen: left = roller macro side-on, right = rear anatomy | Left: wheel presses and rolls its 41 mm travel with "41 mm" tick; right: ripple runs up the column | #1 2:19, #4, #2 "10 mm" |
| 7 | 2.0 s | Low rear 3/4 looking up along the spine past the lower roller pair | Lower pair presses lumbar in sync (power beat), two strong ripples; high-freq shimmer near contact | #1 1:29–1:33 |
| 8 | 2.0 s | Straight rear, slightly wider than shot 2 | All four in rolling sequence up–down within travel; ripples overlap; shell breathes | #1 0:59 |
| 9 | 2.0 s | Rear macro on one paraspinal column, locked | Roller eases off; fibres spread and brighten violet-grey → pearl; cool wash drifts upward (the relief) | #1 2:23, #7 |
| 10 | 2.0 s | Straight rear, same framing as shot 1 | Rollers idle with slow rotation, body calm and bright; reverse scan band returns to live action (cut to relaxed face) | #2, #1 1:15 |

Total 20.0 s. Six distinct camera positions, zero handheld/orbit; only shot 4 moves (constant-speed push-in).
Order alternates wide → side → macro so energy comes from cutting and from the body's response, which is how #1 and #2 stay dynamic without wobble.
