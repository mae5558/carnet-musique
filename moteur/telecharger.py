"""Télécharge l'historique complet sur euro-millions.com (archive par année) et écrit
donnees/tous_tirages.txt et donnees/sequences_site.txt. Les années passées sont gardées en cache."""
import re, sys, time, datetime, subprocess
from . import config as C

sys.path.insert(0, str(C.DOWNLOADS))
CACHE = C.DONNEES / "archive"
CACHE.mkdir(exist_ok=True)
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"


def _page(annee, force=False):
    f = CACHE / f"{annee}.html"
    if f.exists() and not force:
        return f.read_text(errors="replace")
    r = subprocess.run(["curl", "-sL", "--max-time", "60", "-A", UA,
                        f"https://www.euro-millions.com/fr/archive-resultats-{annee}"], capture_output=True, text=True)
    h = r.stdout
    if r.returncode != 0 or "resultBall" not in h:
        raise RuntimeError(f"téléchargement {annee} impossible")
    C.ecrire_texte(f, h)
    time.sleep(1)
    return h


def _tirages(html):
    out = []
    for row in re.split(r"<tr", html):
        b = re.findall(r'class="resultBall ball[^"]*">(\d+)<', row)
        s = re.findall(r'class="resultBall lucky-star[^"]*">(\d+)<', row)
        d = re.search(r"/resultats/(\d\d-\d\d-\d{4})", row)
        if len(b) == 5 and len(s) == 2 and d:
            out.append((d[1], [int(x) for x in b] + [int(x) for x in s]))
    return out


def mettre_a_jour(journal=print):
    """Retourne (liste des tirages, nombre de nouveaux)."""
    avant = {d for d, _ in C.lire_tirages()}
    annee = datetime.date.today().year
    tous = []
    for a in range(annee, 2003, -1):
        force = a >= annee - (1 if datetime.date.today().month == 1 else 0)
        try:
            tous += _tirages(_page(a, force=force))
        except Exception as e:
            journal(f"archive {a} : {e}")
            if (CACHE / f"{a}.html").exists():
                tous += _tirages((CACHE / f"{a}.html").read_text(errors="replace"))
    vus = set(); propre = []
    for d, t in tous:
        if d not in vus:
            vus.add(d); propre.append((d, t))
    propre.sort(key=lambda x: datetime.datetime.strptime(x[0], "%d-%m-%Y"), reverse=True)
    if len(propre) < len(avant):      # téléchargement incomplet : on ne remplace jamais la liste par une liste plus courte
        raise RuntimeError(f"seulement {len(propre)} tirages lus contre {len(avant)} déjà connus : liste gardée telle quelle")
    # écriture sûre : si le disque est plein, l'ancienne liste reste entière (le 19/11 elle avait été vidée)
    C.ecrire_texte(C.TOUS_TIRAGES, "\n".join(f"{d} {' '.join(map(str, t[:5]))} | {' '.join(map(str, t[5:]))}" for d, t in propre) + "\n")
    C.ecrire_texte(C.SEQUENCES, "\n".join(f"{' '.join(map(str, t[:5]))} | {' '.join(map(str, t[5:]))}" for _, t in propre) + "\n")
    nouveaux = [d for d, _ in propre if d not in avant] if avant else []
    journal(f"{len(propre)} tirages, {len(nouveaux)} nouveau(x)")
    return propre, len(nouveaux)


def extra_pour_backtests(tirages=None):
    """Tirages plus récents que la première ligne de sequences.txt de Moon, pour la variable EXTRA
    (le plus récent en premier, séparés par ';')."""
    tirages = tirages or C.tirages_seuls()
    import niches_valid as N  # noqa (chemin ajouté par le pipeline)
    moon = N.parse_sequences(str(C.SEQUENCES_MOON))
    top = list(moon[0]) if moon else None
    out = []
    for t in tirages:
        if t == top:
            break
        out.append(" ".join(map(str, t)))
    return ";".join(out)


if __name__ == "__main__":
    mettre_a_jour()
