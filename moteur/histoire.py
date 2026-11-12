"""Recherches dans l'historique, sans supposition : ce qui suit les numéros du dernier tirage,
fréquence de chaque numéro à chaque place, voisins, numéros recopiés, motifs après les étoiles
du dernier tirage. Tout est ramené à des notes entre 0 et 1 par position et par numéro."""
import collections
from . import config as C


def _norm(c):
    m = max(c.values()) if c else 0
    return {k: v / m for k, v in c.items()} if m else {}


def calculer(D):
    """D = tirages, le plus récent en premier (listes de 7)."""
    der = D[0]
    S5 = [set(d[:5]) for d in D]
    res = {"dernier": der, "sources": {}}
    # 1. fréquence du numéro à chaque place
    place = {}
    for p in range(7):
        place[C.POS[p]] = _norm(collections.Counter(d[p] for d in D))
    res["sources"]["place"] = place
    # 2. ce qui sort au tirage d'après, quand les numéros / étoiles du dernier tirage sont sortis
    apres = collections.Counter(); apres_e = collections.Counter()
    for i in range(1, len(D)):
        k = len(set(D[i][:5]) & set(der[:5]))
        if k:
            for y in D[i - 1][:5]: apres[y] += k
        k = len(set(D[i][5:]) & set(der[5:]))
        if k:
            for y in D[i - 1][5:]: apres_e[y] += k
    a, ae = _norm(apres), _norm(apres_e)
    res["sources"]["apres"] = {C.POS[p]: (a if p < 5 else ae) for p in range(7)}
    res["apres_top"] = [x for x, _ in apres.most_common(12)]
    res["apres_etoiles_top"] = [x for x, _ in apres_e.most_common(5)]
    # 3. voisins dans le même tirage (pour départager les séquences)
    voisins = collections.defaultdict(collections.Counter)
    for d in D:
        for i in range(4): voisins[d[i]][d[i + 1]] += 1
    res["voisins"] = {str(k): dict(v) for k, v in voisins.items()}
    # 4. recopiage : combien de fois le n5 / une étoile du tirage d'avant est reprise
    rep = collections.Counter()
    for i in range(len(D) - 1):
        rep[len(set(D[i][:5]) & set(D[i + 1][:5])) + len(set(D[i][5:]) & set(D[i + 1][5:]))] += 1
    res["recopies"] = dict(sorted(rep.items()))
    # 5. motif étoile : pour chaque étoile du dernier tirage, ce qui est sorti au tirage suivant
    motifs = {}
    for s in der[5:]:
        occ = [i for i in range(1, len(D)) if s in D[i][5:]]
        c = collections.Counter(); u4 = collections.Counter(); st = collections.Counter()
        for i in occ:
            for y in D[i - 1][:5]: c[y] += 1
            for y in D[i - 1][5:]: st[y] += 1
        # série d'affilée d'une même unité à une place
        series = []
        for p in range(7):
            for u in range(10):
                n = 0
                for i in occ:
                    if D[i - 1][p] % 10 == u: n += 1
                    else: break
                if n >= 3: series.append((n, C.POS[p], u))
        motifs[str(s)] = {"fois": len(occ), "numeros": [x for x, _ in c.most_common(10)],
                          "etoiles": [x for x, _ in st.most_common(5)],
                          "series": sorted(series, reverse=True)[:6]}
    res["motifs_etoiles"] = motifs
    return res
