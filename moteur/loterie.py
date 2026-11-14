"""Test LOTERIE : méthodes façon loterieplus.
On prend 1 ou 2 valeurs d'un tirage récent (src tirages avant la cible), on les cherche dans
l'historique du plus récent au plus ancien, on prend le k-ième résultat, on décale de dec tirages,
on lit une valeur (n1..e2). Elle doit être le numéro EXACT d'une place de la cible, ou sortir
n'importe où. Une méthode est gardée si elle a eu bon N fois d'affilée depuis la cible la plus
récente, sans trou. On ne garde que les numéros exacts (5 d'affilée ou plus) ; les unités à 4+
sont gardées à part, avec moins de poids."""
import itertools, collections
from . import config as C

SERIES = [  # (src_min, src_max, k_min, k_max, dec_max, dec_min, types)
    (1, 8, 1, 60, 8, 0, "sp"),
    (9, 20, 1, 80, 12, 0, "sp"),
    (1, 20, 61, 150, 12, 0, "sp"),
    (1, 20, 1, 150, 20, 13, "sp"),
]
NCIB = 60


class Moteur:
    def __init__(self, D):
        self.D = D
        self.S5 = [set(d[:5]) for d in D]
        self.S2 = [set(d[5:]) for d in D]
        self.RES = {}

    def res(self, s, q, kmax):
        key = (s, q)
        r = self.RES.get(key)
        if r is None or (r[1] < kmax and not r[2]):
            nums = [self.D[s][p] for p in q if p < 5]; ets = [self.D[s][p] for p in q if p >= 5]
            out = []; complet = True
            for i in range(s + 1, len(self.D)):
                if all(x in self.S5[i] for x in nums) and all(x in self.S2[i] for x in ets):
                    out.append(i)
                    if len(out) == kmax: complet = False; break
            r = (out, kmax, complet); self.RES[key] = r
        return r[0]

    def rr(self, t, q, k, dec, kmax):
        r = self.res(t + q[0], q[1], kmax)
        if len(r) < k: return None
        i = r[k - 1] + dec
        return i if t < i < len(self.D) else None

    def chercher(self, serie, min_exact=5, min_unite=4, exclure=frozenset(), min_diz=99):
        s0, s1, k0, k1, dmax, dmin, types = serie
        D = self.D; S5 = self.S5
        Q = []
        for src in range(s0, s1 + 1):
            if "s" in types: Q += [(src, (i,)) for i in range(7)]
            if "p" in types: Q += [(src, c) for c in itertools.combinations(range(7), 2)]
        DECS = [d for d in range(-dmax, dmax + 1) if abs(d) >= dmin]
        out = []
        for q in Q:
            for k in range(k0, k1 + 1):
                for dec in DECS:
                    r0 = self.rr(0, q, k, dec, k1)
                    if r0 is None: continue
                    for a in range(7):
                        key = (q, k, dec, a)
                        if key in exclure: continue
                        v0 = D[r0][a]
                        cibles = [("x", c) for c in range(7) if D[0][c] == v0 and (c >= 5) == (a >= 5)]
                        if a < 5 and v0 in S5[0]: cibles.append(("d", -1))
                        cibles += [("u", c) for c in range(7) if (c >= 5) == (a >= 5) and D[0][c] % 10 == v0 % 10 and D[0][c] != v0]
                        if min_diz < 99 and a < 5:
                            cibles += [("z", c) for c in range(5) if D[0][c] // 10 == v0 // 10 and D[0][c] != v0]
                        for typ, c in cibles:
                            n = 1
                            for t in range(1, NCIB):
                                r = self.rr(t, q, k, dec, k1)
                                if r is None: break
                                v = D[r][a]
                                ok = (v in S5[t]) if typ == "d" else (v == D[t][c] if typ == "x" else (v // 10 == D[t][c] // 10 if typ == "z" else v % 10 == D[t][c] % 10))
                                if ok: n += 1
                                else: break
                            if (typ == "u" and n >= min_unite) or (typ == "z" and n >= min_diz) or (typ in "xd" and n >= min_exact):
                                # prédiction pour la prochaine cible
                                r = self.res(q[0] - 1, q[1], k1); pred = None
                                if len(r) >= k:
                                    i = r[k - 1] + dec
                                    if -1 < i < len(D): pred = D[i][a]
                                if pred is None: continue
                                if typ != "d" and c >= 5 and pred > 12: continue
                                out.append({"q": [q[0], list(q[1])], "k": k, "dec": dec, "a": a,
                                            "type": typ, "pos": None if typ == "d" else C.POS[c],
                                            "n": n, "pred": pred})
        return out


def resumer(methodes):
    """exact : pos -> {numéro: {n_max, methodes}} ; libre : {numéro: ...} ; unite : pos -> {u: ...}"""
    exact = {p: {} for p in C.POS}; libre = {}; unite = {p: {} for p in C.POS}; diz = {p: {} for p in C.POS}
    vus = set()
    for m in methodes:
        key = (tuple(m["q"][1]), m["q"][0], m["k"], m["dec"], m["a"], m["type"], m["pos"])
        if key in vus: continue
        vus.add(key)
        if m["type"] == "d": d = libre; k = m["pred"]
        elif m["type"] == "x": d = exact[m["pos"]]; k = m["pred"]
        elif m["type"] == "z": d = diz[m["pos"]]; k = m["pred"] // 10
        else: d = unite[m["pos"]]; k = m["pred"] % 10
        e = d.setdefault(str(k), {"n_max": 0, "methodes": 0})
        e["n_max"] = max(e["n_max"], m["n"]); e["methodes"] += 1
    return {"exact": exact, "libre": libre, "unite": unite, "dizaine": diz}


GRANDE = {"src": 30, "kmax": 250, "dec": 30}
REGLAGES = "jusqu'à 30 tirages en arrière, jusqu'au 250e résultat, décalage jusqu'à 30 tirages, 1 ou 2 valeurs cherchées"
DOSSIER = C.DONNEES / "series"
DOSSIER.mkdir(exist_ok=True)


def _morceau(arg):
    """Un morceau de la grande recherche (pour la lancer en parallèle)."""
    a, b = arg
    D = C.tirages_seuls()
    return Moteur(D).chercher((a, b, 1, GRANDE["kmax"], GRANDE["dec"], 0, "sp"), min_exact=5, min_unite=99)


def series():
    """Toutes les séries enregistrées, la plus récente en premier."""
    out = []
    for f in DOSSIER.glob("serie_*.json"):
        s = C.charger(f, None)
        if s: out.append(s)
    return sorted(out, key=lambda s: -s["numero"])


def calculer(D, nb_series=4, journal=print):
    """Grande recherche (une série) pour le tirage qui suit D[0]. Si la série existe déjà
    pour ce tirage, on la reprend ; sinon on la calcule et on lui donne le numéro suivant."""
    from concurrent.futures import ProcessPoolExecutor
    cle = C.cle(D[0])
    for s in series():
        if s["apres_cle"] == cle:
            journal(f"LOTERIE : série {s['numero']} déjà calculée pour ce tirage")
            r = dict(s["resume"]); r["nb_methodes"] = s["nb_methodes"]; r["serie"] = s["numero"]
            return r
    deja = series()
    numero = (deja[0]["numero"] + 1) if deja else 14
    journal(f"LOTERIE : calcul de la série {numero}")
    morceaux = [(a, min(a + 5, GRANDE["src"])) for a in range(1, GRANDE["src"] + 1, 6)]
    tous = []
    with ProcessPoolExecutor(min(4, len(morceaux))) as ex:
        for res in ex.map(_morceau, morceaux):
            tous += res
    r = resumer(tous)
    import time
    C.ecrire(DOSSIER / f"serie_{numero}.json", {
        "numero": numero, "apres": D[0], "apres_cle": cle, "date": time.strftime("%d/%m/%Y"),
        "reglages": REGLAGES, "nb_methodes": len(tous), "resume": r, "methodes": tous})
    journal(f"LOTERIE : série {numero} finie, {len(tous)} méthodes à 5 d'affilée ou plus")
    r = dict(r); r["nb_methodes"] = len(tous); r["serie"] = numero
    return r


def bilan_series(D):
    """Pour chaque série dont le tirage visé est sorti : ses bons et ses ratés."""
    cles = [C.cle(t) for t in D]
    for s in series():
        if s.get("bilan") or s["apres_cle"] not in cles: continue
        i = cles.index(s["apres_cle"])
        if i == 0: continue
        sorti = D[i - 1]
        bons, rates = verifier(s["resume"], sorti)
        s["bilan"] = {"tirage": sorti, "bons": bons, "rates": rates}
        C.ecrire(DOSSIER / f"serie_{s['numero']}.json", s)


def verifier(resume, tirage):
    """Bons / ratés d'un résumé LOTERIE sur un tirage sorti."""
    bons, rates = [], []
    for p, d in resume["exact"].items():
        i = C.POS.index(p)
        for num, e in d.items():
            (bons if int(num) == tirage[i] else rates).append(f"{p} = {num} ({e['n_max']} d'affilée, {e['methodes']} méthodes)")
    for num, e in resume["libre"].items():
        (bons if int(num) in tirage[:5] else rates).append(f"{num} sort ({e['n_max']} d'affilée, {e['methodes']} méthodes)")
    for p, d in resume["unite"].items():
        i = C.POS.index(p)
        for u, e in d.items():
            (bons if int(u) == tirage[i] % 10 else rates).append(f"{p} finit par {u} ({e['methodes']} méthodes)")
    return bons, rates


def _classe(d):
    return [k for k, e in sorted(d.items(), key=lambda x: (-x[1]["n_max"], -x[1]["methodes"]))]


def rang_stats(D):
    """Ce que les séries passées ont vraiment donné, selon le rang du numéro dans la série
    (1er = plus longue série d'affilée, puis le plus de méthodes). [bons, total] par tranche de rang."""
    cles = [C.cle(t) for t in D]
    st = {"exact": [[0, 0] for _ in range(4)], "libre": [[0, 0] for _ in range(4)]}
    for s in series() + passees():
        if s["apres_cle"] not in cles or cles.index(s["apres_cle"]) == 0: continue
        v = D[cles.index(s["apres_cle"]) - 1]
        for i, p in enumerate(C.POS):
            for r, k in enumerate(_classe(s["resume"]["exact"][p])):
                b = st["exact"][min(r, 3)]; b[1] += 1; b[0] += int(k) == v[i]
        for r, k in enumerate(_classe(s["resume"]["libre"])):
            b = st["libre"][min(r // 3, 3)]; b[1] += 1; b[0] += int(k) in v[:5]
    return st


GRAND = C.DONNEES / "grand"


def passees():
    """Grandes recherches rejouées sur des tirages passés (pour apprendre leur vrai poids)."""
    return [s for s in (C.charger(f, None) for f in GRAND.glob("*.json")) if s] if GRAND.exists() else []


def rejouer(nb=3, journal=print):
    """Rejoue la grande recherche sur nb tirages passés de plus (chacun avec seulement les tirages d'avant)."""
    from concurrent.futures import ProcessPoolExecutor
    GRAND.mkdir(exist_ok=True)
    D = C.tirages_seuls(); faits = {s["apres_cle"] for s in series() + passees()}; n = 0
    for t in range(1, 200):
        if n >= nb: break
        cle = C.cle(D[t])
        if cle in faits: continue
        morceaux = [(D[t:], a, min(a + 5, GRANDE["src"])) for a in range(1, GRANDE["src"] + 1, 6)]
        tous = []
        with ProcessPoolExecutor(2) as ex:
            for res in ex.map(_morceau_h, morceaux): tous += res
        C.ecrire(GRAND / f"{cle}.json", {"apres_cle": cle, "apres": D[t], "nb_methodes": len(tous), "resume": resumer(tous)})
        journal(f"grande recherche LOTERIE rejouée après {C.texte(D[t])} : {len(tous)} méthodes"); n += 1
    return n


def _morceau_h(arg):
    H, a, b = arg
    return Moteur(H).chercher((a, b, 1, GRANDE["kmax"], GRANDE["dec"], 0, "sp"), min_exact=5, min_unite=99)
