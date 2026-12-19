"""Chemins et réglages du site Tirages. Aucun programme de ~/Downloads n'est modifié :
ils sont lancés tels quels, avec un fichier de tirages à part (sequences_site.txt)."""
import os
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
DONNEES = RACINE / "donnees"
# sur le Mac : les programmes de Moon dans ~/Downloads. En ligne : leur copie dans programmes/
DOWNLOADS = Path(os.environ["TIRAGES_PROGRAMMES"]).resolve() if os.environ.get("TIRAGES_PROGRAMMES") else Path.home() / "Downloads"
LIEU = os.environ.get("TIRAGES_LIEU", "M")      # M = Mac, G = GitHub
BACKTESTS = DOWNLOADS / "backtests"

TOUS_TIRAGES = DONNEES / "tous_tirages.txt"      # date n1..n5 | e1 e2, le plus récent en premier
SEQUENCES = DONNEES / "sequences_site.txt"        # même format que sequences.txt de Moon
SEQUENCES_MOON = DOWNLOADS / "sequences.txt"      # jamais modifié
CACHE_GRILLES = DOWNLOADS / "cache_grilles.json"

ETAT = DONNEES / "etat.json"
RESULTAT = DONNEES / "resultat.json"
BILAN = DONNEES / "bilan.json"
POIDS = DONNEES / "poids.json"
HISTORIQUE = DONNEES / "historique.json"          # un résultat gardé par tirage visé
TRUC_ETAT = DONNEES / "truc_regles.json"
RUNS = DONNEES / "runs"

POS = ["n1", "n2", "n3", "n4", "n5", "e1", "e2"]
DOMAINES = [range(1, 51)] * 5 + [range(1, 13)] * 2

# combien de tests par source (mode rapide / complet)
MODES = {
    "leger":   {"survie": 0,  "explorer": 12, "nc_cibles": [],        "loterie_series": 1, "truc_tailles_max": 0},
    "rapide":  {"survie": 6,  "explorer": 12, "nc_cibles": [3],       "loterie_series": 2, "truc_tailles_max": 10},
    "complet": {"survie": 20, "explorer": 40, "nc_cibles": [1, 2, 3], "loterie_series": 4, "truc_tailles_max": 24},
}

PYTHON = os.environ.get("TIRAGES_PYTHON", "python3")

for d in (DONNEES, RUNS):
    d.mkdir(parents=True, exist_ok=True)


def lire_tirages():
    """[(date, [n1..n5, e1, e2]), ...] le plus récent en premier."""
    out = []
    if not TOUS_TIRAGES.exists():
        return out
    for l in TOUS_TIRAGES.read_text().splitlines():
        p = l.replace("|", " ").split()
        if len(p) == 8:
            out.append((p[0], [int(x) for x in p[1:]]))
    return out


def tirages_seuls():
    return [t for _, t in lire_tirages()]


def cle(t):
    return "-".join(map(str, t))


def texte(t):
    return " ".join(map(str, t[:5])) + " - " + " ".join(map(str, t[5:]))


def charger(path, defaut):
    import json
    try:
        return json.loads(Path(path).read_text())
    except Exception:
        return defaut


def ecrire(path, obj):
    import json
    ecrire_texte(path, json.dumps(obj, ensure_ascii=False, indent=1))


def ecrire_texte(path, texte):
    """Écrit d'abord un fichier provisoire, puis le met à la place de l'ancien : si l'écriture échoue
    (disque plein), l'ancien fichier reste entier et le provisoire est effacé.
    Un provisoire par processus et par fil : plusieurs écritures en même temps ne se gênent plus."""
    import threading
    tmp = Path(f"{path}.{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        tmp.write_text(texte)
        tmp.replace(path)
    except BaseException as ex:
        try: tmp.unlink()
        except OSError: pass
        if isinstance(ex, OSError) and not ex.filename: ex.filename = str(path)    # le journal dira quel fichier n'a pas pu être écrit
        raise
