"""Transforme le FBX de Renderpeople en avatar GLB pour TalkingHead.

Le fichier FBX est seulement lu : il n'est jamais modifié.
À lancer avec le module Python de Blender (bpy 5.3.1, Python 3.13) :
    python preparer_avatar.py dossier_du_fbx dossier_des_gestes claudia.glb
"""

import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).parent))

import gestes  # noqa: E402
import materiau  # noqa: E402
import squelette  # noqa: E402
from visage import Visage  # noqa: E402


def preparer(dossier: Path) -> tuple:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    fbx = next(dossier.glob("*_zup_a.fbx"))
    bpy.ops.import_scene.fbx(filepath=str(fbx))
    armature = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    maillage = next(o for o in bpy.data.objects if o.type == "MESH")

    # Le FBX est en centimètres : on applique l'échelle pour travailler en mètres
    bpy.ops.object.select_all(action="SELECT")
    bpy.context.view_layer.objects.active = armature
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Le visage d'abord : il a besoin des os que squelette.convertir supprime
    Visage(armature, maillage).creer_tout()
    squelette.convertir(armature, maillage)
    materiau.appliquer(maillage, dossier / "tex")
    maillage.name = maillage.data.name = "Claudia"
    return armature, maillage


def exporter(sortie: Path) -> None:
    bpy.ops.export_scene.gltf(
        filepath=str(sortie),
        export_format="GLB",
        export_image_format="JPEG",
        export_jpeg_quality=85,
        export_animation_mode="ACTIONS",
        export_force_sampling=True,
        export_morph=True,
        export_morph_normal=False,
        export_try_sparse_sk=True,
        export_skins=True,
        export_yup=True,
    )


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(
            "Usage : python preparer_avatar.py "
            "dossier_du_fbx dossier_des_gestes claudia.glb"
        )
    armature, _ = preparer(Path(sys.argv[1]))
    gestes.creer_tout(armature, Path(sys.argv[2]))
    exporter(Path(sys.argv[3]))
    print(f"Avatar enregistré dans {sys.argv[3]}")
