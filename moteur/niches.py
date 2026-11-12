"""Tests à base de niches (programmes de Moon dans ~/Downloads, lancés tels quels) :
 - SURVIE (survie.py) : N tests de 10000 groupes, validés sur les 3 derniers tirages
 - EXPLORER (explorer.py --fixe --k 3) : N lancements
 - VARIANTES 1 niche (comme survie1niche / variantes.py) : niches carrées et non carrées,
   (cases, bons, cibles) ; on garde par position les variantes qui ont eu 3/3 (bonne unité
   dans le top 4 sur les 3 derniers tirages rejoués), et on additionne leurs unités pour la cible.
Tout est validé après coup : pour chaque tirage rejoué, seuls les tirages plus anciens servent."""
import collections, os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from . import config as C

sys.path.insert(0, str(C.DOWNLOADS))
import niches_valid as N  # noqa: E402
import survie as S        # noqa: E402

ENV = dict(os.environ, PYTHONPATH=str(C.DOWNLOADS))
VARIANTES_NOMMEES = [(3, 4, 3), (5, 4, 4), (6, 4, 3), (9, 4, 3), (3, 4, 1), (3, 4, 2), (4, 4, 4), (9, 4, 5)]


# ------------------------------------------------------------------ SURVIE / EXPLORER
def _resume_survie(texte):
    cnt = {p: collections.Counter() for p in C.POS}
    for l in texte.splitlines():
        m = re.match(r"\s*(n\d|e\d)\s+commun \[([\d, ]+)\]", l)
        if m:
            for x in m[2].split(","): cnt[m[1]][int(x)] += 1
    return {p: dict(cnt[p]) for p in C.POS}


def survie_tests(nb, journal=print, paralleles=2):
    def un(i):
        d = C.RUNS / "survie" / f"t{i}"; d.mkdir(parents=True, exist_ok=True)
        r = subprocess.run([C.PYTHON, str(C.DOWNLOADS / "survie.py"), str(C.SEQUENCES), "--cache", str(C.CACHE_GRILLES),
                            "--n", "10000", "--graine", str(i), "--ajout", ""],
                           cwd=d, env=ENV, capture_output=True, text=True, stdin=subprocess.DEVNULL)
        (d / "sortie.txt").write_text(r.stdout)
        journal(f"SURVIE test {i}/{nb} fini")
        return _resume_survie(r.stdout)
    with ThreadPoolExecutor(paralleles) as ex:
        tests = list(ex.map(un, range(1, nb + 1)))
    presence = {p: collections.Counter() for p in C.POS}; top7 = []
    for t in tests:
        row = {}
        for p in C.POS:
            o = [u for u, _ in sorted(t[p].items(), key=lambda x: -x[1])]
            row[p] = o[:7]
            for u in o[:7]: presence[p][u] += 1
        top7.append(row)
    return {"tests": top7, "presence": {p: dict(presence[p]) for p in C.POS}}


def explorer_tests(nb, journal=print, paralleles=2, sequences=None, dossier=None):
    CASES = [3, 4, 6, 8, 10, 14]; MAXU = [2, 3, 3, 4, 5]
    sequences = sequences or C.SEQUENCES; dossier = dossier or (C.RUNS / "explorer")
    def un(i):
        import random
        rng = random.Random(i); c = rng.choice(CASES); m = rng.choice(MAXU)
        d = dossier / f"r{i}"; d.mkdir(parents=True, exist_ok=True)
        r = subprocess.run([C.PYTHON, str(C.DOWNLOADS / "explorer.py"), str(sequences), "--cache", str(C.CACHE_GRILLES),
                            "--fixe", "--k", "3", "--cases", str(c), "--maxu", str(m), "--graine", str(i)],
                           cwd=d, env=ENV, capture_output=True, text=True, stdin=subprocess.DEVNULL)
        (d / "sortie.txt").write_text(r.stdout)
        cnt = {p: collections.Counter() for p in C.POS}
        if ">>> SEQUENCE CIBLE <<<" in r.stdout:
            bloc = r.stdout.split(">>> SEQUENCE CIBLE <<<")[1].split("----")[0]
            for l in bloc.splitlines():
                m2 = re.match(r"\s+(n\d|e\d)\s+(.*)", l)
                if m2:
                    for s in re.findall(r"#\d+ ([\d/]+)", m2[2]):
                        for x in s.split("/"): cnt[m2[1]][int(x)] += 1
        journal(f"EXPLORER {i}/{nb} fini")
        return cnt
    with ThreadPoolExecutor(paralleles) as ex:
        res = list(ex.map(un, range(1, nb + 1)))
    tot = {p: collections.Counter() for p in C.POS}
    for r in res:
        for p in C.POS: tot[p].update(r[p])
    return {"lancements": nb, "comptes": {p: dict(tot[p]) for p in C.POS}}


# ------------------------------------------------------------------ VARIANTES 1 niche
def _extras(mode, h, a, b):
    if mode == "carre": return [[]]
    if mode == "bas": return [[(h, x - 1)] for x in range(a, b + 1)]
    if mode == "haut": return [[(-1, x - 1)] for x in range(a, b + 1)]
    if mode == "gauche": return [[(y, a - 2)] for y in range(h)] if a >= 2 else []
    if mode == "droite": return [[(y, b)] for y in range(h)] if b <= 4 else []
    if mode == "coin": return [[(dy, cx)] for dy in (-1, h) for cx in (a - 2, b) if 0 <= cx <= 4]
    if mode == "hautbas": return [[(-1, x - 1), (h, y - 1)] for x in range(a, b + 1) for y in range(a, b + 1)]
    if mode == "gauchedroite": return [[(y, a - 2), (z, b)] for y in range(h) for z in range(h)] if a >= 2 and b <= 4 else []
    if mode == "2bas": return [[(h, x - 1), (h + 1, y - 1)] for x in range(a, b + 1) for y in range(a, b + 1)]
    return []


class Mode:
    def __init__(self, mode, cache):
        self.mode = mode; self.cache = cache; self.memo = {}
        base = N.niche_defs(14 if mode == "carre" else 12, 1)
        self.NDS = [(dep, st, h, a, b, e) for (dep, st, h, a, b) in base for e in _extras(mode, h, a, b)]
        self.NC = [(b - a + 1) * h + len(e) for (_, _, h, a, b, e) in self.NDS]

    def de(self, pair):
        if pair not in self.memo:
            g = self.cache.get(pair); out = []
            for (dep, st, h, a, b, e) in self.NDS:
                m = -1
                if g:
                    s = N.niche_units(g, (dep, st, h, a, b))
                    n = len(g); r0 = st - 1 if dep == "haut" else n - st - h + 1
                    if s is not None and all(0 <= r0 + dy < n and cx < len(g[r0 + dy][0]) for dy, cx in e):
                        m = 0
                        for u in s: m |= 1 << u
                        for dy, cx in e: m |= 1 << (g[r0 + dy][0][cx] % 10)
                out.append(m)
            self.memo[pair] = out
        return self.memo[pair]

    def nums(self, pair, i):
        """Les numéros entiers contenus dans la niche i de la grille ouverte par pair."""
        g = self.cache.get(pair)
        if not g: return []
        dep, st, h, a, b, e = self.NDS[i]; n = len(g)
        r0 = st - 1 if dep == "haut" else n - st - h + 1
        out = [g[r][0][c] for r in range(r0, r0 + h) for c in range(a - 1, b) if 0 <= r < n and c < len(g[r][0])]
        return out + [g[r0 + dy][0][cx] for dy, cx in e if 0 <= r0 + dy < n and cx < len(g[r0 + dy][0])]

    def cand(self, rows, pos):
        out = []
        for combo in S.COMBOS:
            pf = S.paire(rows, -1, combo)
            if pf is None: continue
            mf = self.de(pf); pm = []
            for t in range(30):
                p = S.paire(rows, t, combo)
                if p is None: break
                pm.append((self.de(p), rows[t][pos] % 10))
            if len(pm) < 4: continue
            for i in range(len(self.NDS)):
                L = 0
                while L < len(pm):
                    m = pm[L][0][i]
                    if m < 0 or not (m >> pm[L][1] & 1): break
                    L += 1
                if L < 4 or mf[i] <= 0: continue
                out.append((L, mf[i], combo, i))
        return out

    def ok(self, rows, t, combo, i, u):
        p = S.paire(rows, t, combo)
        if p is None: return False
        m = self.de(p)[i]
        return m > 0 and (m >> u & 1)


def variantes(ALL, modes, cibles_T, bons=range(4, 13), journal=print, numeros=None):
    """ALL = tirages (tuples de 7), le plus récent en premier, la cible visée étant celle d'après ALL[0].
    Retourne par variante : top4 sur les 3 rejeux par position, et l'ordre des unités pour la cible."""
    cache = N.load_cache(str(C.CACHE_GRILLES))
    sortie = []
    for mode in modes:
        Mo = Mode(mode, cache); tailles = sorted(set(Mo.NC))
        journal(f"VARIANTES {mode} : {len(Mo.NDS)} niches")
        for T in cibles_T:
            R = [collections.defaultdict(dict) for _ in range(4)]   # k -> (c,b) -> pos -> Counter
            for k in range(4):
                rows = ALL[k:]; hist = rows[T:]; tests = list(range(T - 1, -1, -1))
                for pos in range(7):
                    cs = Mo.cand(hist, pos)
                    vit = [all(Mo.ok(rows, t, combo, i, rows[t][pos] % 10) for t in tests) for (L, sf, combo, i) in cs]
                    if k == 0 and numeros is not None and pos < 5:
                        cn = numeros.setdefault(pos, collections.Counter())
                        for (L, sf, combo, i), v in zip(cs, vit):
                            if v: cn.update(Mo.nums(S.paire(rows, -1, combo), i))
                    for c in tailles:
                        for b in bons:
                            vus = set(); cnt = collections.Counter()
                            for (L, sf, combo, i), v in zip(cs, vit):
                                if L < b or Mo.NC[i] != c or (sf, combo) in vus: continue
                                vus.add((sf, combo))
                                if v: cnt.update(S.bits(sf))
                            R[k][(c, b)][pos] = cnt
            for c in tailles:
                for b in bons:
                    top = []
                    for pos in range(7):
                        n = 0
                        for k in (1, 2, 3):
                            o = [u for u, _ in R[k][(c, b)][pos].most_common()]
                            if ALL[k - 1][pos] % 10 in o[:4]: n += 1
                        top.append(n)
                    sortie.append({"mode": mode, "cases": c, "bons": b, "cibles": T, "top4_sur_3": top,
                                   "comptes": {C.POS[p]: dict(R[0][(c, b)][p]) for p in range(7)}})
            journal(f"VARIANTES {mode} T={T} fini")
        del Mo
    return sortie


def resumer_variantes(sortie):
    """Sources : carrées 3/3, non carrées 3/3, et les variantes nommées (carrées)."""
    def agrege(filtre):
        tot = {p: collections.Counter() for p in C.POS}; nb = {p: 0 for p in C.POS}
        for v in sortie:
            if not filtre(v): continue
            for i, p in enumerate(C.POS):
                if v["top4_sur_3"][i] == 3:
                    tot[p].update({int(u): c for u, c in v["comptes"][p].items()}); nb[p] += 1
        return {"comptes": {p: dict(tot[p]) for p in C.POS}, "variantes": nb}
    res = {"carrees_3sur3": agrege(lambda v: v["mode"] == "carre"),
           "non_carrees_3sur3": agrege(lambda v: v["mode"] != "carre"), "nommees": {}}
    for v in sortie:
        if v["mode"] == "carre" and (v["cases"], v["bons"], v["cibles"]) in VARIANTES_NOMMEES:
            res["nommees"][f"{v['cases']} cases {v['bons']} bons {v['cibles']} cibles"] = {
                "top4_sur_3": v["top4_sur_3"],
                "ordre": {p: [int(u) for u, _ in sorted(v["comptes"][p].items(), key=lambda x: -x[1])][:7] for p in C.POS}}
    return res
