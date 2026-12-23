"""Découpage de la documentation HTML en passages qui suivent sa structure.

Un passage correspond à une définition (une fonction, une classe, un terme du
glossaire) ou à une section. Un texte trop long est coupé entre deux
paragraphes. Chaque passage commence par son titre complet, pour rester
compréhensible une fois isolé.
"""

import re
from zipfile import ZipFile

from bs4 import BeautifulSoup, NavigableString, Tag
from pydantic import BaseModel

URL_BASE = "https://docs.python.org/3.12/"

# Parties utiles à un étudiant. Exclues : API C, nouveautés, installation.
PARTIES = ("tutorial", "library", "reference", "faq", "howto")

# Environ 300 à 400 jetons : le modèle d'embedding en lit 512 au maximum
TAILLE_MAX = 1200
# En dessous, le texte d'une section n'apporte rien (une phrase de liaison).
# Une définition courte est gardée : « Return the sine of x radians. »
TAILLE_MIN = 60
# Certaines définitions réunissent des dizaines de constantes
TAILLE_MAX_SIGNATURE = 300

TITRES = {"h1", "h2", "h3", "h4", "h5", "h6"}
CONTENEURS = {"div", "section", "dd", "ul", "ol", "li", "dl", "blockquote"}


class Passage(BaseModel):
    """Un extrait de la documentation, avec le lien exact vers sa source."""

    titre: str
    url: str
    texte: str


def _texte(element: Tag | NavigableString) -> str:
    """Texte sur une seule ligne, sans espaces superflus."""
    return re.sub(r"\s+", " ", element.get_text()).strip()


def _couper(bloc: str) -> list[str]:
    """Coupe un bloc trop long, si possible à la fin d'une ligne ou d'une phrase."""
    morceaux = []
    while len(bloc) > TAILLE_MAX:
        coupe = max(bloc.rfind("\n", 0, TAILLE_MAX), bloc.rfind(". ", 0, TAILLE_MAX) + 1)
        if coupe < TAILLE_MAX // 2:
            coupe = TAILLE_MAX
        morceaux.append(bloc[:coupe].rstrip())
        # On garde les espaces du début : ils comptent dans du code Python
        bloc = bloc[coupe:].lstrip("\n")
    return [*morceaux, bloc]


class _Decoupeur:
    """Parcourt une page et accumule ses passages dans l'ordre."""

    def __init__(self, url_page: str) -> None:
        self.url_page = url_page
        self.passages: list[Passage] = []

    def _ajouter(
        self, blocs: list[str], titres: list[str], ancre: str, taille_min: int
    ) -> None:
        """Regroupe les blocs en passages de TAILLE_MAX caractères au plus."""
        titre = " > ".join(titres)
        contenu = ""
        morceaux = [m for bloc in blocs for m in _couper(bloc) if m.strip()]
        for morceau in [*morceaux, None]:
            if morceau and len(contenu) + len(morceau) + 2 <= TAILLE_MAX:
                contenu = f"{contenu}\n\n{morceau}" if contenu else morceau
                continue
            if len(contenu) >= taille_min:
                self.passages.append(
                    Passage(titre=titre, url=f"{self.url_page}#{ancre}", texte=contenu)
                )
            contenu = morceau or ""

    def section(
        self, element: Tag, titres: list[str], ancre: str, taille_min: int = TAILLE_MIN
    ) -> None:
        """Traite une section ou une définition, puis ce qu'elle contient."""
        blocs: list[str] = []
        self._parcourir(element, titres, ancre, blocs)
        self._ajouter(blocs, titres, ancre, taille_min)

    def _parcourir(
        self, element: Tag, titres: list[str], ancre: str, blocs: list[str]
    ) -> None:
        for enfant in element.children:
            if isinstance(enfant, NavigableString):
                if texte := _texte(enfant):
                    blocs.append(texte)
            elif enfant.name == "section":
                titre = enfant.find(TITRES)
                nom = [_texte(titre)] if titre else []
                self.section(enfant, titres + nom, enfant.get("id", ancre))
            elif enfant.name in TITRES:
                continue  # déjà dans le titre du passage
            elif enfant.name == "dl" and enfant.find("dt", id=True, recursive=False):
                self._definitions(enfant, titres, ancre)
            elif enfant.name == "pre":
                blocs.append(enfant.get_text().rstrip())
            elif enfant.name in CONTENEURS:
                self._parcourir(enfant, titres, ancre, blocs)
            elif enfant.name == "table":
                lignes = enfant.find_all("tr")
                blocs.append(
                    "\n".join(
                        " | ".join(_texte(c) for c in ligne.find_all(["th", "td"]))
                        for ligne in lignes
                    )
                )
            elif texte := _texte(enfant):
                blocs.append(texte)

    def _definitions(self, liste: Tag, titres: list[str], ancre: str) -> None:
        """Crée un passage par définition. Plusieurs signatures peuvent se suivre."""
        signatures: list[Tag] = []
        for enfant in liste.find_all(["dt", "dd"], recursive=False):
            if enfant.name == "dt":
                signatures.append(enfant)
                continue
            noms = " / ".join(_texte(s) for s in signatures)
            ancres = [s["id"] for s in signatures if s.get("id")]
            self.section(
                enfant,
                [*titres, noms[:TAILLE_MAX_SIGNATURE]],
                ancres[0] if ancres else ancre,
                taille_min=1,
            )
            signatures = []


def decouper_page(html: str, chemin: str) -> list[Passage]:
    """Découpe une page. « chemin » est relatif, par exemple library/json.html."""
    page = BeautifulSoup(html, "html.parser")
    corps = page.find("div", attrs={"role": "main"})
    if corps is None:
        return []
    # Le signe ¶ et les images n'ont pas de sens hors de la page
    for inutile in corps.select("a.headerlink, img, script, style, .toctree-wrapper"):
        inutile.decompose()
    decoupeur = _Decoupeur(URL_BASE + chemin)
    decoupeur.section(corps, [], "")
    return decoupeur.passages


def decouper_documentation(archive: ZipFile) -> list[Passage]:
    """Découpe toutes les pages utiles de l'archive officielle."""
    passages = []
    for nom in sorted(archive.namelist()):
        # Le premier dossier porte le nom de l'archive
        chemin = nom.partition("/")[2]
        utile = chemin == "glossary.html" or chemin.split("/")[0] in PARTIES
        if utile and chemin.endswith(".html"):
            passages += decouper_page(archive.read(nom).decode("utf-8"), chemin)
    return passages
