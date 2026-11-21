"""TEST TRUC : règles « taille(s) de table + places », bonnes à la suite (top 4 strict).
Les règles vivantes sont gardées dans donnees/truc_regles.json avec leur série d'affilée.
À chaque nouveau tirage : une règle dont le bon chiffre n'était pas dans son top 4 est retirée,
les autres gagnent 1. Pour la cible suivante on recalcule les tables (une_cible.py de Moon,
lancé tel quel) seulement pour les tailles encore utiles."""
import json, math, os, re, subprocess
from concurrent.futures import ThreadPoolExecutor
from . import config as C

PLACES = [(k,) for k in range(1, 11)] + [(k, k + 1) for k in range(1, 10)] + [(k, k + 1, k + 2) for k in range(1, 9)]
GARDEES_MOON = [("n5", (1000,), (5, 6, 7)), ("n5", (350, 3500), (6,))]


def nom(r):
    return "+".join(map(str, r["tailles"])) + ", place" + ("s " if len(r["places"]) > 1 else " ") + " ".join(map(str, r["places"]))


def _charger(dossier, s):
    F = []
    for i in range(4):
        f = dossier / f"apres_{s}_{i}.json"
        if not f.exists(): return None
        F += json.loads(f.read_text())["essais"][0]["moyennes"]
    return F


def _cle(F, pl, p):
    c0 = sum(pl) / len(pl); ps = set(pl); cle = [0.0] * 10
    for f in F:
        for x, a in f[str(p)].items():
            x = int(x); cle[x] -= abs(a - c0) / 1000
            if math.floor(a + 0.5) in ps: cle[x] += 1
    return cle


def ordre(dossier, tailles, places, p, memo):
    cl = [0.0] * 10
    for s in tailles:
        if s not in memo:
            memo[s] = _charger(dossier, s)
        if memo[s] is None: return None
        c = _cle(memo[s], tuple(places), p); cl = [cl[x] + c[x] for x in range(10)]
    return sorted(range(10), key=lambda x: cl[x], reverse=True)


def etat():
    return C.charger(C.TRUC_ETAT, None)


def initialiser(journal=print):
    """Première fois : règles validées de ~/Downloads/backtests (5 d'affilée et plus, plus celles
    gardées par Moon), avec leur prédiction pour le tirage d'après 7 13 (fichiers apres713_*)."""
    regles = []
    f = C.BACKTESTS / "val713_validees.txt"
    if f.exists():
        for l in f.read_text().splitlines():
            m = re.match(r"(\w\d) (\S+) p(\d+) \| (\d+) cibles", l)
            if m and int(m[4]) >= 5:
                regles.append({"pos": m[1], "tailles": [int(x) for x in m[2].split("+")],
                               "places": [int(x) for x in m[3]], "serie": int(m[4])})
    for p, t, pl in GARDEES_MOON:
        if not any(r["pos"] == p and tuple(r["tailles"]) == t and tuple(r["places"]) == pl for r in regles):
            regles.append({"pos": p, "tailles": list(t), "places": list(pl), "serie": 4})
    # prédictions pour la cible « après 7 13 » depuis les fichiers existants
    d = C.RUNS / "truc" / "7-13-37-47-49-7-11"; d.mkdir(parents=True, exist_ok=True)
    for f in C.BACKTESTS.glob("apres713_*.json"):
        m = re.match(r"apres713_(\d+)_(\d)\.json", f.name)
        if m and not (d / f"apres_{m[1]}_{m[2]}.json").exists():
            os.link(f, d / f"apres_{m[1]}_{m[2]}.json")
    # au plus 3000 règles par position (les plus longues séries), sinon le fichier devient énorme
    par_pos = {}
    for r in sorted(regles, key=lambda r: -r["serie"]):
        par_pos.setdefault(r["pos"], [])
        if len(par_pos[r["pos"]]) < 3000: par_pos[r["pos"]].append(r)
    regles = [r for p in C.POS for r in par_pos.get(p, [])]
    memo = {}
    for r in regles:
        r["pred"] = ordre(d, r["tailles"], r["places"], C.POS.index(r["pos"]), memo)
    e = {"apres": "7-13-37-47-49-7-11", "regles": [r for r in regles if r["pred"]], "evalues": []}
    C.ecrire(C.TRUC_ETAT, e)
    journal(f"TEST TRUC : {len(e['regles'])} règles chargées")
    return e


def evaluer(e, tirage, journal=print):
    """Le tirage `tirage` est sorti après e['apres'] : on retire les règles ratées."""
    bons, rates = [], []; gardees = []
    for r in e["regles"]:
        if not r.get("pred"):          # elle n'avait rien prédit (ses tables n'étaient pas calculées) : ni bonne ni ratée
            gardees.append(r); continue
        u = tirage[C.POS.index(r["pos"])] % 10
        txt = f"{r['pos']} : {nom(r)} → {' '.join(map(str, r['pred'][:7]))}"
        if u in r["pred"][:4]:
            r["serie"] += 1; gardees.append(r); bons.append(txt + f" ({r['serie']} d'affilée)")
        else:
            rates.append(txt)
    e["regles"] = gardees; e["evalues"].append(C.cle(tirage))
    journal(f"TEST TRUC : {len(bons)} règles bonnes, {len(rates)} retirées")
    return bons, rates


def tailles_utiles(e, maxi):
    """Les tailles à calculer, en privilégiant les règles aux plus longues séries."""
    tailles = set()
    for r in sorted(e["regles"], key=lambda r: -r["serie"]):
        nouv = tailles | set(r["tailles"])
        if len(nouv) <= maxi: tailles = nouv
    return sorted(tailles)


def preparer(e, apres, extra, maxi, journal=print, paralleles=4):
    """Calcule les tables pour la cible qui suit `apres` (clé) et met à jour les prédictions."""
    d = C.RUNS / "truc" / apres; d.mkdir(parents=True, exist_ok=True)
    tailles = tailles_utiles(e, maxi)
    env = dict(os.environ, EXTRA=extra); env.pop("DEPUIS", None)
    todo = [(s, i) for s in tailles for i in range(4) if not (d / f"apres_{s}_{i}.json").exists()]
    journal(f"TEST TRUC : {len(todo)} tables à calculer ({len(tailles)} tailles)")
    def un(si):
        s, i = si
        subprocess.run([C.PYTHON, str(C.BACKTESTS / "une_cible.py"), "-1", str(5000 + i), "1",
                        str(d / f"apres_{s}_{i}.json"), str(s), str(s)],
                       cwd=C.BACKTESTS, env=env, capture_output=True, text=True)
        journal(f"TEST TRUC : taille {s} essai {i} fini")
    with ThreadPoolExecutor(paralleles) as ex:
        list(ex.map(un, todo))
    memo = {}
    for r in e["regles"]:
        r["pred"] = ordre(d, r["tailles"], r["places"], C.POS.index(r["pos"]), memo) if set(r["tailles"]) <= set(tailles) else None
    e["apres"] = apres
    C.ecrire(C.TRUC_ETAT, e)
    return e


def source(e):
    """Pour la synthèse : par position, vote des règles vivantes (pondéré par la série) et meilleure règle."""
    out = {}
    for p in C.POS:
        rs = [r for r in e["regles"] if r["pos"] == p and r["pred"]]
        if not rs: out[p] = None; continue
        cnt = {}
        for r in rs:
            for x in r["pred"][:4]: cnt[x] = cnt.get(x, 0) + r["serie"]
        best = max(rs, key=lambda r: r["serie"])
        out[p] = {"comptes": cnt, "regles": len(rs), "meilleure": {"nom": nom(best), "serie": best["serie"], "ordre": best["pred"][:7]},
                  "serie_max": best["serie"]}
    return out
