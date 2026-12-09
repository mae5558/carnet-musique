"""Garde la mémoire du cerveau commune entre le Mac et GitHub (dépôt privé).
  python3 -m moteur.synchro recevoir : prend ce que l'autre a appris et le mélange à ce qu'on sait ici
  python3 -m moteur.synchro envoyer  : mélange puis envoie
Rien n'est jamais écrasé : les mémoires sont réunies (un tirage rejoué reste rejoué, une idée
essayée reste essayée, on garde les réglages qui ont le plus d'essais)."""
import json, os, subprocess, sys
from . import config as C

FICHIERS = ["donnees/experience.json", "donnees/reglages.json", "donnees/idees_inventees.json"]
# (bons_choix.json et decisions/ viennent des vrais tirages : c'est le Mac qui fait foi)


def git(*a, ok=True):
    r = subprocess.run(["git", *a], cwd=C.RACINE, capture_output=True, text=True)
    if ok and r.returncode: raise RuntimeError(f"git {' '.join(a)} : {r.stderr.strip()[:300]}")
    return r


SEUIL_COMPACTER_KO = 100 * 1024     # 100 Mo d'historique pas encore compressé


def compacter(seuil_ko=SEUIL_COMPACTER_KO, racine=None):
    """Chaque envoi ajoute à l'historique une copie de sa mémoire (environ 70 Mo par jour). Jamais compressé,
    l'historique avait rempli le disque du Mac (1,6 Go le 03/12/2026 ; plantages des 17, 19 et 23/11).
    Au-delà du seuil, il compresse tout l'historique (git gc) : aucun commit n'est perdu."""
    racine = racine or C.RACINE
    if not os.path.isdir(os.path.join(racine, ".git")): return False
    r = subprocess.run(["git", "count-objects", "-v"], cwd=racine, capture_output=True, text=True)
    vals = dict(l.split(": ", 1) for l in r.stdout.splitlines() if ": " in l)
    if r.returncode or int(vals.get("size", 0)) < seuil_ko: return False
    g = subprocess.run(["git", "gc", "--quiet"], cwd=racine, capture_output=True, text=True)
    if g.returncode: raise RuntimeError(f"git gc : {g.stderr.strip()[:300]}")
    return True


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
    # réglages : l'épreuve des vrais tirages et le réglage affiché sont tenus par le Mac (on garde leur version la plus
    # récente, même si l'autre a plus de points) ; la recherche gardée est la meilleure des deux dans la fenêtre la plus récente
    a, b = ici(FICHIERS[1], {}), _distant(FICHIERS[1]) or {}
    if b:
        version = lambda r: (r.get("epreuve") or {}).get("version", 0)
        base, autre = (a, b) if version(a) >= version(b) else (b, a)

        def recherche(r):
            x = r.get("recherche") or {}; f = str(x.get("fenetre", "")).split(":")[0]
            return (int(f) if f.isdigit() else -1, x.get("fenetre", ""), x.get("points", -1)) if x.get("reglages") else (-2, "", -1)
        ra, rb = recherche(base), recherche(autre)
        if rb[0] > ra[0] or (rb[:2] == ra[:2] and rb[2] > ra[2]): base["recherche"] = autre["recherche"]
        base["registre"] = {**autre.get("registre", {}), **base.get("registre", {})}   # ce que l'autre a déjà essayé n'est pas refait
        base.setdefault("idees", {})
        for n, d in autre.get("idees", {}).items():
            if n not in base["idees"]: base["idees"][n] = {"essais": d.get("essais", 1), "adoptee": False}
        # chaque machine compte ses propres essais : on garde le compte le plus grand de chacune, puis on additionne
        la, lb = a.get("essais_lieux", {}), b.get("essais_lieux", {})
        base["essais_lieux"] = {k: max(la.get(k, 0), lb.get(k, 0)) for k in set(la) | set(lb)}
        base["essais"] = sum(base["essais_lieux"].values())
        base["journal"] = (autre.get("journal", [])[-10:] + base.get("journal", []))[-40:]
        # un réglage abandonné après l'épreuve des vrais tirages le reste, sur les deux machines
        base["rejetes"] = (base.get("rejetes", []) + [s for s in autre.get("rejetes", []) if s not in base.get("rejetes", [])])[-300:]
        C.ecrire(C.RACINE / FICHIERS[1], base)
    # rangs des idées sur chaque tirage : on réunit
    a, b = ici("donnees/idees_rangs.json", {}), _distant("donnees/idees_rangs.json") or {}
    for n, d in b.items(): a.setdefault(n, {}).update({k: v for k, v in d.items() if k not in a.get(n, {})})
    if b: C.ecrire(C.RACINE / "donnees/idees_rangs.json", a)
    # notes des vrais tirages : on réunit (une note par tirage, la plus complète), dans l'ordre des dates
    a, b = ici("donnees/notes.json", []), _distant("donnees/notes.json") or []
    if b:
        vus = {}
        for n in a + b:
            k = json.dumps(n.get("tirage"))
            if k not in vus or len(json.dumps(n)) > len(json.dumps(vus[k])): vus[k] = n
        jour = lambda n: tuple(reversed(str(n.get("date", "")).split("-")))
        C.ecrire(C.RACINE / "donnees/notes.json", sorted(vus.values(), key=jour))
    restaurer_distants()
    git("reset", "--mixed", "origin/main", ok=False)
    return True


def restaurer_distants():
    """Les fichiers que l'autre machine a créés et qui ne sont pas encore ici (grandes recherches LOTERIE
    rejouées, séries, décisions…) : on les prend AVANT d'envoyer, sinon l'envoi les effacerait."""
    r = git("ls-tree", "-r", "--name-only", "origin/main", "donnees/", ok=False)
    manque = [f for f in r.stdout.splitlines() if f and not (C.RACINE / f).exists()]
    for k in range(0, len(manque), 100):
        git("checkout", "origin/main", "--", *manque[k:k + 100], ok=False)
    return len(manque)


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
