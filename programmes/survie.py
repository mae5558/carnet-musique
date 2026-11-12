#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SURVIE
======
Fait automatiquement ce que tu fais a la main avec intersection.py :

1. On cache les derniers tirages (par defaut 3).
   Les niches sont fabriquees UNIQUEMENT avec les tirages d'avant
   (comme intersection.py, reglages tires au hasard) -> pas de triche.
2. Tirage par tirage, du plus ancien au plus recent :
   la liste s'arrete juste avant ce tirage, on calcule le "commun"
   de chaque resultat, on garde ceux qui contiennent la bonne unite.
3. Les survivants sont ecrits dans survivants.txt (a coller dans
   mes_niches_inter.txt), avec leur commun pour le prochain tirage.

Ne modifie ni intersection.py ni sequences.txt.

Usage :
    python3 survie.py                 # 10000 resultats par position
    python3 survie.py --n 3000
    python3 survie.py --tests 3 --ajout "21 30 32 42 48 3 6"
"""

import argparse
import random
import sys

import niches_valid as N

C = N.C
F_SURV = "survivants.txt"

CHOIX_K = [4, 5, 6, 6, 7, 8]
CHOIX_CASES = [8, 10, 12, 14, 14]
CHOIX_MINU = [4, 5, 5, 6, 7]
CHOIX_CIBLE = [1, 2, 2, 3]

COMBOS = [(d1, c1, d2, c2)
          for d1 in range(1, 7) for d2 in range(1, 7) if d1 != d2
          for c1 in range(1, 6) for c2 in range(1, 3)]
NDS = N.niche_defs(14, 1)
NCASES = [(b - a + 1) * h for (_, _, h, a, b) in NDS]


def bits(m):
    return [u for u in range(10) if m >> u & 1]


class Masques:
    """Unites de chaque niche dans chaque grille, en petits entiers (rapide)."""

    def __init__(self, cache):
        self.cache = cache
        self.memo = {}

    def de(self, pair):
        """Liste : pour chaque niche de NDS, masque des unites (-1 = hors grille)."""
        if pair not in self.memo:
            g = self.cache.get(pair)
            out = []
            for nd in NDS:
                s = N.niche_units(g, nd) if g else None
                m = -1
                if s is not None:
                    m = 0
                    for u in s:
                        m |= 1 << u
                out.append(m)
            self.memo[pair] = out
        return self.memo[pair]


def paire(rows, t, combo):
    d1, c1, d2, c2 = combo
    j1, j2 = t + d1, t + d2
    if j1 >= len(rows) or j2 >= len(rows) or j1 < 0 or j2 < 0:
        return None
    return (rows[j1][c1 - 1], rows[j2][5 + c2 - 1])


def candidates(rows, pos, M):
    """Toutes les niches possibles pour pos, avec leur serie de reussites
    sur les tirages les plus recents de rows (comme intersection.py)."""
    out = []
    for combo in COMBOS:
        pf = paire(rows, -1, combo)
        if pf is None:
            continue
        mf = M.de(pf)
        pm = []
        for t in range(30):
            p = paire(rows, t, combo)
            if p is None:
                break
            pm.append((M.de(p), rows[t][pos] % 10))
        if len(pm) < 4:
            continue
        for i in range(len(NDS)):
            L = 0
            while L < len(pm):
                m = pm[L][0][i]
                if m < 0 or not (m >> pm[L][1] & 1):
                    break
                L += 1
            if L < 4:
                continue
            sf = mf[i]
            if sf <= 0:
                continue
            out.append((L, bin(sf).count("1"), sf, combo, i))
    return out


def fabriquer(rows, pos, M, n, rng, interdits=frozenset()):
    """n resultats differents pour une position (croisements au hasard).
    interdits = niches (combo, i) deja sorties, a ne plus utiliser."""
    cand = [c for c in candidates(rows, pos, M) if (c[3], c[4]) not in interdits]
    pools = {}
    vus = set()
    res = []
    essais = 0
    while len(res) < n and essais < n * 20:
        essais += 1
        k, cases = rng.choice(CHOIX_K), rng.choice(CHOIX_CASES)
        minu, cible = rng.choice(CHOIX_MINU), rng.choice(CHOIX_CIBLE)
        cle = (k, cases, minu)
        if cle not in pools:
            pool, dd = [], set()
            for c in cand:
                L, nu, sf, combo, i = c
                if L >= k and NCASES[i] <= cases and nu >= minu:
                    d = (sf, combo)
                    if d not in dd:
                        dd.add(d)
                        pool.append(c)
            pools[cle] = pool
        pool = pools[cle]
        if not pool:
            continue
        ordre = pool[:]
        rng.shuffle(ordre)
        cour = None
        ret = []
        for (L, nu, sf, combo, i) in ordre:
            nv = sf if cour is None else (cour & sf)
            if not nv:
                continue
            if cour is not None and nv == cour:
                continue
            cour = nv
            ret.append((combo, i))
            if bin(cour).count("1") <= cible:
                break
        if not ret:
            continue
        sig = frozenset(ret)
        if sig in vus:
            continue
        vus.add(sig)
        res.append(ret)
    return res


def commun(rows, t, niches, M):
    """Commun d'un resultat quand la cible est rows[t] (-1 = futur).
    Comme intersection.py : une niche inapplicable est ignoree."""
    inter = None
    for (combo, i) in niches:
        p = paire(rows, t, combo)
        if p is None:
            continue
        m = M.de(p)[i]
        if m <= 0:
            continue
        inter = m if inter is None else (inter & m)
    return inter or 0


def ligne(pos, combo, i):
    d1, c1, d2, c2 = combo
    dep, st, h, a, b = NDS[i]
    return f"{N.POS_NAMES[pos]} | {d1} {c1} {d2} {c2} | {dep} {st} {h} {a} {b}"


def lire_tirage(txt):
    for s in ("|", ";", "/", "*", "-", ","):
        txt = txt.replace(s, " ")
    v = tuple(int(x) for x in txt.split())
    if len(v) != N.NPOS:
        raise ValueError
    return v


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("fichier", nargs="?", default="sequences.txt")
    ap.add_argument("--cache", default="cache_grilles.json")
    ap.add_argument("--n", type=int, default=10000,
                    help="resultats fabriques par position")
    ap.add_argument("--tests", type=int, default=3,
                    help="nombre de tirages caches puis testes")
    ap.add_argument("--ajout", default=None,
                    help="tirage le plus recent pas encore dans sequences.txt")
    ap.add_argument("--graine", type=int, default=0)
    ap.add_argument("--exclure", default=None,
                    help="fichier de niches deja sorties : on ne les reutilise "
                         "pas, et les nouvelles survivantes y sont ajoutees")
    a = ap.parse_args()

    interdits = {}                 # pos -> {(combo, i)}
    if a.exclure:
        try:
            for raw in open(a.exclure, encoding="utf-8"):
                t = raw.split("#")[0].strip()
                if not t:
                    continue
                p1, p2, p3 = [x.strip() for x in t.split("|")]
                m = p3.split()
                nd = (m[0], int(m[1]), int(m[2]), int(m[3]), int(m[4]))
                interdits.setdefault(N.POS_NAMES.index(p1), set()).add(
                    (tuple(map(int, p2.split())), NDS.index(nd)))
        except FileNotFoundError:
            pass

    rows = N.parse_sequences(a.fichier)
    # une meme ligne collee deux fois de suite = erreur de copie : on n'en garde qu'une
    propre = []
    for r in rows:
        if propre and propre[-1] == r:
            print(f"{C.YEL}  doublon ignore : "
                  f"{' '.join(map(str, r[:5]))} - {' '.join(map(str, r[5:]))}{C.R}")
            continue
        propre.append(r)
    rows = propre
    if a.ajout is None and sys.stdin.isatty():
        try:
            a.ajout = input("Dernier tirage pas encore dans sequences.txt "
                            "(ex : 21 30 32 42 48 3 6, Entree = aucun) : ")
        except EOFError:
            a.ajout = ""
    if a.ajout and a.ajout.strip():
        try:
            v = lire_tirage(a.ajout)
        except ValueError:
            print(f"{C.RED}tirage illisible : {a.ajout}{C.R}")
            sys.exit(1)
        if not rows or rows[0] != v:
            rows = [v] + rows

    T = a.tests
    rng = random.Random(a.graine if a.graine else None)
    M = Masques(N.load_cache(a.cache))

    def txt(r):
        return " ".join(map(str, r[:5])) + " - " + " ".join(map(str, r[5:]))

    tests = list(range(T - 1, -1, -1))          # du plus ancien au plus recent
    hist = rows[T:]                              # ce qu'on savait avant

    print(f"\n{C.B}{C.CYA}{'SURVIE DES RESULTATS':^76}{C.R}")
    print(N.rule("="))
    print(f"  niches fabriquees avec les tirages jusqu'a : {txt(hist[0])}")
    for n_, t in enumerate(tests, 1):
        print(f"  test {n_} : {txt(rows[t])}")
    print(f"  {a.n} resultats par position")
    print(N.rule())

    survivants = {}
    print(f"  {C.B}{'pos':<5}{'depart':>8}" +
          "".join(f"{'test ' + str(i + 1):>10}" for i in range(T)) +
          f"{'tenu':>8}{C.R}")
    for pos in range(N.NPOS):
        res = fabriquer(hist, pos, M, a.n, rng,
                        frozenset(interdits.get(pos, ())))
        compte = [len(res)]
        vivants = res
        for t in tests:
            u = rows[t][pos] % 10
            vivants = [r for r in vivants if commun(rows, t, r, M) >> u & 1]
            compte.append(len(vivants))
        survivants[pos] = vivants
        pct = 100 * compte[-1] / compte[0] if compte[0] else 0
        print(f"  {N.POS_NAMES[pos]:<5}{compte[0]:>8}" +
              "".join(f"{c:>10}" for c in compte[1:]) +
              f"{pct:>7.1f}%")
    print(N.rule())

    with open(F_SURV, "w", encoding="utf-8") as f:
        for pos in range(N.NPOS):
            for r in survivants[pos]:
                for (combo, i) in r:
                    f.write(ligne(pos, combo, i) + "\n")
                f.write("\n")
    tot = sum(len(v) for v in survivants.values())
    print(f"\n  {C.GRN}{tot} survivants ecrits dans {F_SURV}{C.R}")
    if a.exclure:
        nouv = 0
        with open(a.exclure, "a", encoding="utf-8") as f:
            for pos in range(N.NPOS):
                for r in survivants[pos]:
                    for (combo, i) in r:
                        if (combo, i) not in interdits.get(pos, set()):
                            interdits.setdefault(pos, set()).add((combo, i))
                            f.write(ligne(pos, combo, i) + "\n")
                            nouv += 1
        print(f"  {C.DIM}{nouv} nouvelles niches ajoutees a {a.exclure}{C.R}")

    print(f"\n{C.B}{C.MAG}>>> COMMUN DES SURVIVANTS POUR LE PROCHAIN TIRAGE "
          f"<<<{C.R}")
    print(N.rule("="))
    for pos in range(N.NPOS):
        for r in survivants[pos]:
            m = commun(rows, -1, r, M)
            print(f"  {C.B}{N.POS_NAMES[pos]:<4}{C.R} commun "
                  f"{C.GRN}{bits(m) if m else 'aucun'}{C.R}")
        if survivants[pos]:
            print()
    print(N.rule("="))


if __name__ == "__main__":
    main()
