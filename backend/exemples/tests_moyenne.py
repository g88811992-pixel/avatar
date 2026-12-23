from code_etudiant import moyenne


def test_moyenne_simple():
    assert moyenne([10, 20]) == 15


def test_liste_vide():
    assert moyenne([]) == 0
