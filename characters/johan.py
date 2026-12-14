"""Johan: normal height, slim and lanky, bald, blue-grey eyes. Grey GS hoodie.

Run inside Blender:
    blender --background --python characters/johan.py -- [--render] [--fast] [--outfit hoodie|tshirt|shirt]
or with the `bpy` pip module:
    python characters/johan.py --render
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy  # noqa: E402
import toonlib as T  # noqa: E402

JOHAN = dict(
    name="Johan",
    height=1.04,          # normal height, a bit long in the legs
    slim=0.85,            # slim and lanky
    head_scale=1.3,
    face_length=1.05,     # slightly longer face
    skin=(0.80, 0.47, 0.37),
    eye_iris=(0.42, 0.56, 0.66),      # blue-grey
    eye_iris_dark=(0.18, 0.28, 0.36),
    brow_color=(0.30, 0.20, 0.13),    # light brown brows
    brow_thickness=1.0,
    eye_size=1.08,
    hair=None,                         # bald
    nose_size=1.0,
    ear_size=1.25,
    hand_size=1.3,
    outfit="hoodie",
    pants=(0.10, 0.13, 0.20),         # dark jeans
)


def main(argv):
    args = argv[argv.index("--") + 1:] if "--" in argv else argv[1:]
    params = dict(JOHAN)
    if "--outfit" in args:
        params["outfit"] = args[args.index("--outfit") + 1]
    fast = "--fast" in args

    T.reset_scene()
    stage = T.setup_stage()
    ch = T.Character(**params).build()
    d = ch.dims()

    head_z = d["head_c"].z
    full = T.camera("Cam_Full", (0, -4.8, 1.0), (0, 0, 0.92), lens=60, col=stage)
    three = T.camera("Cam_ThreeQuarter", (-2.7, -4.0, 1.05), (0, 0, 0.92), lens=60, col=stage)
    face = T.camera("Cam_Face", (-0.50, -2.1, head_z + 0.02), (0, 0, head_z - 0.07), lens=70, col=stage)
    bpy.context.scene.camera = full

    T.render_settings(samples=24 if fast else 96)

    repo = T.REPO
    out_blend = os.path.join(repo, "blend", f"{params['name'].lower()}.blend")
    os.makedirs(os.path.dirname(out_blend), exist_ok=True)
    # pack the logo image so the .blend works on any computer
    for im in bpy.data.images:
        if im.filepath:
            im.pack()
    if "--no-save" not in args:
        bpy.ops.wm.save_as_mainfile(filepath=out_blend, relative_remap=True)
    print("saved", out_blend)

    if "--render" in args:
        rdir = os.path.join(repo, "renders")
        os.makedirs(rdir, exist_ok=True)
        tag = f"{params['name'].lower()}_{params['outfit']}"
        res_full = (540, 960) if fast else (1080, 1920)
        T.render_to(full, os.path.join(rdir, f"{tag}_front.png"), res_full)
        T.render_to(three, os.path.join(rdir, f"{tag}_threequarter.png"), res_full)
        T.render_to(face, os.path.join(rdir, f"{tag}_face.png"), (800, 800) if fast else (1400, 1400))


if __name__ == "__main__":
    main(sys.argv)
