"""Garde la mémoire du cerveau commune entre le Mac et GitHub (dépôt privé).
  python3 -m moteur.synchro recevoir : prend ce que l'autre a appris et le mélange à ce qu'on sait ici
  python3 -m moteur.synchro envoyer  : mélange puis envoie
Rien n'est jamais écrasé : les mémoires sont réunies (un tirage rejoué reste rejoué, une idée
essayée reste essayée, on garde les réglages qui ont le plus d'essais)."""
import json, subprocess, sys
from . import config as C

FICHIERS = ["donnees/experience.json", "donnees/reglages.json", "donnees/idees_inventees.json"]
# (bons_choix.json et decisions/ viennent des vrais tirages : c'est le Mac qui fait foi)


def git(*a, ok=True):
    r = subprocess.run(["git", *a], cwd=C.RACINE, capture_output=True, text=True)
    if ok and r.returncode: raise RuntimeError(f"git {' '.join(a)} : {r.stderr.strip()[:300]}")
    return r


def _distant(f):
    r = git("show", f"origin/main:{f}", ok=False)
    try: return json.loads(r.stdout) if r.returncode == 0 else None
    except Exception: return None


def melanger():
    """Réunit la mémoire d'ici et celle du dépôt."""
    if git("fetch", "origin", "main", ok=False).returncode: return False
    ici = lambda f, d: C.charger(C.RACINE / f, d)
    # mémoire des tirages rejoués : on réunit, et pour un même tirage on garde la fiche la plus complète
    a, b = ici(FICHIERS[0], {}), _distant(FICHIERS[0]) or {}
    for k, e in b.items():
        if k not in a or len(json.dumps(e)) > len(json.dumps(a[k])): a[k] = e
    C.ecrire(C.RACINE / FICHIERS[0], a)
    # idées inventées : on réunit par nom
    a, b = ici(FICHIERS[2], []), _distant(FICHIERS[2]) or []
    noms = {s["nom"] for s in a}
    C.ecrire(C.RACINE / FICHIERS[2], a + [s for s in b if s["nom"] not in noms])
    # réglages : on garde ceux qui ont le plus d'essais, et la liste de toutes les idées déjà essayées
    a, b = ici(FICHIERS[1], {}), _distant(FICHIERS[1]) or {}
    if b:
        base, autre = (a, b) if a.get("essais", 0) >= b.get("essais", 0) else (b, a)
        base.setdefault("idees", {})
        for n, d in autre.get("idees", {}).items():
            if n not in base["idees"]: base["idees"][n] = {"essais": d.get("essais", 1), "adoptee": False}
        base["essais"] = max(a.get("essais", 0), b.get("essais", 0)) + min(a.get("essais", 0), b.get("essais", 0)) // 2
        base["journal"] = (autre.get("journal", [])[-10:] + base.get("journal", []))[-40:]
        C.ecrire(C.RACINE / FICHIERS[1], base)
    # rangs des idées sur chaque tirage : on réunit
    a, b = ici("donnees/idees_rangs.json", {}), _distant("donnees/idees_rangs.json") or {}
    for n, d in b.items(): a.setdefault(n, {}).update({k: v for k, v in d.items() if k not in a.get(n, {})})
    if b: C.ecrire(C.RACINE / "donnees/idees_rangs.json", a)
    git("reset", "--mixed", "origin/main", ok=False)
    return True


def recevoir():
    if not (C.RACINE / ".git").exists(): return False
    ok = melanger()
    if ok:
        from . import cerveau
        cerveau.P.update(C.charger(cerveau.REGLAGES, {}).get("meilleur", {}))
        cerveau.apprendre()
    return ok


def envoyer():
    if not (C.RACINE / ".git").exists(): return False
    for essai in range(2):
        if not melanger(): return False
        git("add", "-A")
        if git("diff", "--cached", "--quiet", ok=False).returncode == 0: return True
        git("commit", "-m", f"le cerveau a travaillé ({C.LIEU})")
        if git("push", "origin", "HEAD:main", ok=False).returncode == 0: return True
    return False


if __name__ == "__main__":
    print({"recevoir": recevoir, "envoyer": envoyer}[sys.argv[1]]())
