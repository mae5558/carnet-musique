"""Apprentissage : après chaque tirage sorti, on note chaque source (bon = bonne unité dans son
top 4 ; LOTERIE = numéro exact) et on ajuste son poids par position :
    poids = 0,7 × ancien poids + 0,3 × (1 si bon, 0 sinon)
Les poids de départ viennent de ce qui a marché le 10/11/2026 (TEST TRUC et niches bons sur
n1 n4 n5, LOTERIE bonne pour e2 et les numéros sans place, SURVIE/EXPLORER plus faibles)."""
from . import config as C

DEPART = {
    "TEST TRUC":              {"n1": .7, "n2": .35, "n3": .35, "n4": .7, "n5": .7, "e1": .5, "e2": .3},
    "Niches carrées 3/3":     {"n1": .6, "n2": .35, "n3": .35, "n4": .6, "n5": .5, "e1": .5, "e2": .3},
    "Niches non carrées 3/3": {"n1": .6, "n2": .35, "n3": .35, "n4": .6, "n5": .5, "e1": .5, "e2": .3},
    "SURVIE":                 {p: .3 for p in C.POS},
    "EXPLORER":               {p: .3 for p in C.POS},
    "LOTERIE unité":          {"n1": .5, "n2": .5, "n3": .5, "n4": .5, "n5": .5, "e1": .4, "e2": .4},
    "LOTERIE exact":          {"n1": .5, "n2": .5, "n3": .5, "n4": .5, "n5": .6, "e1": .5, "e2": .7},
    "LOTERIE sans place":     {p: .6 for p in C.POS},
    "Historique place":       {p: .3 for p in C.POS},
    "Tirage d'après":         {p: .3 for p in C.POS},
}


def poids():
    p = C.charger(C.POIDS, None)
    if not p:
        p = {s: dict(v) for s, v in DEPART.items()}; C.ecrire(C.POIDS, p)
    for s, v in DEPART.items():
        p.setdefault(s, dict(v))
        for q in C.POS: p[s].setdefault(q, v.get(q, .4))
    return p


def evaluer(resultat, tirage):
    """Bilan d'un résultat (prévu pour le tirage qui suit resultat['apres']) une fois `tirage` sorti."""
    bons, rates, par_source = [], [], {}
    for s, d in resultat.get("sources_top4", {}).items():
        par_source[s] = {}
        for i, p in enumerate(C.POS):
            top = d.get(p, [])
            if not top: continue
            hit = tirage[i] % 10 in top
            par_source[s][p] = hit
            (bons if hit else rates).append(f"{s} · {p} : {' '.join(map(str, top))}")
    lo = resultat.get("loterie", {})
    ex = {p: {} for p in C.POS}; li = {}
    for p, d in lo.get("exact", {}).items():
        i = C.POS.index(p)
        for num, e in d.items():
            hit = int(num) == tirage[i]; ex[p][hit] = ex[p].get(hit, 0) + 1
            (bons if hit else rates).append(f"LOTERIE · {p} = {num} ({e['n_max']} d'affilée, {e['methodes']} méthodes)")
    for num, e in lo.get("libre", {}).items():
        hit = int(num) in tirage[:5]; li[hit] = li.get(hit, 0) + 1
        (bons if hit else rates).append(f"LOTERIE · {num} sort ({e['n_max']} d'affilée, {e['methodes']} méthodes)")
    par_source["LOTERIE exact"] = {p: (ex[p].get(True, 0) > 0) for p in C.POS if ex[p]}
    if li: par_source["LOTERIE sans place"] = {p: li.get(True, 0) > 0 for p in C.POS[:5]}
    seqs = []
    for s in resultat.get("sequences", []):
        n = len(set(s[:5]) & set(tirage[:5])); e = len(set(s[5:]) & set(tirage[5:]))
        seqs.append({"sequence": s, "numeros": n, "etoiles": e})
    unites = resultat.get("unites", {})
    unites_bilan = {p: (tirage[i] % 10 in unites.get(p, [])[:4]) for i, p in enumerate(C.POS)}
    return {"tirage": tirage, "apres": resultat.get("apres"), "bons": bons, "rates": rates,
            "par_source": par_source, "sequences": seqs, "unites_top4": unites_bilan}


def mettre_a_jour(p, bilan):
    for s, d in bilan["par_source"].items():
        p.setdefault(s, {})
        for q, hit in d.items():
            p[s][q] = round(min(1.0, max(0.1, 0.7 * p[s].get(q, .4) + 0.3 * (1 if hit else 0))), 3)
    C.ecrire(C.POIDS, p)
    return p
