"""Matériau léger : couleur et relief de Claudia, réduits de 8K à 2K."""

from pathlib import Path

import bpy

TAILLE = 2048


def _image(chemin: Path, couleur: bool) -> bpy.types.Image:
    image = bpy.data.images.load(str(chemin))
    if not couleur:
        image.colorspace_settings.name = "Non-Color"
    image.scale(TAILLE, TAILLE)
    image.pack()
    return image


def appliquer(maillage, dossier_textures: Path) -> None:
    materiau = bpy.data.materials.new("Claudia")
    materiau.use_nodes = True
    noeuds, liens = materiau.node_tree.nodes, materiau.node_tree.links
    surface = noeuds["Principled BSDF"]
    surface.inputs["Roughness"].default_value = 0.65
    surface.inputs["Metallic"].default_value = 0.0

    couleur = noeuds.new("ShaderNodeTexImage")
    couleur.image = _image(next(dossier_textures.glob("*_dif.jpg")), couleur=True)
    liens.new(couleur.outputs["Color"], surface.inputs["Base Color"])

    relief = noeuds.new("ShaderNodeTexImage")
    relief.image = _image(next(dossier_textures.glob("*_norm.jpg")), couleur=False)
    normale = noeuds.new("ShaderNodeNormalMap")
    liens.new(relief.outputs["Color"], normale.inputs["Color"])
    liens.new(normale.outputs["Normal"], surface.inputs["Normal"])

    maillage.data.materials.clear()
    maillage.data.materials.append(materiau)
