"""Export d'un SVG en PNG ou en PDF : rendu par Edge sans fenetre (Windows), puis, pour un PNG, conversion Pillow en RGBA a 300 PPP.

Le fichier que doit ecrire Edge est supprime avant chaque rendu, puis attendu jusqu'a DELAI_S secondes (le lanceur d'Edge peut rendre la main avant la fin
du rendu) ; son absence apres l'attente arrete le programme : un rendu ancien ne passe jamais pour celui de cette fois.
Un Edge qui ne rend pas la main apres DELAI_S secondes arrete le programme : seul le processus lance est arrete, un processus fils d'Edge peut rester
et verrouiller le profil de TRAVAIL au lancement suivant (suppose, jamais observe).
"""
import math
import re
import subprocess
import tempfile
import time
from pathlib import Path

from PIL import Image

EDGE_POSSIBLES = tuple(Path(dossier) / r"Microsoft\Edge\Application\msedge.exe" for dossier in (r"C:\Program Files (x86)", r"C:\Program Files"))
EDGE = next((chemin for chemin in EDGE_POSSIBLES if chemin.is_file()), EDGE_POSSIBLES[0])
TRAVAIL = Path(tempfile.gettempdir()) / "plan-logement-rendu"  # fichiers intermediaires : page HTML, rendu et profil d'Edge, SVG qui ne sont pas gardes
DELAI_S = 60  # attente maximale du fichier que doit ecrire Edge
PAS_S = 0.5  # intervalle entre deux lectures de la taille du fichier
LARGEUR_PNG = 5334  # px
ZONE_IMAGE_MM = (396.0, 273.0)  # largeur et hauteur de la zone d'une image dans le cadre d'une page du dossier de devis (A3 paysage)
VIEWBOX = re.compile(r'viewBox="-?[\d.]+ -?[\d.]+ ([\d.]+) ([\d.]+)"')  # l'origine suit le cadre du plan et la terrasse qui depasse a sa gauche
ZONE_PDF_MM = (400.0, 277.0)  # largeur et hauteur du cadre du PDF a l'echelle, a 10 mm du bord d'une page A3 paysage
PAGE_PDF = re.compile(rb"/Type\s*/Page\b")  # un objet page d'un PDF ecrit par Edge (pas l'objet /Pages, qui les liste). Edge ecrit ces objets en clair ; s'il les compressait un jour, le compte tomberait a 0 et l'ATTENTION sortirait a chaque dossier


def taille_page(svg: Path) -> tuple[float, float]:
    """Largeur et hauteur du viewBox du SVG (unites de la page)."""
    trouve = VIEWBOX.search(svg.read_text(encoding="utf-8"))
    if trouve is None:
        raise SystemExit(f"{svg} : viewBox introuvable")
    return float(trouve.group(1)), float(trouve.group(2))


def attendre_fichier(fichier: Path) -> bool:
    """Attend que `fichier` existe et garde la meme taille entre deux lectures (un PDF peut etre ecrit en plusieurs fois). Faux apres DELAI_S secondes."""
    fin = time.monotonic() + DELAI_S
    taille = -1
    while time.monotonic() < fin:
        lue = fichier.stat().st_size if fichier.is_file() else -1
        if lue > 0 and lue == taille:
            return True
        taille = lue
        time.sleep(PAS_S)
    return False


def rendre(html: str, sortie: Path, *options: str) -> None:
    """Fait rendre la page HTML par Edge, qui ecrit `sortie` (options : la capture d'ecran ou l'impression). Arrete le programme si Edge n'ecrit rien apres l'attente."""
    if not EDGE.is_file():
        raise SystemExit(f"Edge introuvable : {EDGE} (emplacements cherches : {' et '.join(str(chemin) for chemin in EDGE_POSSIBLES)})")
    TRAVAIL.mkdir(parents=True, exist_ok=True)
    page = TRAVAIL / "page.html"
    page.write_text(html, encoding="utf-8")
    sortie.unlink(missing_ok=True)
    try:
        subprocess.run([str(EDGE), "--headless=new", "--disable-gpu", f"--user-data-dir={TRAVAIL / 'edge-profile'}", *options, page.as_uri()], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=DELAI_S)
    except subprocess.TimeoutExpired:
        raise SystemExit(f"Edge n'a pas rendu la main apres {DELAI_S} s : {sortie}")
    if not attendre_fichier(sortie):
        raise SystemExit(f"Edge n'a pas produit {sortie}")


def exporter_png(svg: Path, png: Path) -> None:
    """PNG de LARGEUR_PNG px de large, fond transparent, 300 PPP ; la hauteur suit le rapport largeur / hauteur du viewBox (le plan futur a des bandes de plus sous le plan)."""
    largeur, hauteur = taille_page(svg)
    hauteur_px = math.ceil(LARGEUR_PNG * hauteur / largeur)
    rendu = TRAVAIL / "rendu.png"
    html = f'<html><body style="margin:0;"><img src="{svg.resolve().as_uri()}" style="width:{LARGEUR_PNG}px;display:block"></body></html>'
    rendre(html, rendu, "--hide-scrollbars", f"--screenshot={rendu}", f"--window-size={LARGEUR_PNG},{hauteur_px}", "--default-background-color=00000000")
    Image.open(rendu).convert("RGBA").save(png, dpi=(300, 300))
    controle = Image.open(png)
    print(png, controle.mode, controle.size, controle.info.get("dpi"), "alpha coin bas-gauche:", controle.getpixel((5, controle.height - 3))[3])


def dimensions_mm(largeur: float, hauteur: float, px_par_m: float, echelle: int) -> tuple[float, float]:
    """Largeur et hauteur (mm) sur le papier d'une page de `largeur` x `hauteur` (unites de la page) a l'echelle 1/echelle."""
    largeur_mm = largeur / px_par_m * 1000 / echelle  # longueur du plan en m, divisee par l'echelle (1/50 : 1 m du plan = 20 mm)
    return largeur_mm, largeur_mm * hauteur / largeur


def echelle_qui_tient(largeur: float, hauteur: float, px_par_m: float, echelles: tuple[int, ...]) -> int:
    """La premiere des `echelles` (1/echelle) a laquelle la page tient dans le cadre du PDF (ZONE_PDF_MM) ; aucune arrete le programme."""
    for echelle in echelles:
        largeur_mm, hauteur_mm = dimensions_mm(largeur, hauteur, px_par_m, echelle)
        if largeur_mm <= ZONE_PDF_MM[0] and hauteur_mm <= ZONE_PDF_MM[1]:
            return echelle
    raise SystemExit(f"la page de {largeur} x {hauteur} ne tient sur A3 a aucune des echelles {', '.join(f'1/{e}' for e in echelles)}")


def exporter_pdf(svg: Path, pdf: Path, px_par_m: float, echelle: int) -> None:
    """PDF A3 paysage d'une page, fond blanc, cadre a 10 mm du bord, plan centre a l'echelle 1/echelle. px_par_m : echelle du dessin (px par metre)."""
    largeur_mm, hauteur_mm = dimensions_mm(*taille_page(svg), px_par_m, echelle)
    html = f"""<html><head><style>@page{{size:420mm 297mm;margin:0}}html,body{{margin:0;width:420mm;height:297mm;overflow:hidden;background:#fff}}</style></head><body>
<div style="position:absolute;left:10mm;top:10mm;right:10mm;bottom:10mm;border:0.5mm solid #000"></div>
<img src="{svg.resolve().as_uri()}" style="position:absolute;left:{(420 - largeur_mm) / 2:.3f}mm;top:{(297 - hauteur_mm) / 2:.3f}mm;width:{largeur_mm:.3f}mm">
</body></html>
"""
    rendre(html, pdf, "--no-pdf-header-footer", f"--print-to-pdf={pdf}")
    print("ecrit", pdf)


def exporter_dossier(pages: list[str | Path], plans: list[Path], pdf: Path) -> None:
    """PDF A3 paysage, une page par element de pages, dans l'ordre : un texte (du HTML, voir rendu/notice.py) ou un PNG.
    Fond blanc, cadre a 10 mm du bord, sans echelle (les cotes sont dans le dessin). Chaque PNG de plan est ajuste a la zone des images (object-fit:contain)
    et cale en bas, centre : la legende du plan touche le bas du cadre. Tous les plans ont la meme hauteur de page (BANDE_SOUS_PLAN de generation.py, la page
    s'elargit a gauche pour la vue terrasse) et la hauteur de la zone les limite (tant que son rapport largeur / hauteur
    reste sous celui de la zone, 1,45) : le dessin a exactement la meme taille d'une page a l'autre. Une autre image (la vue 3D) est ajustee a la zone et centree.
    Une page de texte garde 22 mm libres en haut et en bas ; un texte plus long agrandit sa page, donc en ajoute une au PDF : le dossier a alors plus
    de pages que d'elements, ce qu'un ATTENTION signale (le PDF est ecrit quand meme)."""
    zone_l, zone_h = ZONE_IMAGE_MM
    style = (
        "@page{size:420mm 297mm;margin:0}html,body{margin:0;background:#fff;font-family:Arial,sans-serif}"
        ".page{position:relative;width:420mm;height:297mm;overflow:hidden;page-break-after:always;box-sizing:border-box}.page:last-child{page-break-after:auto}"
        ".page.de-texte{height:auto;min-height:297mm;overflow:visible;padding:22mm 25mm}"
        ".cadre{position:absolute;left:10mm;top:10mm;right:10mm;bottom:10mm;border:0.5mm solid #000}"
        f".plan{{position:absolute;left:12mm;top:12mm;width:{zone_l}mm;height:{zone_h}mm;object-fit:contain}}.en-bas{{object-position:50% 100%}}"
        ".texte{font-size:4.6mm;line-height:1.35}"
        "h1{font-size:9mm;margin:0 0 5mm}h2{font-size:6mm;margin:7mm 0 2mm}p{margin:0 0 2mm}ul{margin:0;padding-left:6mm}li{margin-bottom:1.5mm}"
    )
    pdf = pdf.resolve()  # Edge lit un chemin relatif depuis son propre dossier, pas depuis celui du programme
    def image(png: Path) -> str:
        classes = "plan en-bas" if png in plans else "plan"
        return f'<img class="{classes}" src="{png.resolve().as_uri()}">'

    html = [
        f'<div class="page"><div class="cadre"></div>{image(page)}</div>' if isinstance(page, Path)
        else f'<div class="page de-texte"><div class="cadre"></div><div class="texte">{page}</div></div>'
        for page in pages
    ]
    rendre(f"<html><head><style>{style}</style></head><body>{''.join(html)}</body></html>", pdf, "--no-pdf-header-footer", f"--print-to-pdf={pdf}")
    nombre = len(PAGE_PDF.findall(pdf.read_bytes()))
    if nombre != len(pages):
        print(f"ATTENTION : {pdf.name} a {nombre} pages pour {len(pages)} attendues : une page de texte deborde (couper son texte par une ligne ---)")
    print("ecrit", pdf)
