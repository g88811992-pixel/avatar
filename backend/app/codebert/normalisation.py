"""Met un code sous la forme vue par CodeBERT pendant l'entraînement."""

import ast


def normaliser(code: str) -> str:
    """Retire les commentaires, les lignes vides et les différences de présentation.

    Le code est relu puis réécrit par ast, sans être exécuté. L'indentation passe à
    une espace : le modèle garde la structure et lit plus de code.
    Le code doit avoir une syntaxe valide.
    """
    lignes = ast.unparse(ast.parse(code)).splitlines()
    reduites = []
    for ligne in lignes:
        contenu = ligne.lstrip(" ")
        if contenu:
            reduites.append(" " * ((len(ligne) - len(contenu)) // 4) + contenu)
    return "\n".join(reduites)
