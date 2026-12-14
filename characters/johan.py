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
    height=0.88,          # normal height, a bit long in the legs
    slim=0.9,            # slim and lanky
    head_scale=1.32,
    face_length=1.08,     # slightly longer face
    skin=(0.80, 0.47, 0.37),
    skin_shadow=(0.66, 0.36, 0.29),
    eye_iris=(0.48, 0.60, 0.68),      # blue-grey
    eye_iris_dark=(0.22, 0.32, 0.40),
    brow_color=(0.30, 0.20, 0.13),    # light brows
    hair=None,                         # bald
    nose_size=1.15,
    ear_size=1.3,
    hand_size=1.5,
    shoe_size=1.35,
    brow_thickness=1.35,
    outfit="hoodie",
    pants=(0.10, 0.13, 0.20),
    shoes=(0.16, 0.16, 0.18),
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
    full = T.camera("Cam_Full", (0, -5.2, 1.15), (0, 0, 1.02), lens=60, col=stage)
    three = T.camera("Cam_ThreeQuarter", (-3.0, -4.2, 1.2), (0, 0, 1.02), lens=60, col=stage)
    face = T.camera("Cam_Face", (-0.45, -1.9, head_z + 0.02), (0, 0, head_z - 0.06), lens=70, col=stage)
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
