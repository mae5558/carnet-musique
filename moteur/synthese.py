"""Synthèse : chaque source donne un ordre d'unités (ou des numéros exacts) par position ;
on croise tout avec les poids appris, on passe de l'unité au numéro entier, puis on construit
des séquences variées (jamais le même cœur partout, au plus 1 élément recopié du dernier tirage)."""
import itertools, collections
from . import config as C

RANG = [1.0, 0.85, 0.72, 0.6, 0.5, 0.42, 0.35]   # note d'une unité selon sa place dans le top 7


def _ordre(comptes):
    return [int(u) for u, _ in sorted(comptes.items(), key=lambda x: (-x[1], int(x[0])))]


def sources_unites(src):
    """{nom_source: {pos: [unités dans l'ordre]}} — seulement les sources qui donnent des unités."""
    out = {}
    t = src.get("truc")
    if t: out["TEST TRUC"] = {p: _ordre(t[p]["comptes"]) if t.get(p) else [] for p in C.POS}
    s = src.get("survie")
    if s: out["SURVIE"] = {p: _ordre(s["presence"][p]) for p in C.POS}
    e = src.get("explorer")
    if e: out["EXPLORER"] = {p: _ordre(e["comptes"][p]) for p in C.POS}
    v = src.get("variantes")
    if v:
        out["Niches carrées 3/3"] = {p: _ordre(v["carrees_3sur3"]["comptes"][p]) for p in C.POS}
        out["Niches non carrées 3/3"] = {p: _ordre(v["non_carrees_3sur3"]["comptes"][p]) for p in C.POS}
        for nomv, d in v["nommees"].items():
            if sum(d["top4_sur_3"]) >= 14:
                out["Niche " + nomv] = {p: d["ordre"][p] for p in C.POS}
    lo = src.get("loterie")
    if lo:
        out["LOTERIE unité"] = {p: _ordre({u: d["methodes"] for u, d in lo["unite"][p].items()}) for p in C.POS}
    return out


def calculer(src, poids, D):
    der = D[0]
    SU = sources_unites(src)
    lo = src.get("loterie") or {"exact": {p: {} for p in C.POS}, "libre": {}, "unite": {p: {} for p in C.POS}}
    hi = src.get("histoire") or {}
    place = hi.get("sources", {}).get("place", {p: {} for p in C.POS})
    apres = hi.get("sources", {}).get("apres", {p: {} for p in C.POS})
    w = lambda s, p: poids.get(s, {}).get(p, 0.4)

    # ---- unités par position
    unites = {}; accord = {}
    for p in C.POS:
        sc = collections.Counter(); acc = collections.defaultdict(list)
        for s, o in SU.items():
            for i, u in enumerate(o[p][:7]):
                sc[u] += w(s, p) * RANG[i]
                if i < 4: acc[u].append(s)
        unites[p] = [u for u, _ in sc.most_common(7)]
        accord[p] = {str(u): acc[u] for u in unites[p]}
        unites[p + "_notes"] = {str(u): round(sc[u], 2) for u in unites[p]}

    # ---- numéros par position
    numeros = {}; notes = {}
    for pi, p in enumerate(C.POS):
        sc = {}
        un = {str(u): unites[p + "_notes"][str(u)] for u in unites[p]}
        for x in C.DOMAINES[pi]:
            n = un.get(str(x % 10), 0)
            ex = lo["exact"][p].get(str(x))
            if ex: n += w("LOTERIE exact", p) * (1 + 0.25 * (ex["n_max"] - 5)) * min(ex["methodes"], 4)
            if pi < 5:
                li = lo["libre"].get(str(x))
                if li: n += w("LOTERIE sans place", p) * (1 + 0.25 * (li["n_max"] - 5)) * min(li["methodes"], 6) * 0.5 * (0.3 + place[p].get(str(x), place[p].get(x, 0)))
            n += w("Historique place", p) * place[p].get(str(x), place[p].get(x, 0))
            n += w("Tirage d'après", p) * apres[p].get(str(x), apres[p].get(x, 0)) * (0.3 + place[p].get(str(x), place[p].get(x, 0)))
            sc[x] = n
        numeros[p] = [x for x, _ in sorted(sc.items(), key=lambda t: -t[1])[:6]]
        notes[p] = sc

    # ---- séquences variées
    voisins = {int(k): {int(a): b for a, b in v.items()} for k, v in hi.get("voisins", {}).items()}
    cand = [numeros[p][:5] for p in C.POS[:5]]
    seqs = []
    for c in itertools.product(*cand):
        if any(c[i] >= c[i + 1] for i in range(4)): continue
        if len(set(c) & set(der[:5])) > 1: continue
        note = sum(notes[C.POS[i]][c[i]] for i in range(5)) + sum(voisins.get(c[i], {}).get(c[i + 1], 0) for i in range(4)) / 40
        seqs.append((note, c))
    seqs.sort(reverse=True)
    choisies = []; usage = collections.Counter()
    for note, c in seqs:
        # au moins 2 numéros différents de chaque séquence déjà prise, et un même numéro
        # à une même place au plus 7 fois sur 12 (jamais le même cœur partout)
        if all(len(set(c) ^ set(o)) >= 4 for o in choisies) and all(usage[(i, c[i])] < 7 for i in range(5)):
            choisies.append(c)
            for i in range(5): usage[(i, c[i])] += 1
        if len(choisies) == 12: break
    if len(choisies) < 12:
        for note, c in seqs:
            if c not in choisies: choisies.append(c)
            if len(choisies) == 12: break
    # étoiles : meilleurs couples, au plus 1 recopié au total
    et = []
    for a in numeros["e1"][:4]:
        for b in numeros["e2"][:4]:
            if a < b: et.append((notes["e1"][a] + notes["e2"][b], a, b))
    et.sort(reverse=True)
    sequences = []
    for i, c in enumerate(choisies):
        rec = len(set(c) & set(der[:5]))
        ok = [(a, b) for _, a, b in et if rec + len({a, b} & set(der[5:])) <= 1] or [(et[0][1], et[0][2])]
        a, b = ok[i % min(3, len(ok))]
        sequences.append(list(c) + [a, b])

    return {"apres": der, "apres_cle": C.cle(der), "unites": {p: unites[p] for p in C.POS},
            "accord": accord, "numeros": numeros, "sequences": sequences,
            "sources_top4": {s: {p: o[p][:4] for p in C.POS} for s, o in SU.items()},
            "loterie": {"exact": lo["exact"], "libre": lo["libre"]},
            "sources_presentes": sorted(SU)}
