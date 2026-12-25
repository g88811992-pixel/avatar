"""Ajoute les gestes du professeur à un avatar Avaturn de type T2.

L'avatar d'origine est seulement lu : il n'est jamais modifié.
À lancer avec le module Python de Blender (bpy 5.3.1, Python 3.13) :
    python ajouter_gestes.py avatar.glb dossier_des_gestes professeur.glb
"""

import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).parent))

import gestes  # noqa: E402


def exporter(sortie: Path) -> None:
    bpy.ops.export_scene.gltf(
        filepath=str(sortie),
        export_format="GLB",
        export_image_format="AUTO",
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
            "Usage : python ajouter_gestes.py "
            "avatar.glb dossier_des_gestes professeur.glb"
        )
    avatar, dossier, sortie = (Path(a) for a in sys.argv[1:])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(avatar))
    armature = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    gestes.creer_tout(armature, dossier)
    exporter(sortie)
    print(f"Avatar enregistré dans {sortie}")
