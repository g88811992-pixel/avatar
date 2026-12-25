"""Validation de l'étape 4 : découpage et recherche dans la documentation."""

import pytest

from app.rag import DOSSIER_DONNEES, recherche
from app.rag.construire import indexer, ouvrir_base
from app.rag.decoupage import TAILLE_MAX, Passage, decouper_page
from app.rag.recherche import BaseAbsente, rechercher

PAGE = """
<html><body><p>menu</p><div role="main">
<section id="outils"><h1>Outils<a class="headerlink">¶</a></h1>
<p>Une introduction assez longue pour former un passage à elle seule.</p>
<dl class="py class">
<dt id="Boite"><em>class</em> Boite()<a class="headerlink">¶</a></dt>
<dd><p>Range des objets.</p>
<dl class="py method"><dt id="Boite.vider">vider()</dt><dd><p>Vide la boîte.</p>
<div><pre>if x:
    vider()
</pre></div></dd></dl>
</dd></dl>
</section></div></body></html>
"""


def test_un_passage_par_definition():
    passages = decouper_page(PAGE, "library/outils.html")
    assert [(p.titre, p.url.split("#")[1]) for p in passages] == [
        ("Outils > class Boite() > vider()", "Boite.vider"),
        ("Outils > class Boite()", "Boite"),
        ("Outils", "outils"),
    ]
    assert passages[0].url.startswith("https://docs.python.org/3.12/library/outils.html")


def test_indentation_du_code_conservee():
    vider = decouper_page(PAGE, "library/outils.html")[0]
    assert "if x:\n    vider()" in vider.texte


def test_texte_long_coupe_sans_perte():
    phrases = [f"Phrase numéro {i}." for i in range(300)]
    page = f'<div role="main"><section id="s"><p>{" ".join(phrases)}</p></section></div>'
    passages = decouper_page(page, "x.html")
    assert len(passages) > 1
    assert all(len(p.texte) <= TAILLE_MAX for p in passages)
    assert " ".join(p.texte for p in passages).split() == " ".join(phrases).split()


def test_base_absente_signalee(tmp_path):
    with pytest.raises(BaseAbsente, match="app.rag.construire"):
        rechercher("Comment trier une liste ?", dossier=tmp_path)


def test_recherche_du_francais_vers_l_anglais(tmp_path):
    base = ouvrir_base(tmp_path)
    passages = [
        Passage(titre="sort()", url="u#tri", texte="Sort the list in place."),
        Passage(titre="open()", url="u#fichier", texte="Open a file and read it."),
    ]
    # Deux fois : reconstruire la base ne doit pas créer de doublons
    indexer(passages, base)
    indexer(passages, base)
    trouves = rechercher("Comment lire un fichier ?", nombre=2, dossier=tmp_path)
    assert [p.url for p in trouves] == ["u#fichier", "u#tri"]
    assert trouves[0].note > trouves[1].note


@pytest.mark.skipif(
    not (DOSSIER_DONNEES / "chroma").exists(),
    reason="Base non construite : python -m app.rag.construire",
)
@pytest.mark.parametrize(
    ("question", "source"),
    [
        ("sort list descending order reverse", "sort"),
        ("floating point arithmetic 0.1 + 0.2 not equal 0.3", "floatingpoint"),
        ("try except statement handling exceptions", "exception"),
        ("read JSON file json.load", "json"),
    ],
)
def test_base_reelle(question, source):
    # En anglais, comme les requêtes du LLM : le modèle de reranking ne lit que l'anglais
    passages = rechercher(question)
    assert len(passages) == recherche.NB_PASSAGES
    assert any(source in p.url for p in passages)
    assert all(p.url.startswith("https://docs.python.org/3.12/") for p in passages)
