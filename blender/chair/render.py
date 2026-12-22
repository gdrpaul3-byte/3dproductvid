"""Blender -b --factory-startup -P blender/chair/render.py -- match_ref --samples 24"""

import sys, time, argparse, json
from pathlib import Path

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
from parts import *
import mechanism, trim

out = here.parents[1] / "out/massage_chair"
shots = [
    "match_ref",
    "mech_closeup",
    "roller_macro",
    "knead_a",
    "knead_b",
    "xray_reveal",
    "dark_chassis",
    "side_depth",
    "travel_top",
    "travel_bottom",
    "cycle_2",
    "cycle_3",
    "cycle_4",
]


def setup(samples=32, scale=100):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    # Refresh after scene reset and require the actual Metal device.
    devices = bpy.context.preferences.addons["cycles"].preferences
    devices.compute_device_type = "METAL"
    devices.refresh_devices()
    for d in devices.devices:
        d.use = d.type == "METAL"
    assert any(d.use and d.type == "METAL" for d in devices.devices)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "GPU"
    sc.render.resolution_x = 1920
    sc.render.resolution_y = 1080
    sc.render.resolution_percentage = scale
    sc.render.fps = 30
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.denoiser = "OPENIMAGEDENOISE"
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.025
    sc.cycles.max_bounces = 5
    sc.cycles.diffuse_bounces = 2
    sc.cycles.glossy_bounces = 3
    sc.cycles.transparent_max_bounces = 8
    sc.cycles.sample_clamp_indirect = 3
    sc.cycles.seed = 27
    sc.cycles.filter_width = 2.18
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.image_settings.compression = 22
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.world = bpy.data.worlds.new("Stage")
    sc.world.use_nodes = True
    return sc


def light(name, pos, target, w, h, power, rgb):
    data = bpy.data.lights.new(name, "AREA")
    data.shape = "RECTANGLE"
    data.size = w * S
    data.size_y = h * S
    data.energy = power
    data.color = rgb
    o = link(name, data, None, V(pos) * S)
    o.rotation_euler = (V(target) - V(pos)).to_track_quat("-Z", "Y").to_euler()


def lights(sc, darkshot, hero):
    tree = sc.world.node_tree
    bg = tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.87, 0.91, 1, 1)
    bg.inputs[1].default_value = 0.004 if darkshot else 0.172
    if darkshot:
        # Soft radial studio falloff on camera rays only.
        n = tree.nodes.new
        path = n("ShaderNodeLightPath")
        mixbg = n("ShaderNodeMixShader")
        sky = n("ShaderNodeBackground")
        uv = n("ShaderNodeTexCoord")
        dist = n("ShaderNodeVectorMath")
        dist.operation = "DISTANCE"
        dist.inputs[1].default_value = (0.54,0.53,0)
        shade = n("ShaderNodeValToRGB")
        shade.color_ramp.elements[0].color=(0.018,0.024,0.040,1)
        shade.color_ramp.elements[1].color=(0.004,0.006,0.011,1)
        shade.color_ramp.elements[1].position = .69
        for a,b in [(uv.outputs["Window"],dist.inputs[0]), (dist.outputs["Value"],shade.inputs[0]), (shade.outputs[0],sky.inputs[0]),(path.outputs[0],mixbg.inputs[0]),(bg.outputs[0],mixbg.inputs[1]),(sky.outputs[0],mixbg.inputs[2]),(mixbg.outputs[0],tree.nodes.get("World Output").inputs[0])]:
            tree.links.new(a,b)
        light("Rail edge", (-573, 113, -70), (-252, 6, -218), 32, 1220, 1.3, (0.64, 0.77, 1))
        light("Drum glint", (-130, -148, 601), (0, 84, -94), 49, 508, 0.23, (0.88, 0.91, 1))
        light("Cross cut", (512, 482, 226), (39, -30, -84), 386, 57, 0.41, (0.92, 0.96, 1))
        light("Return", (227, -804, 212), (0, -201, -30), 585, 96, 1.8, (0.55, 0.70, 1))
        light("Rim L", (-790, 287, -425), (0, 0, -90), 125, 1180, 4.15, (0.44, 0.64, 1))
        light("Rim R", (804, 54, -569), (0, 0, -70), 117, 1210, 3.7, (0.77, 0.85, 1))
        light("Louvre", (40, 865, 180), (0, 75, -60), 754, 211, 1.65, (0.74, 0.84, 1))
        light("Soft key", (-268, 568, 773), (0, 0, -50), 478, 398, 0.86, (0.95, 0.96, 1))
        light("Accent", (868, -348, 167), (0, 0, -120), 112, 830, 0.33, (0.59, 0.66, 1))
        # Flag the flat knuckle face to avoid a clipped reflection on that plane.
        flag = bpy.data.collections.new("Rim flag")
        for o in list(sc.objects):
            if o.type in ("CURVE", "MESH") and not o.name.startswith("Upper knuckle"):
                flag.objects.link(o)
        for label in ("Rim R", "Accent"):
            sc.objects[label].light_linking.receiver_collection = flag
        return
    # Keep the background white without blowing out the black mechanism.
    n = tree.nodes.new
    lp = n("ShaderNodeLightPath")
    sky = n("ShaderNodeBackground")
    sky.inputs[0].default_value = (1, 0.955, 0.89, 1)
    sky.inputs[1].default_value = 5
    mix = n("ShaderNodeMixShader")
    for src, dst in [
        (lp.outputs[0], mix.inputs[0]),
        (bg.outputs[0], mix.inputs[1]),
        (sky.outputs[0], mix.inputs[2]),
        (mix.outputs[0], tree.nodes.get("World Output").inputs[0]),
    ]:
        tree.links.new(src, dst)
    light("Window", (-610, 1260, 1100), (0, 0, 0), 697, 320, 4.37, (1.0, 0.973, 0.956))
    for j in range(3):
        light("Glazing bars", (-356, 925 + j * 85, 915), (0, 75, -4), 366, 17, 0.17, (1, 0.981, 0.974))
    light("Top line", (84, 1224, 671), (0, 0, -40), 1000, 52, 1.65, (0.98, 0.97, 1))
    light("Stripbox", (871, 729, 826), (0, 0, -70), 152, 910, 1.18, (0.93, 0.97, 1))
    light("Fill", (120, -132, 1562), (0, 60, 0), 1320, 893, 0.65, (1, 0.97, 0.98))
    light("Soft bounce", (245, -582, 781), (0, -102, -30), 270, 346, 0.51, (1, 0.982, 0.96))
    light("Lower left", (-980, -600, 697), (-600, -321, 88), 548, 381, 0.26, (1, 0.975, 0.95))
    light("Rake", (1404, 122, 565), (580, 30, 370), 454, 1260, 3.45, (1, 0.98, 0.935))
    for i in range(3):
        light("Ceiling strip", (-370 + i * 290, 1180, 920), (0, 0, 0), 43, 88, 0.21, (1, 0.95, 1))
    if not hero:
        light("Sill bounce", (255, -313, 172), (45, -370, -220), 293, 98, 0.14, (0.92, 0.93, 1))
    if not hero:
        light("Seat bounce", (-585, -805, 692), (-449, -419, 12), 504, 220, 0.186, (1, 0.98, 0.975))
        light("Seat bounce return", (-885, -835, 744), (-635, -471, 184), 547, 459, 0.27, (1, 0.945, 0.91))
        light("Shoulder wash", (-1009, 768, 687), (-525, 344, 170), 516, 136, 0.45, (0.92, 0.96, 1))
        light("Track bounce", (113, 305, 223), (33, -42, -156), 171, 65, 0.042, (0.93, 0.98, 1))
    linked = bpy.data.collections.new("Drive highlights")
    for o in list(sc.objects):
        if o.type not in ("CURVE", "MESH"):
            continue
        parents = []
        ob = o.parent
        while ob is not None:
            parents.append(ob.name)
            ob = ob.parent
        if "carriage" in parents and not any(p.startswith("roller_") for p in parents):
            linked.objects.link(o)
    # Slim soft boxes give separated reflections along the curved stampings.
    light("Die highlight", (-267, 191, 465), (0, 15, -87), 24, 476, 0.144, (1, 0.988, 0.948))
    light("Gear edge", (341, 253, 277), (29, 57, -76), 22, 390, 0.142, (0.94, 0.975, 1))
    light("Cross reflection", (31, -154, 433), (0, -49, -71), 513, 19, 0.079, (0.975, 0.98, 1))
    for label in ("Die highlight", "Gear edge", "Cross reflection"):
        sc.objects[label].light_linking.receiver_collection = linked
    # Skim the lower lip of the recessed stamping from the top left.
    light("Recess rake", (-29, -218, -151), (113, -411, -267), 96, 86, 1.06, (1, 0.98, 0.95))
    flag = bpy.data.collections.new("Pocket only")
    flag.objects.link(sc.objects["Square recessed pressing"])
    sc.objects["Recess rake"].light_linking.receiver_collection = flag
    light("Pier line", (-188, 301, 462), (59, 103, -75), 25, 345, 0.021, (1, 0.979, 0.96))
    linkset = bpy.data.collections.new("Fixed reflections")
    for name in ("Fixed carriage shield", "Lower shield return", "Stamped reveal", "Fold return"):
        linkset.objects.link(sc.objects[name])
    sc.objects["Pier line"].light_linking.receiver_collection = linkset
    light("Shoulder kicker", (-19,164,208), (101,86,-61), 18,116,0.034,(0.94,0.95,1))
    sc.objects["Shoulder kicker"].light_linking.receiver_collection=linkset
    light("Rolled return", (173, -296, -28), (48, -100, -123), 83, 113, 0.25, (1, 0.974, 0.964))
    return_set = bpy.data.collections.new("Lower cheek only")
    return_set.objects.link(sc.objects["Lower shield return"])
    sc.objects["Rolled return"].light_linking.receiver_collection = return_set
    light("Bent lip glint",(50,-146,-125),(77,-69,-96),48,78,0.0023,(0.98,0.99,1))
    sc.objects["Bent lip glint"].light_linking.receiver_collection=return_set
    light("Return rake", (91,-103,-61), (99,-79,-81),13,21,0.028,(.94,.96,1))
    sc.objects["Return rake"].light_linking.receiver_collection=return_set
    light("Toe sheen", (166,-115,24), (74,-78,-115),88,187,0.022,(0.90,0.94,1))
    sc.objects["Toe sheen"].light_linking.receiver_collection=return_set
    light("Reducer pencil",(-386,13,170),(-130,24,-77),23,220,0.102,(0.96,1,1))
    sc.objects["Reducer pencil"].light_linking.receiver_collection=linked
    if hero:
        light("Edge highlight", (-685, 398, 896), (0, 0, -42), 110, 510, 0.32, (0.74, 0.85, 1))


def camera(sc, name):
    data = bpy.data.cameras.new(name)
    sc.camera = cam = link(name, data)
    data.clip_start = 0.002
    data.clip_end = 20
    data.sensor_width = 36.0
    if name == "match_ref" or name.startswith("cycle_"):
        cam.location = V(M[2]) * f * S
        cam.rotation_euler = Matrix(M.T).to_euler()
        data.lens = f * 36 / 1920
        data.shift_x = (960 - center[0]) / 1920
        data.shift_y = (center[1] - 540) / 1920
        data.dof.use_dof = True
        data.dof.aperture_fstop = 8.2
        data.dof.focus_distance = (f - 32) * S
        return
    pos, target, width, stop = {
        "mech_closeup": ((303, 144, 1790), (0, 2, -50), 1268, 14),
        "roller_macro": ((393, 274, 1155), (-192, 210, 77), 398, 16),
        "knead_a": ((-34, 881, 2960), (0, -12, -51), 1345, 16),
        "knead_b": ((-34, 881, 2960), (0, -12, -51), 1345, 16),
        "xray_reveal": ((263, 326, 2193), (0, 3, 10), 1710, 16),
        "side_depth": ((-1120, 275, 540), (-232, 186, 30), 525, 18),
        "travel_top": ((158, 120, 1900), (0, 12, -53), 1424, 18),
        "travel_bottom": ((158, 120, 1900), (0, 12, -53), 1424, 18),
        "dark_chassis": ((935, 2520, 2340), (0, 0, -152), 2545, 18),
    }[name]
    cam.location = V(pos) * S
    look = V(target) - V(pos)
    z = -look.normalized()
    x = V((0, 1, 0)).cross(z).normalized()
    y = z.cross(x)
    cam.rotation_euler = Matrix((x, y, z)).transposed().to_euler()
    data.lens = look.length * 36 / width
    data.dof.use_dof = True
    data.dof.aperture_fstop = stop
    data.dof.focus_distance = look.length * S
    if name == "roller_macro":
        data.dof.focus_distance = (V(pos) - V((-164, 232, 128))).length * S


def run(name):
    t0 = time.perf_counter()
    sc = setup(args.samples, args.scale)
    darkshot = name == "dark_chassis"
    mats = materials()
    root = link("Massage chair • metric", None)
    root.scale = (S,) * 3
    pose = mechanism.build(root, mats, darkshot)
    if not darkshot:
        trim.build(root, mats, name == "xray_reveal")
    frame = {"knead_a": 29, "knead_b": 71, "roller_macro": 68, "dark_chassis": 71, "mech_closeup": 54}.get(
        name, 30
    )
    if name.startswith("cycle_"):
        frame = {"cycle_2": 60, "cycle_3": 72, "cycle_4": 90}[name]
    if name == "side_depth":
        frame = 71
    pose(frame)
    if name in ("travel_top", "travel_bottom"):
        idx = 1181 if name == "travel_top" else 1266
        sc.objects["carriage"].location = V(mechanism.rig["offset"]) + V(mechanism.rig["poses"][idx][:3])
    if name == "side_depth":
        for o in sc.objects:
            if o.parent and o.parent.name in {"side_pads", "outer_shell"}:
                o.visible_camera = False
    camera(sc, name)
    lights(sc, darkshot, name != "match_ref" and not name.startswith("cycle_"))
    if name == 'side_depth':
        for node in sc.world.node_tree.nodes:
            if node.type=='BACKGROUND' and node.inputs[1].default_value>1:
                node.inputs[1].default_value = 0.056
    folder = "qc" if args.scale == 100 and not args.passno and not name.startswith("cycle_") else "work"
    file = out / folder / (name + ".png")
    file.parent.mkdir(parents=True, exist_ok=True)
    sc.render.filepath = str(file)
    bpy.context.view_layer.update()
    if args.save and name == "match_ref":
        sc.frame_start = 0
        sc.frame_end = int((len(mechanism.rig["poses"]) - 1) * 30 / mechanism.rig["fps"])
        for i in range(sc.frame_end + 1):
            pose(i, key=True)
        sc.frame_set(frame)
        for area in bpy.context.screen.areas:
            if area.type == "VIEW_3D":
                area.spaces.active.region_3d.view_perspective = "CAMERA"
                area.spaces.active.overlay.show_overlays = False
        bpy.context.preferences.filepaths.save_version = 0
        bpy.ops.wm.save_as_mainfile(filepath=str(out / (name + ".blend")), compress=True)
    t1 = time.perf_counter()
    print("Rendering", name, len(sc.objects), t1 - t0, flush=True)
    bpy.ops.render.render(write_still=True)
    t2 = time.perf_counter()
    result = dict(
        shot=name,
        frame=frame,
        device=gpu,
        scale=args.scale,
        spp=args.samples,
        build=round(t1 - t0, 2),
        render=round(t2 - t1, 2),
        revision=5,
        iteration=args.passno,
    )
    print("RESULT", result, flush=True)
    with (out / "timings.jsonl").open("a") as stream:
        stream.write(json.dumps(result) + "\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("shots", nargs="+", choices=shots)
    ap.add_argument("--scale", type=int, default=100)
    ap.add_argument("--samples", type=int, default=32)
    ap.add_argument("--passno", type=int)
    ap.add_argument("--save", action="store_true")
    args = ap.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "METAL"
    prefs.refresh_devices()
    for d in prefs.devices:
        d.use = d.type == "METAL"
    gpu = next(d.name for d in prefs.devices if d.use)
    print("Cycles Metal", gpu, flush=True)

    for name in args.shots:
        run(name)
