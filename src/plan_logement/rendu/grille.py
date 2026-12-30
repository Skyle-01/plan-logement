"""Calque "grille" du plan : un trait par metre et les axes de l'immeuble, pour comparer le dessin au scan dans Inkscape."""
import math

from plan_logement.donnees.axes import m_x, m_y, px_x, px_y
from plan_logement.modele.plan import Plan
from plan_logement.rendu.svg import GRIS_FONCE, f, indenter, layer


def grille_layer(plan: Plan, axes: dict[str, dict[str, float]]) -> str:
    """Calque Inkscape "grille", masque (display:none) : un trait fin tous les metres depuis l'origine du JSON,
    et les axes de l'immeuble (cle axes_immeuble) en trait mixte avec leur nom, pour comparer le dessin au scan. Couvre le contour du plan (metres entiers au-dela).
    Un axe de l'immeuble absent de `axes` arrete le programme."""
    immeuble = {direction: plan.axes_immeuble.get(direction, []) for direction in ("x", "y")}
    absents = [f"{direction} {nom}" for direction in ("x", "y") for nom in immeuble[direction] if nom not in axes[direction]]
    if absents:
        raise SystemExit(f"axes : axe de l'immeuble absent ({', '.join(absents)}) : le calque grille trace les axes de la cle axes_immeuble (docs/donnees.md)")
    xs = [round(m_x(x), 4) for x, _ in plan.contour]  # au 0,1 mm, la precision des coordonnees : un bord a un metre entier n'ajoute pas un metre
    ys = [round(m_y(y), 4) for _, y in plan.contour]
    ouest, est, sud, nord = math.floor(min(xs)), math.ceil(max(xs)), math.floor(min(ys)), math.ceil(max(ys))

    x0, x1, y0, y1 = px_x(ouest), px_x(est), px_y(sud), px_y(nord)
    fin = 'style="stroke:#cccccc;stroke-width:0.2"'
    traits = [f'<line x1="{f(px_x(k))}" y1="{f(y0)}" x2="{f(px_x(k))}" y2="{f(y1)}" {fin} />' for k in range(ouest, est + 1)]
    traits += [f'<line x1="{f(x0)}" y1="{f(px_y(k))}" x2="{f(x1)}" y2="{f(px_y(k))}" {fin} />' for k in range(sud, nord + 1)]
    mixte = f'style="stroke:{GRIS_FONCE};stroke-width:0.4;stroke-dasharray:6,1.5,1,1.5"'
    texte = f'style="font-size:4px;font-family:sans-serif;text-anchor:middle;fill:{GRIS_FONCE}"'
    for nom in immeuble["x"]:
        x = px_x(axes["x"][nom])
        traits.append(f'<line x1="{f(x)}" y1="{f(y0 + 8)}" x2="{f(x)}" y2="{f(y1)}" {mixte} /><text x="{f(x)}" y="{f(y0 + 12)}" {texte}>{nom}</text>')
    for nom in immeuble["y"]:
        y = px_y(axes["y"][nom])
        traits.append(f'<line x1="{f(x0 - 8)}" y1="{f(y)}" x2="{f(x1)}" y2="{f(y)}" {mixte} /><text x="{f(x0 - 11)}" y="{f(y + 1.4)}" {texte}>{nom}</text>')
    return layer("grille", "grille", indenter(t for t in traits), masque=True)
