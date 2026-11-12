"""La liste d'idées du cerveau : des façons nouvelles, jamais testées avant, de deviner le chiffre
d'une position à partir des tirages passés. Chaque idée est une petite règle f(H, i) qui rend
les chiffres (0 à 9) du plus probable au moins probable pour la position i du tirage qui suit H[0].
Le cerveau les essaie une par une sur toute sa mémoire et n'adopte que celles qui lui font gagner
des points sans en perdre ni sur ses vieux tirages ni sur ses tirages récents."""
import collections

IDEES = {}


def idee(nom, texte):
    def deco(f):
        IDEES[nom] = (texte, f); return f
    return deco


def _ordre(c):
    return [u for u, _ in sorted(c.items(), key=lambda x: -x[1])]


def _u(H, t, i):
    return H[t][i] % 10


# ---------- 1. retard et fréquence récente
def _retard(H, i, inverse=False):
    vu = {}
    for t in range(min(len(H), 400)):
        vu.setdefault(_u(H, t, i), t)
    o = sorted(range(10), key=lambda u: -vu.get(u, 999))
    return o[::-1] if inverse else o


idee("retard", "le chiffre qui n'est pas sorti depuis le plus longtemps à cette place")(lambda H, i: _retard(H, i))
idee("chaud", "le chiffre sorti le plus récemment à cette place")(lambda H, i: _retard(H, i, True))
for W in (8, 15, 30, 60, 120):
    idee(f"frequent {W}", f"le chiffre le plus sorti à cette place sur les {W} derniers tirages")(
        lambda H, i, W=W: _ordre(collections.Counter(_u(H, t, i) for t in range(min(W, len(H))))))
    idee(f"rare {W}", f"le chiffre le moins sorti à cette place sur les {W} derniers tirages")(
        lambda H, i, W=W: sorted(range(10), key=lambda u, c=collections.Counter(_u(H, t, i) for t in range(min(W, len(H)))): c[u]))


# ---------- 2. ce qui suit d'habitude (enchaînements)
@idee("suite du chiffre", "le chiffre qui suit le plus souvent, à cette place, le chiffre du dernier tirage")
def _(H, i):
    a = _u(H, 0, i)
    return _ordre(collections.Counter(_u(H, t - 1, i) for t in range(1, len(H)) if _u(H, t, i) == a))


@idee("suite de 2 chiffres", "le chiffre qui suit le plus souvent, à cette place, les chiffres des 2 derniers tirages")
def _(H, i):
    a, b = _u(H, 0, i), _u(H, 1, i)
    return _ordre(collections.Counter(_u(H, t - 1, i) for t in range(1, len(H) - 1) if _u(H, t, i) == a and _u(H, t + 1, i) == b))


@idee("suite du numéro", "le chiffre qui suit le plus souvent, à cette place, le numéro entier du dernier tirage")
def _(H, i):
    a = H[0][i]
    return _ordre(collections.Counter(_u(H, t - 1, i) for t in range(1, len(H)) if H[t][i] == a))


for Q, NQ in ((0, "n1"), (2, "n3"), (4, "n5"), (5, "e1"), (6, "e2")):
    idee(f"suite de {NQ}", f"le chiffre qui sort le plus à cette place après le chiffre de {NQ} du dernier tirage")(
        lambda H, i, Q=Q: _ordre(collections.Counter(_u(H, t - 1, i) for t in range(1, len(H)) if _u(H, t, Q) == _u(H, 0, Q))))
idee("suite du voisin de gauche", "le chiffre qui sort le plus à cette place après le chiffre de la place d'à côté (gauche)")(
    lambda H, i: _ordre(collections.Counter(_u(H, t - 1, i) for t in range(1, len(H)) if _u(H, t, (i - 1) % 7) == _u(H, 0, (i - 1) % 7))))
idee("suite du voisin de droite", "le chiffre qui sort le plus à cette place après le chiffre de la place d'à côté (droite)")(
    lambda H, i: _ordre(collections.Counter(_u(H, t - 1, i) for t in range(1, len(H)) if _u(H, t, (i + 1) % 7) == _u(H, 0, (i + 1) % 7))))


# ---------- 3. tirages qui ressemblent au dernier
def _jumeaux(H, i, mini, etoiles=False):
    der = H[0]; c = collections.Counter()
    for t in range(1, len(H)):
        k = len(set(H[t][5:]) & set(der[5:])) if etoiles else len(set(H[t][:5]) & set(der[:5]))
        if k >= mini: c[_u(H, t - 1, i)] += 1
    return _ordre(c)


idee("jumeaux 2 numéros", "après les tirages qui avaient 2 numéros du dernier tirage, le chiffre le plus sorti à cette place")(lambda H, i: _jumeaux(H, i, 2))
idee("jumeaux étoile", "après les tirages qui avaient une étoile du dernier tirage, le chiffre le plus sorti à cette place")(lambda H, i: _jumeaux(H, i, 1, True))
idee("jumeaux 2 étoiles", "après les tirages qui avaient les 2 étoiles du dernier tirage, le chiffre le plus sorti à cette place")(lambda H, i: _jumeaux(H, i, 2, True))


@idee("mêmes chiffres", "après les tirages qui avaient les mêmes chiffres à 3 places ou plus, le chiffre le plus sorti à cette place")
def _(H, i):
    c = collections.Counter()
    for t in range(1, len(H)):
        if sum(_u(H, t, q) == _u(H, 0, q) for q in range(7)) >= 3: c[_u(H, t - 1, i)] += 1
    return _ordre(c)


@idee("même somme", "après les tirages dont la somme des numéros était proche de celle du dernier, le chiffre le plus sorti à cette place")
def _(H, i):
    s = sum(H[0][:5])
    return _ordre(collections.Counter(_u(H, t - 1, i) for t in range(1, len(H)) if abs(sum(H[t][:5]) - s) <= 3))


@idee("même forme", "après les tirages qui avaient autant de pairs et la même tranche de n1 que le dernier, le chiffre le plus sorti")
def _(H, i):
    f = lambda d: (sum(x % 2 for x in d[:5]), d[0] // 10, d[4] // 10)
    return _ordre(collections.Counter(_u(H, t - 1, i) for t in range(1, len(H)) if f(H[t]) == f(H[0])))


# ---------- 4. calendrier et cycles
idee("même jour", "le chiffre le plus sorti à cette place les mêmes jours de la semaine (un tirage sur deux), sur 100 tirages")(
    lambda H, i: _ordre(collections.Counter(_u(H, t, i) for t in range(1, min(len(H), 200), 2))))
for K in (3, 4, 5, 7, 9, 13, 26, 52, 104):
    idee(f"cycle {K}", f"le chiffre le plus sorti à cette place tous les {K} tirages")(
        lambda H, i, K=K: _ordre(collections.Counter(_u(H, t, i) for t in range(K - 1, min(len(H), K * 40), K))))
for K in (3, 5, 10, 52, 104):
    idee(f"il y a {K} tirages", f"le chiffre sorti à cette place il y a {K} tirages")(lambda H, i, K=K: [_u(H, K - 1, i)] if len(H) >= K else [])


# ---------- 5. petits calculs sur les derniers tirages
idee("plus un", "le chiffre du dernier tirage plus 1, puis moins 1")(lambda H, i: [(_u(H, 0, i) + 1) % 10, (_u(H, 0, i) - 1) % 10])
idee("moins un", "le chiffre du dernier tirage moins 1, puis plus 1")(lambda H, i: [(_u(H, 0, i) - 1) % 10, (_u(H, 0, i) + 1) % 10])
idee("addition", "le dernier chiffre de la somme des 2 derniers numéros de cette place")(lambda H, i: [(H[0][i] + H[1][i]) % 10])
idee("différence", "le dernier chiffre de la différence des 2 derniers numéros de cette place")(lambda H, i: [abs(H[0][i] - H[1][i]) % 10])
idee("continuation", "le chiffre qui continue le mouvement des 2 derniers tirages à cette place")(lambda H, i: [(2 * H[0][i] - H[1][i]) % 10])
idee("miroir", "le complément à 10 du chiffre du dernier tirage")(lambda H, i: [(10 - _u(H, 0, i)) % 10])
idee("dizaine devient unité", "le chiffre des dizaines du dernier numéro de cette place")(lambda H, i: [H[0][i] // 10])
idee("somme du tirage", "le dernier chiffre de la somme des 5 numéros du dernier tirage")(lambda H, i: [sum(H[0][:5]) % 10])
idee("somme des étoiles", "le dernier chiffre de la somme des 2 étoiles du dernier tirage")(lambda H, i: [sum(H[0][5:]) % 10])
idee("voisin de gauche", "le chiffre de la place d'à côté (gauche) au dernier tirage")(lambda H, i: [_u(H, 0, (i - 1) % 7)])
idee("voisin de droite", "le chiffre de la place d'à côté (droite) au dernier tirage")(lambda H, i: [_u(H, 0, (i + 1) % 7)])
idee("diagonale gauche", "le chiffre de la place de gauche il y a 2 tirages")(lambda H, i: [_u(H, 1, (i - 1) % 7)])
idee("diagonale droite", "le chiffre de la place de droite il y a 2 tirages")(lambda H, i: [_u(H, 1, (i + 1) % 7)])
idee("écart des voisins", "le dernier chiffre de l'écart entre ce numéro et son voisin au dernier tirage")(
    lambda H, i: [abs(H[0][i] - H[0][i - 1]) % 10] if 0 < i < 5 else [])


# ---------- 6. présence dans les tirages récents (toutes places)
def _present(H, W, inverse=False):
    c = collections.Counter(x % 10 for t in range(min(W, len(H))) for x in H[t][:5])
    o = sorted(range(10), key=lambda u: -c[u])
    return o[::-1] if inverse else o


for W in (1, 3, 6):
    idee(f"présent {W}", f"les chiffres les plus présents (toutes places) dans les {W} derniers tirages")(lambda H, i, W=W: _present(H, W))
    idee(f"absent {W}", f"les chiffres absents (toutes places) des {W} derniers tirages")(lambda H, i, W=W: _present(H, W, True))


@idee("montée", "si le numéro de cette place a monté 2 fois de suite, les chiffres plus petits d'abord ; sinon les plus grands")
def _(H, i):
    if H[0][i] > H[1][i] > H[2][i]: return sorted(range(10), key=lambda u: (u - _u(H, 0, i)) % 10, reverse=True)
    if H[0][i] < H[1][i] < H[2][i]: return sorted(range(10), key=lambda u: (u - _u(H, 0, i)) % 10)
    return []


@idee("moyenne récente", "le dernier chiffre de la moyenne des 5 derniers numéros de cette place")
def _(H, i):
    m = round(sum(H[t][i] for t in range(5)) / 5)
    return [m % 10, (m + 1) % 10, (m - 1) % 10]


@idee("écart habituel", "le dernier numéro de cette place plus son écart le plus fréquent d'un tirage à l'autre")
def _(H, i):
    c = collections.Counter(H[t][i] - H[t + 1][i] for t in range(min(300, len(H) - 1)))
    return [(H[0][i] + e) % 10 for e, _ in c.most_common(4)]


# =====================================================================================
#  GRANDE RÉSERVE D'IDÉES (ajoutée le 12/11/2026) — le cerveau pioche dedans jusqu'à tout finir
# =====================================================================================
NP = ["n1", "n2", "n3", "n4", "n5", "e1", "e2"]


def _apres(H, i, cond, maxi=None):
    """chiffre le plus sorti à la place i juste après les tirages qui remplissent la condition."""
    c = collections.Counter(); n = len(H) if maxi is None else min(len(H), maxi)
    for t in range(1, n):
        if cond(H[t], t): c[_u(H, t - 1, i)] += 1
    return _ordre(c)


def _tr(x):
    return min(x // 10, 4)


# ---------- 7. « ce qui suit » : une condition sur chaque place du dernier tirage
for Q in range(7):
    idee(f"après le chiffre de {NP[Q]}", f"le chiffre le plus sorti ici après les tirages où {NP[Q]} finissait comme au dernier tirage")(
        lambda H, i, Q=Q: _apres(H, i, lambda d, t: d[Q] % 10 == H[0][Q] % 10))
    idee(f"après le numéro de {NP[Q]}", f"le chiffre le plus sorti ici après les tirages où {NP[Q]} était exactement le même numéro qu'au dernier tirage")(
        lambda H, i, Q=Q: _apres(H, i, lambda d, t: d[Q] == H[0][Q]))
    idee(f"après la tranche de {NP[Q]}", f"le chiffre le plus sorti ici après les tirages où {NP[Q]} était dans la même tranche et de même parité qu'au dernier tirage")(
        lambda H, i, Q=Q: _apres(H, i, lambda d, t: _tr(d[Q]) == _tr(H[0][Q]) and d[Q] % 2 == H[0][Q] % 2))
    idee(f"après {NP[Q]} d'il y a 2 tirages", f"le chiffre le plus sorti ici 2 tirages après ceux où {NP[Q]} finissait comme il y a 2 tirages")(
        lambda H, i, Q=Q: _ordre(collections.Counter(_u(H, t - 2, i) for t in range(2, len(H)) if H[t][Q] % 10 == H[1][Q] % 10)))
    idee(f"après {NP[Q]} deux fois", f"le chiffre le plus sorti ici après 2 tirages de suite où {NP[Q]} finissait comme aux 2 derniers")(
        lambda H, i, Q=Q: _apres(H[:-1], i, lambda d, t: d[Q] % 10 == H[0][Q] % 10 and H[t + 1][Q] % 10 == H[1][Q] % 10))
for Q1 in range(7):
    for Q2 in range(Q1 + 1, 7):
        idee(f"après les chiffres de {NP[Q1]} et {NP[Q2]}", f"le chiffre le plus sorti ici après les tirages où {NP[Q1]} et {NP[Q2]} finissaient comme au dernier tirage")(
            lambda H, i, Q1=Q1, Q2=Q2: _apres(H, i, lambda d, t: d[Q1] % 10 == H[0][Q1] % 10 and d[Q2] % 10 == H[0][Q2] % 10))

# ---------- 8. fréquences qui oublient peu à peu le passé, tendances
for DEMI in (4, 8, 16, 32, 64):
    def _f(H, i, DEMI=DEMI):
        c = collections.Counter()
        for t in range(min(len(H), DEMI * 6)): c[_u(H, t, i)] += 0.5 ** (t / DEMI)
        return _ordre(c)
    idee(f"mémoire courte {DEMI}", f"le chiffre le plus sorti ici, en comptant double les tirages récents (oubli en {DEMI} tirages)")(_f)
for A_, B_ in ((5, 20), (10, 40), (20, 80), (10, 100)):
    def _f(H, i, A_=A_, B_=B_, sens=1):
        r = collections.Counter(_u(H, t, i) for t in range(min(A_, len(H)))); l = collections.Counter(_u(H, t, i) for t in range(A_, min(B_, len(H))))
        return sorted(range(10), key=lambda u: -sens * (r[u] / A_ - l[u] / max(1, B_ - A_)))
    idee(f"en hausse {A_}/{B_}", f"le chiffre qui sort plus souvent ici sur les {A_} derniers tirages que sur les {B_} d'avant")(_f)
    idee(f"en baisse {A_}/{B_}", f"le chiffre qui sort moins souvent ici sur les {A_} derniers tirages que sur les {B_} d'avant")(
        lambda H, i, f=_f: f(H, i, sens=-1))


def _ecarts(H, i, n=600):
    """pour chaque chiffre : retard actuel et écart moyen entre deux sorties à cette place."""
    der = {}; ecarts = collections.defaultdict(list)
    for t in range(min(len(H), n)):
        u = _u(H, t, i)
        if u in der: ecarts[u].append(t - der[u])
        der.setdefault(u, t) if False else None
        der[u] = t
    prem = {}
    for t in range(min(len(H), n)): prem.setdefault(_u(H, t, i), t)
    return prem, {u: (sum(v) / len(v) if v else 10.0) for u, v in ecarts.items()}


@idee("dû", "le chiffre dont le retard actuel dépasse le plus son écart moyen à cette place")
def _(H, i):
    r, m = _ecarts(H, i); return sorted(range(10), key=lambda u: -(r.get(u, 99) - m.get(u, 10)))


@idee("à l'heure", "le chiffre dont le retard actuel est le plus proche de son écart moyen à cette place")
def _(H, i):
    r, m = _ecarts(H, i); return sorted(range(10), key=lambda u: abs(r.get(u, 99) - m.get(u, 10)))


@idee("pas encore dû", "le chiffre sorti récemment mais dont l'écart moyen est court (il revient vite)")
def _(H, i):
    r, m = _ecarts(H, i); return sorted(range(10), key=lambda u: m.get(u, 10) + r.get(u, 99) * 0.3)


@idee("retard rang 2", "le 2e chiffre le plus en retard à cette place, puis le 3e")
def _(H, i):
    o = _retard(H, i); return o[1:4] + o[:1]


@idee("retard toutes places", "le chiffre le plus en retard dans tout le tirage (les 5 numéros)")
def _(H, i):
    vu = {}
    for t in range(min(len(H), 100)):
        for x in H[t][:5]: vu.setdefault(x % 10, t)
    return sorted(range(10), key=lambda u: -vu.get(u, 999))


# ---------- 9. cycles et retours en arrière (tous les pas)
for K in list(range(2, 31)) + [39, 52, 78, 104, 156, 208]:
    if f"cycle {K}" not in IDEES:
        idee(f"cycle {K}", f"le chiffre le plus sorti à cette place tous les {K} tirages")(
            lambda H, i, K=K: _ordre(collections.Counter(_u(H, t, i) for t in range(K - 1, min(len(H), K * 40), K))))
for K in list(range(2, 21)) + [26, 39, 52, 78, 104, 156, 208]:
    if f"il y a {K} tirages" not in IDEES:
        idee(f"il y a {K} tirages", f"le chiffre sorti à cette place il y a {K} tirages")(lambda H, i, K=K: [_u(H, K - 1, i)] if len(H) >= K else [])
for DQ in (-2, -1, 1, 2):
    for LAG in (1, 2, 3, 4):
        idee(f"glisse {DQ:+d} lag {LAG}", f"le chiffre de la place {'à gauche' if DQ < 0 else 'à droite'} ({abs(DQ)} cran) il y a {LAG} tirage(s)")(
            lambda H, i, DQ=DQ, LAG=LAG: [_u(H, LAG - 1, (i + DQ) % 7)])

# ---------- 10. calculs : toutes les petites formules sur les 2 derniers numéros de la place
for a in (1, 2, 3):
    for b in (-2, -1, 0, 1, 2):
        for c in (-3, -2, -1, 0, 1, 2, 3):
            if (a, b, c) in ((1, 0, 0),): continue
            idee(f"formule {a}x{b:+d}y{c:+d}", f"le dernier chiffre de {a} × dernier numéro {b:+d} × avant-dernier {c:+d}")(
                lambda H, i, a=a, b=b, c=c: [(a * H[0][i] + b * H[1][i] + c) % 10])
for Q in range(7):
    idee(f"plus {NP[Q]}", f"le dernier chiffre de (numéro de cette place + {NP[Q]}) du dernier tirage")(lambda H, i, Q=Q: [(H[0][i] + H[0][Q]) % 10] if Q != i else [])
    idee(f"moins {NP[Q]}", f"le dernier chiffre de l'écart entre le numéro de cette place et {NP[Q]} au dernier tirage")(lambda H, i, Q=Q: [abs(H[0][i] - H[0][Q]) % 10] if Q != i else [])
    idee(f"fois {NP[Q]}", f"le dernier chiffre de (numéro de cette place × {NP[Q]}) du dernier tirage")(lambda H, i, Q=Q: [(H[0][i] * H[0][Q]) % 10] if Q != i else [])
idee("racine du tirage", "la somme des chiffres de tous les numéros du dernier tirage, réduite à un chiffre")(
    lambda H, i: [(sum(int(ch) for x in H[0][:5] for ch in str(x)) - 1) % 9 + 1])
idee("racine du numéro", "la somme des chiffres du dernier numéro de cette place, réduite à un chiffre")(lambda H, i: [(H[0][i] - 1) % 9 + 1])
idee("miroir 51", "le dernier chiffre de 51 moins le dernier numéro de cette place")(lambda H, i: [(51 - H[0][i]) % 10])
idee("miroir 50", "le dernier chiffre de 50 moins le dernier numéro de cette place")(lambda H, i: [(50 - H[0][i]) % 10])
idee("miroir 13", "le dernier chiffre de 13 moins le dernier numéro de cette place (pour les étoiles)")(lambda H, i: [(13 - H[0][i]) % 10])
idee("chiffres inversés", "les deux chiffres du dernier numéro de cette place, inversés")(lambda H, i: [H[0][i] // 10, H[0][i] % 10])
idee("rang du tirage", "le dernier chiffre du nombre de tirages déjà sortis")(lambda H, i: [(len(H) + 1) % 10])
idee("rang plus place", "le dernier chiffre du nombre de tirages déjà sortis plus le numéro de la place")(lambda H, i: [(len(H) + 1 + i) % 10])
idee("somme étoiles plus numéro", "le dernier chiffre de (numéro de cette place + les 2 étoiles) du dernier tirage")(lambda H, i: [(H[0][i] + H[0][5] + H[0][6]) % 10])
idee("écart max-min", "le dernier chiffre de l'écart entre n5 et n1 du dernier tirage")(lambda H, i: [(H[0][4] - H[0][0]) % 10])
idee("moyenne du tirage", "le dernier chiffre de la moyenne des 5 numéros du dernier tirage")(lambda H, i: [round(sum(H[0][:5]) / 5) % 10])
idee("médiane du tirage", "le chiffre de n3 du dernier tirage (le numéro du milieu)")(lambda H, i: [H[0][2] % 10])
for W in (3, 5, 8, 12):
    idee(f"moyenne {W}", f"le dernier chiffre de la moyenne des {W} derniers numéros de cette place, puis ses voisins")(
        lambda H, i, W=W: [(m := round(sum(H[t][i] for t in range(W)) / W)) % 10, (m + 1) % 10, (m - 1) % 10])
    idee(f"médiane {W}", f"le dernier chiffre du numéro du milieu parmi les {W} derniers de cette place")(
        lambda H, i, W=W: [sorted(H[t][i] for t in range(W))[W // 2] % 10])
    idee(f"le plus fréquent {W}", f"le numéro entier le plus sorti à cette place sur {W * 20} tirages, puis les suivants")(
        lambda H, i, W=W: [x % 10 for x, _ in collections.Counter(H[t][i] for t in range(min(len(H), W * 20))).most_common(5)])


def _droite(H, i, W):
    """prolonge la tendance (droite) des W derniers numéros de la place."""
    ys = [H[t][i] for t in range(W)][::-1]; n = W; mx = (n - 1) / 2; my = sum(ys) / n
    b = sum((x - mx) * (y - my) for x, y in enumerate(ys)) / sum((x - mx) ** 2 for x in range(n))
    p = round(my + b * (n - mx)); return [p % 10, (p + 1) % 10, (p - 1) % 10]


for W in (3, 4, 6, 10):
    idee(f"tendance {W}", f"le numéro qui prolonge la tendance des {W} derniers numéros de cette place")(lambda H, i, W=W: _droite(H, i, W))


# ---------- 11. mouvements : monter, descendre, écarts
def _delta(H, i, cond, n=1500):
    c = collections.Counter()
    for t in range(1, min(len(H) - 1, n)):
        if cond(H[t][i] - H[t + 1][i]): c[H[t - 1][i] - H[t][i]] += 1
    return [(H[0][i] + e) % 10 for e, _ in c.most_common(5)]


idee("après une montée", "l'écart le plus fréquent après une montée de même taille que la dernière à cette place")(
    lambda H, i: _delta(H, i, lambda d, d0=H[0][i] - H[1][i]: abs(d - d0) <= 1))
idee("après le même sens", "l'écart le plus fréquent après un mouvement dans le même sens que le dernier à cette place")(
    lambda H, i: _delta(H, i, lambda d, d0=H[0][i] - H[1][i]: (d > 0) == (d0 > 0) and (d == 0) == (d0 == 0)))
idee("après un grand saut", "l'écart le plus fréquent après un saut aussi grand que le dernier (à 3 près) à cette place")(
    lambda H, i: _delta(H, i, lambda d, d0=H[0][i] - H[1][i]: abs(abs(d) - abs(d0)) <= 3))
idee("écart inverse", "le dernier numéro de cette place moins l'écart qu'il vient de faire (retour en arrière)")(
    lambda H, i: [(2 * H[1][i] - H[0][i]) % 10, H[1][i] % 10])
idee("retour à la moyenne", "le numéro de cette place revient vers sa moyenne habituelle")(
    lambda H, i: [(m := round((H[0][i] + sum(H[t][i] for t in range(min(300, len(H)))) / min(300, len(H))) / 2)) % 10, (m + 1) % 10, (m - 1) % 10])
for LARG in (1, 2, 4):
    idee(f"voisinage {LARG}", f"les numéros à {LARG} près du dernier numéro de cette place")(
        lambda H, i, LARG=LARG: [(H[0][i] + e) % 10 for e in range(-LARG, LARG + 1) if e])
    idee(f"écart avec le voisin {LARG}", f"après les tirages où l'écart avec le numéro de gauche était le même (à {LARG} près)")(
        lambda H, i, LARG=LARG: _apres(H, i, lambda d, t: abs((d[i] - d[i - 1]) - (H[0][i] - H[0][i - 1])) <= LARG) if 0 < i < 5 else [])


# ---------- 12. tirages jumeaux : toutes les façons de ressembler au dernier tirage
def _forme(nom, texte, cle):
    idee(nom, texte)(lambda H, i: _apres(H, i, lambda d, t, k=cle(H[0]): cle(d) == k))


_forme("même parité", "après les tirages qui avaient le même nombre de numéros pairs", lambda d: sum(x % 2 for x in d[:5]))
_forme("même parité place par place", "après les tirages pairs et impairs aux mêmes places", lambda d: tuple(x % 2 for x in d[:5]))
_forme("mêmes tranches", "après les tirages qui avaient les numéros dans les mêmes tranches (1-9, 10-19…)", lambda d: tuple(_tr(x) for x in d[:5]))
_forme("même nombre de tranches", "après les tirages qui utilisaient autant de tranches différentes", lambda d: len({_tr(x) for x in d[:5]}))
_forme("même tranche n1 n5", "après les tirages qui avaient n1 et n5 dans les mêmes tranches", lambda d: (_tr(d[0]), _tr(d[4])))
_forme("même tranche n2 n4", "après les tirages qui avaient n2 et n4 dans les mêmes tranches", lambda d: (_tr(d[1]), _tr(d[3])))
_forme("mêmes étoiles paires", "après les tirages dont les étoiles avaient la même parité", lambda d: (d[5] % 2, d[6] % 2))
_forme("même écart d'étoiles", "après les tirages dont l'écart entre les 2 étoiles était le même", lambda d: d[6] - d[5])
_forme("même somme d'étoiles", "après les tirages dont la somme des étoiles était la même", lambda d: d[5] + d[6])
_forme("même e1", "après les tirages qui avaient la même première étoile", lambda d: d[5])
_forme("même e2", "après les tirages qui avaient la même deuxième étoile", lambda d: d[6])
_forme("même n1", "après les tirages qui avaient le même n1", lambda d: d[0])
_forme("même n5", "après les tirages qui avaient le même n5", lambda d: d[4])
_forme("mêmes doublons d'unités", "après les tirages qui avaient autant de numéros finissant pareil", lambda d: 5 - len({x % 10 for x in d[:5]}))
_forme("même unité la plus présente", "après les tirages dont le chiffre le plus présent était le même", lambda d: collections.Counter(x % 10 for x in d[:5]).most_common(1)[0][0])
_forme("même nombre de suites", "après les tirages qui avaient autant de numéros qui se suivent", lambda d: sum(d[k + 1] - d[k] == 1 for k in range(4)))
_forme("même étendue", "après les tirages dont l'écart entre n1 et n5 était proche (par 5)", lambda d: (d[4] - d[0]) // 5)
_forme("même somme par 10", "après les tirages dont la somme des numéros était dans la même dizaine", lambda d: sum(d[:5]) // 10)
_forme("même somme des unités", "après les tirages dont la somme des derniers chiffres était la même", lambda d: sum(x % 10 for x in d[:5]))
_forme("même plus grand écart", "après les tirages dont le plus grand trou entre deux numéros était au même endroit", lambda d: max(range(4), key=lambda k: d[k + 1] - d[k]))
_forme("même nombre de petits", "après les tirages qui avaient autant de numéros sous 26", lambda d: sum(x <= 25 for x in d[:5]))
_forme("même nombre de premiers", "après les tirages qui avaient autant de nombres premiers", lambda d: sum(x in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47) for x in d[:5]))
_forme("même nombre de multiples de 3", "après les tirages qui avaient autant de multiples de 3", lambda d: sum(x % 3 == 0 for x in d[:5]))
_forme("même nombre de multiples de 5", "après les tirages qui avaient autant de numéros finissant par 0 ou 5", lambda d: sum(x % 5 == 0 for x in d[:5]))
for MINI in (1, 3):
    idee(f"jumeaux {MINI} numéro(s)", f"après les tirages qui avaient au moins {MINI} numéro(s) du dernier tirage")(lambda H, i, MINI=MINI: _jumeaux(H, i, MINI))
idee("jumeaux même place", "après les tirages qui avaient un numéro du dernier tirage exactement à la même place")(
    lambda H, i: _apres(H, i, lambda d, t: any(d[q] == H[0][q] for q in range(5))))
idee("jumeaux numéro et étoile", "après les tirages qui avaient un numéro et une étoile du dernier tirage")(
    lambda H, i: _apres(H, i, lambda d, t: set(d[:5]) & set(H[0][:5]) and set(d[5:]) & set(H[0][5:])))
idee("jumeaux recopiés", "après les tirages qui, comme le dernier, reprenaient un numéro du tirage d'avant")(
    lambda H, i: _apres(H[:-1], i, lambda d, t: bool(set(d[:5]) & set(H[t + 1][:5])) == bool(set(H[0][:5]) & set(H[1][:5]))))
for KNN in (10, 25, 60, 150):
    def _f(H, i, KNN=KNN):
        d0 = H[0]; proches = sorted(range(1, len(H)), key=lambda t: sum(abs(H[t][q] - d0[q]) for q in range(5)))[:KNN]
        return _ordre(collections.Counter(_u(H, t - 1, i) for t in proches))
    idee(f"les {KNN} plus proches", f"après les {KNN} tirages les plus proches du dernier (numéro par numéro)")(_f)
    def _g(H, i, KNN=KNN):
        d0 = H[0]; proches = sorted(range(1, len(H) - 1), key=lambda t: sum(abs(H[t][q] - d0[q]) + abs(H[t + 1][q] - H[1][q]) for q in range(5)))[:KNN]
        return _ordre(collections.Counter(_u(H, t - 1, i) for t in proches))
    idee(f"les {KNN} plus proches sur 2 tirages", f"après les {KNN} moments les plus proches des 2 derniers tirages")(_g)

# ---------- 13. présence, répétitions, voisinage entre places
for W in (2, 4, 8, 12, 20):
    if f"présent {W}" not in IDEES:
        idee(f"présent {W}", f"les chiffres les plus présents (toutes places) dans les {W} derniers tirages")(lambda H, i, W=W: _present(H, W))
        idee(f"absent {W}", f"les chiffres absents (toutes places) des {W} derniers tirages")(lambda H, i, W=W: _present(H, W, True))
idee("chiffres des étoiles", "les chiffres des 2 étoiles du dernier tirage")(lambda H, i: [H[0][5] % 10, H[0][6] % 10])
idee("chiffres en double", "les chiffres présents 2 fois ou plus dans le dernier tirage")(
    lambda H, i: [u for u, c in collections.Counter(x % 10 for x in H[0][:5]).most_common() if c >= 2])
idee("chiffres seuls", "les chiffres présents une seule fois dans le dernier tirage")(
    lambda H, i: [u for u, c in collections.Counter(x % 10 for x in H[0][:5]).items() if c == 1])
idee("répété 2 fois", "si le chiffre de cette place est sorti 2 fois de suite, les autres d'abord ; sinon lui d'abord")(
    lambda H, i: ([u for u in _retard(H, i) if u != _u(H, 0, i)] if _u(H, 0, i) == _u(H, 1, i) else [_u(H, 0, i)]))
idee("jamais suivi", "les chiffres qui n'ont presque jamais suivi le chiffre du dernier tirage à cette place")(
    lambda H, i: sorted(range(10), key=lambda u, c=collections.Counter(_u(H, t - 1, i) for t in range(1, len(H)) if _u(H, t, i) == _u(H, 0, i)): c[u]))
idee("colonne récente", "le chiffre le plus présent à cette place et aux 2 places voisines sur 6 tirages")(
    lambda H, i: _ordre(collections.Counter(_u(H, t, q % 7) for t in range(6) for q in (i - 1, i, i + 1))))
idee("zigzag", "le chiffre d'il y a 2 tirages à cette place (un coup sur deux)")(lambda H, i: [_u(H, 1, i), _u(H, 3, i)])
idee("alternance", "si les 2 derniers chiffres de cette place alternent, celui qui doit revenir")(
    lambda H, i: [_u(H, 1, i)] if _u(H, 0, i) == _u(H, 2, i) and _u(H, 0, i) != _u(H, 1, i) else [])

# ---------- 14. contraires : chaque idée qui classe les 10 chiffres a aussi son contraire
for _n, (_t, _f) in list(IDEES.items()):
    if _n.startswith(("après ", "suite", "jumeaux", "même", "les ", "cycle", "mémoire")):
        idee("contraire de " + _n, "le contraire : " + _t + " (les moins sortis d'abord)")(
            lambda H, i, f=_f: (lambda o: [u for u in range(10) if u not in o] + o[::-1])(f(H, i)))


# =====================================================================================
#  IDÉES POUR LA TRANCHE (1-9, 10-19, 20-29, 30-39, 40-50) : rendent les tranches de la plus
#  probable à la moins probable pour la place i. Le cerveau s'en sert pour passer du chiffre au numéro.
# =====================================================================================
TRANCHES = {}


def tranche(nom, texte):
    def deco(f):
        TRANCHES[nom] = (texte, f); return f
    return deco


def _otr(c):
    return [k for k, _ in sorted(c.items(), key=lambda x: -x[1])]


for W in (5, 10, 20, 40, 100):
    tranche(f"tranche fréquente {W}", f"la tranche la plus sortie à cette place sur les {W} derniers tirages")(
        lambda H, i, W=W: _otr(collections.Counter(_tr(H[t][i]) for t in range(min(W, len(H))))))
tranche("même tranche", "la tranche du dernier tirage à cette place")(lambda H, i: [_tr(H[0][i])])
tranche("tranche d'il y a 2 tirages", "la tranche d'il y a 2 tirages à cette place")(lambda H, i: [_tr(H[1][i])])
tranche("suite de tranche", "la tranche qui suit le plus souvent celle du dernier tirage à cette place")(
    lambda H, i: _otr(collections.Counter(_tr(H[t - 1][i]) for t in range(1, len(H)) if _tr(H[t][i]) == _tr(H[0][i]))))
tranche("suite de 2 tranches", "la tranche qui suit le plus souvent les tranches des 2 derniers tirages à cette place")(
    lambda H, i: _otr(collections.Counter(_tr(H[t - 1][i]) for t in range(1, len(H) - 1) if _tr(H[t][i]) == _tr(H[0][i]) and _tr(H[t + 1][i]) == _tr(H[1][i]))))
tranche("suite du numéro", "la tranche qui suit le plus souvent le numéro exact du dernier tirage à cette place")(
    lambda H, i: _otr(collections.Counter(_tr(H[t - 1][i]) for t in range(1, len(H)) if H[t][i] == H[0][i])))
tranche("tranche après mêmes tranches", "la tranche la plus sortie ici après les tirages rangés dans les mêmes tranches que le dernier")(
    lambda H, i: _otr(collections.Counter(_tr(H[t - 1][i]) for t in range(1, len(H)) if all(_tr(H[t][q]) == _tr(H[0][q]) for q in range(5)))))
tranche("tranche après même somme", "la tranche la plus sortie ici après les tirages de somme proche de celle du dernier")(
    lambda H, i: _otr(collections.Counter(_tr(H[t - 1][i]) for t in range(1, len(H)) if abs(sum(H[t][:5]) - sum(H[0][:5])) <= 5)))
tranche("tranche après jumeaux", "la tranche la plus sortie ici après les tirages qui avaient 2 numéros du dernier")(
    lambda H, i: _otr(collections.Counter(_tr(H[t - 1][i]) for t in range(1, len(H)) if len(set(H[t][:5]) & set(H[0][:5])) >= 2)))
tranche("tranche après étoile", "la tranche la plus sortie ici après les tirages qui avaient une étoile du dernier")(
    lambda H, i: _otr(collections.Counter(_tr(H[t - 1][i]) for t in range(1, len(H)) if set(H[t][5:]) & set(H[0][5:]))))
tranche("retour à la moyenne", "la tranche du milieu entre le dernier numéro et la moyenne de cette place")(
    lambda H, i: [_tr(round((H[0][i] + sum(H[t][i] for t in range(min(300, len(H)))) / min(300, len(H))) / 2))])
tranche("tranche en retard", "la tranche pas sortie depuis le plus longtemps à cette place")(
    lambda H, i: sorted(range(5), key=lambda k: -next((t for t in range(min(len(H), 300)) if _tr(H[t][i]) == k), 999)))
tranche("tranche des proches", "la tranche la plus sortie ici après les 30 tirages les plus proches du dernier")(
    lambda H, i: _otr(collections.Counter(_tr(H[t - 1][i]) for t in sorted(range(1, len(H)), key=lambda t: sum(abs(H[t][q] - H[0][q]) for q in range(5)))[:30])))
tranche("tranche tendance", "la tranche du numéro qui prolonge la tendance des 4 derniers numéros de cette place")(
    lambda H, i: [_tr(max(1, min(50, 2 * H[0][i] - H[1][i]))), _tr(H[0][i])])
for Q in range(5):
    tranche(f"tranche après celle de {NP[Q]}", f"la tranche la plus sortie ici après les tirages où {NP[Q]} était dans la même tranche qu'au dernier")(
        lambda H, i, Q=Q: _otr(collections.Counter(_tr(H[t - 1][i]) for t in range(1, len(H)) if _tr(H[t][Q]) == _tr(H[0][Q]))))
for K in (2, 3, 4, 5, 7, 52, 104):
    tranche(f"tranche cycle {K}", f"la tranche la plus sortie à cette place tous les {K} tirages")(
        lambda H, i, K=K: _otr(collections.Counter(_tr(H[t][i]) for t in range(K - 1, min(len(H), K * 40), K))))
tranche("tranche du voisin", "une tranche au-dessus de celle du numéro de gauche déjà choisi au dernier tirage")(
    lambda H, i: [min(4, _tr(H[0][i - 1]) + 1), _tr(H[0][i - 1])] if 0 < i < 5 else [])


# =====================================================================================
#  SES PROPRES IDÉES : quand la réserve est finie, le cerveau en invente lui-même.
#  Chaque invention est une recette (gardée dans donnees/idees_inventees.json) qu'il fabrique en
#  mélangeant ou en transformant ce qui existe : fusion de 2 ou 3 idées (surtout celles qu'il a
#  adoptées), nouvelle formule, nouvelle condition « après… », nouvelle fenêtre, nouveau cycle.
# =====================================================================================
import json, os
_F_INV = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "donnees", "idees_inventees.json")
_KINDS = {"chiffre": (lambda x: x % 10, "finissait pareil"), "tranche": (_tr, "était dans la même tranche"),
          "parité": (lambda x: x % 2, "avait la même parité"), "numéro": (lambda x: x, "était le même numéro")}


def _construire(spec):
    t = spec["type"]
    if t == "fusion":
        noms = [n for n in spec["idees"] if n in IDEES]
        def f(H, i):
            sc = collections.Counter()
            for n in noms:
                for r, u in enumerate(IDEES[n][1](H, i)[:6]): sc[u] += 6 - r
            return _ordre(sc)
        return "le mélange de : " + " + ".join("« " + n + " »" for n in noms), f
    if t == "formule":
        a, b, c, d, q = spec["a"], spec["b"], spec["c"], spec["d"], spec["q"]
        return (f"le dernier chiffre de {a} × dernier numéro {b:+d} × avant-dernier {d:+d} × {NP[q]} {c:+d}",
                lambda H, i: [(a * H[0][i] + b * H[1][i] + d * H[0][q] + c) % 10])
    if t == "apres":
        conds = [(q, k, lag) for q, k, lag in spec["conds"]]
        def f(H, i):
            c = collections.Counter(); L = max(l for _, _, l in conds)
            for t_ in range(1, len(H) - L):
                if all(_KINDS[k][0](H[t_ + l][q]) == _KINDS[k][0](H[l][q]) for q, k, l in conds): c[_u(H, t_ - 1, i)] += 1
            return _ordre(c)
        return "le chiffre le plus sorti ici après les tirages où " + " et ".join(
            f"{NP[q]} {_KINDS[k][1]}" + (" (un tirage plus tôt)" if l else "") for q, k, l in conds), f
    if t == "fenetre":
        W, demi = spec["W"], spec["demi"]
        def f(H, i):
            c = collections.Counter()
            for t_ in range(min(W, len(H))): c[_u(H, t_, i)] += 0.5 ** (t_ / demi)
            return _ordre(c)
        return f"le chiffre le plus sorti ici sur {W} tirages, avec un oubli en {demi} tirages", f
    if t == "cycle":
        K, dec = spec["K"], spec["dec"]
        return (f"le chiffre le plus sorti ici tous les {K} tirages, décalé de {dec}",
                lambda H, i: _ordre(collections.Counter(_u(H, t_, i) for t_ in range((K - 1 + dec) % K, min(len(H), K * 40), K))))
    if t == "filtre":
        base, garde = spec["idee"], spec["garde"]
        def f(H, i):
            o = IDEES[base][1](H, i) if base in IDEES else []
            ok = set(IDEES[garde][1](H, i)[:5]) if garde in IDEES else set()
            return [u for u in o if u in ok]
        return f"« {base} », mais seulement les chiffres que « {garde} » garde aussi", f


def _charger_inventions():
    try: specs = json.load(open(_F_INV))
    except Exception: specs = []
    for s in specs:
        try:
            txt, f = _construire(s); IDEES[s["nom"]] = (txt, f)
        except Exception: pass
    return specs


def inventer(rng, adoptees=()):
    """Fabrique une idée nouvelle, l'enregistre et rend son nom."""
    specs = _charger_inventions()
    noms = [n for n in IDEES if not n.startswith("invention")]
    bons = [n for n in adoptees if n in IDEES] or noms
    t = rng.choice(["fusion", "fusion", "fusion", "formule", "apres", "apres", "fenetre", "cycle", "filtre", "filtre"])
    if t == "fusion": s = {"type": t, "idees": [rng.choice(bons)] + rng.sample(noms, rng.choice([1, 2]))}
    elif t == "formule": s = {"type": t, "a": rng.randint(1, 4), "b": rng.randint(-3, 3), "c": rng.randint(-4, 4), "d": rng.randint(-2, 2), "q": rng.randrange(7)}
    elif t == "apres": s = {"type": t, "conds": [[rng.randrange(7), rng.choice(list(_KINDS)), rng.choice([0, 0, 1])] for _ in range(rng.choice([1, 2, 2, 3]))]}
    elif t == "fenetre": s = {"type": t, "W": rng.choice([6, 9, 12, 18, 25, 45, 70, 150, 250]), "demi": rng.choice([2, 3, 6, 12, 25, 50, 100])}
    elif t == "cycle": s = {"type": t, "K": rng.randint(2, 60), "dec": rng.randint(0, 5)}
    else: s = {"type": t, "idee": rng.choice(bons), "garde": rng.choice(noms)}
    lieu = os.environ.get("TIRAGES_LIEU", "M")
    s["nom"] = f"invention {lieu}{sum(1 for x in specs if x['nom'].startswith('invention ' + lieu)) + 1}"
    txt, f = _construire(s); IDEES[s["nom"]] = (txt, f)
    specs.append(s); json.dump(specs, open(_F_INV, "w"), ensure_ascii=False)
    return s["nom"]


_charger_inventions()
