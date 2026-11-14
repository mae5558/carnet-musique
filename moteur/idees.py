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
#  TROISIÈME RÉSERVE (14/11/2026) : familles nouvelles, jamais essayées. Chaque idée a un nom.
# =====================================================================================
import datetime as _dt
_DATES = {}


def _date_suivante(H):
    """Date du tirage cherché (mardi → vendredi, vendredi → mardi), retrouvée d'après le dernier tirage connu."""
    if not _DATES:
        try:
            from . import config as _C
            for d, t in _C.lire_tirages(): _DATES[tuple(t)] = _dt.datetime.strptime(d, "%d-%m-%Y").date()
        except Exception: pass
    d = _DATES.get(tuple(H[0]))
    if d is None: return None
    return d + _dt.timedelta(days=3 if d.weekday() == 1 else 4 if d.weekday() == 4 else 3)


def _date_de(H, t):
    _date_suivante(H); return _DATES.get(tuple(H[t]))


# ---------- A. LE CALENDRIER
def _cal(nom, texte, f):
    idee(nom, texte)(lambda H, i: (lambda d: f(d, H, i) if d else [])(_date_suivante(H)))


_cal("Almanach", "le dernier chiffre du jour du mois du tirage cherché", lambda d, H, i: [d.day % 10])
_cal("Almanach du mois", "le dernier chiffre du mois du tirage cherché", lambda d, H, i: [d.month % 10])
_cal("Almanach jour plus mois", "le dernier chiffre de (jour + mois) du tirage cherché", lambda d, H, i: [(d.day + d.month) % 10])
_cal("Almanach racine", "la date du tirage cherché réduite à un seul chiffre", lambda d, H, i: [(d.day + d.month + d.year - 1) % 9 + 1])
_cal("Almanach semaine", "le dernier chiffre du numéro de la semaine du tirage cherché", lambda d, H, i: [d.isocalendar()[1] % 10])
_cal("Almanach jour de l'année", "le dernier chiffre du numéro du jour dans l'année", lambda d, H, i: [d.timetuple().tm_yday % 10])
_cal("Almanach plus place", "le dernier chiffre de (jour du mois + numéro de la place)", lambda d, H, i: [(d.day + i + 1) % 10])
_cal("Anniversaire du jour", "le chiffre le plus sorti à cette place les mêmes jours du mois",
     lambda d, H, i: _ordre(collections.Counter(_u(H, t, i) for t in range(len(H)) if (_date_de(H, t) or d.replace(day=1)).day == d.day and _date_de(H, t))))
_cal("Anniversaire du mois", "le chiffre le plus sorti à cette place pendant le même mois, toutes années",
     lambda d, H, i: _ordre(collections.Counter(_u(H, t, i) for t in range(len(H)) if _date_de(H, t) and _date_de(H, t).month == d.month)))
_cal("Anniversaire de la saison", "le chiffre le plus sorti à cette place à 10 jours près de la même date, toutes années",
     lambda d, H, i: _ordre(collections.Counter(_u(H, t, i) for t in range(len(H)) if _date_de(H, t) and abs((_date_de(H, t).timetuple().tm_yday - d.timetuple().tm_yday + 182) % 365 - 182) <= 10)))
_cal("Anniversaire de la quinzaine", "le chiffre le plus sorti à cette place dans la même moitié du mois et le même jour de la semaine",
     lambda d, H, i: _ordre(collections.Counter(_u(H, t, i) for t in range(min(len(H), 600)) if _date_de(H, t) and (_date_de(H, t).day <= 15) == (d.day <= 15) and _date_de(H, t).weekday() == d.weekday())))
_cal("Anniversaire du début de mois", "le chiffre le plus sorti à cette place au même rang de tirage dans le mois (1er, 2e, 3e…)",
     lambda d, H, i: _ordre(collections.Counter(_u(H, t, i) for t in range(min(len(H), 800)) if _date_de(H, t) and (_date_de(H, t).day - 1) // 4 == (d.day - 1) // 4)))
_cal("Anniversaire de l'année", "le chiffre sorti à cette place au tirage le plus proche de la même date, un an avant puis deux ans avant",
     lambda d, H, i: [_u(H, t, i) for y in (1, 2, 3) for t in [min(range(len(H)), key=lambda t: abs(((_date_de(H, t) or d) - d.replace(year=d.year - y)).days) if _date_de(H, t) else 9999)]])


# ---------- B. LES RYTHMES (pair/impair, haut/bas, aller-retour)
def _rythme(nom, texte, cle, L=3):
    def f(H, i):
        motif = tuple(cle(H[t][i]) for t in range(L)); c = collections.Counter()
        for t in range(1, len(H) - L):
            if tuple(cle(H[t + k][i]) for k in range(L)) == motif: c[_u(H, t - 1, i)] += 1
        return _ordre(c)
    idee(nom, texte)(f)


for L_ in (2, 3, 4, 5):
    _rythme(f"Métronome {L_}", f"après le même enchaînement pair/impair des {L_} derniers numéros de cette place", lambda x: x % 2, L_)
    _rythme(f"Balance {L_}", f"après le même enchaînement petit chiffre / grand chiffre (0-4 ou 5-9) des {L_} derniers", lambda x: (x % 10) >= 5, L_)
    _rythme(f"Marée {L_}", f"après le même enchaînement de tranches des {L_} derniers numéros de cette place", _tr, L_)
_rythme("Tiers", "après le même enchaînement de tiers de chiffre (0-3, 4-6, 7-9) des 3 derniers", lambda x: (x % 10 > 3) + (x % 10 > 6), 3)


@idee("Boomerang", "le chiffre parti au dernier tirage qui revient le plus souvent juste après (aller-retour)")
def _(H, i):
    c = collections.Counter(_u(H, t - 1, i) for t in range(1, len(H) - 1) if _u(H, t - 1, i) == _u(H, t + 1, i) != _u(H, t, i))
    return [_u(H, 1, i)] + [u for u in _ordre(c) if u != _u(H, 1, i)][:3]


@idee("Escalier", "si les 3 derniers chiffres montent ou descendent du même pas, la marche suivante")
def _(H, i):
    a, b, c = _u(H, 0, i), _u(H, 1, i), _u(H, 2, i)
    return [(a + (a - b)) % 10] if (a - b) % 10 == (b - c) % 10 else []


@idee("Ressort", "plus un chiffre a été répété à cette place, plus il doit lâcher : les autres d'abord, du plus en retard au moins")
def _(H, i):
    n = 1
    while n < 6 and _u(H, n, i) == _u(H, 0, i): n += 1
    return [u for u in _retard(H, i) if u != _u(H, 0, i)] if n >= 2 else []


@idee("Pendule", "le chiffre à égale distance, de l'autre côté de la moyenne des 10 derniers chiffres de cette place")
def _(H, i):
    m = sum(_u(H, t, i) for t in range(10)) / 10
    return [round(2 * m - _u(H, 0, i)) % 10]


@idee("Sablier", "le chiffre dont l'attente actuelle est la plus fréquente dans son histoire à cette place")
def _(H, i):
    att = {}; hist = collections.defaultdict(collections.Counter); der = {}
    for t in range(min(len(H), 800) - 1, -1, -1):
        u = _u(H, t, i)
        if u in der: hist[u][der[u] - t] += 1
        der[u] = t
    for u in range(10): att[u] = der.get(u, 999) + 1
    return sorted(range(10), key=lambda u: -hist[u][att[u]] / (sum(hist[u].values()) or 1))


# ---------- C. LES EMPREINTES (tirages qui se ressemblent par leur forme)
def _empreinte(nom, texte, vec, K=30):
    def f(H, i):
        v0 = vec(H, 0); proches = sorted(range(1, min(len(H), 1500)), key=lambda t: sum(abs(a - b) for a, b in zip(vec(H, t), v0)))[:K]
        return _ordre(collections.Counter(_u(H, t - 1, i) for t in proches))
    idee(nom, texte)(f)


for K_ in (15, 40, 100):
    _empreinte(f"Empreinte des écarts {K_}", f"après les {K_} tirages dont les écarts entre numéros ressemblent le plus à ceux du dernier", lambda H, t: [H[t][k + 1] - H[t][k] for k in range(4)], K_)
    _empreinte(f"Empreinte des chiffres {K_}", f"après les {K_} tirages dont les derniers chiffres ressemblent le plus à ceux du dernier", lambda H, t: [x % 10 for x in H[t][:5]], K_)
    _empreinte(f"Empreinte complète {K_}", f"après les {K_} tirages les plus proches du dernier, numéros et étoiles", lambda H, t: list(H[t][:5]) + [3 * x for x in H[t][5:]], K_)
    _empreinte(f"Empreinte du mouvement {K_}", f"après les {K_} moments où chaque place a bougé comme au dernier tirage", lambda H, t: [H[t][k] - H[t + 1][k] for k in range(5)] if t + 1 < len(H) else [0] * 5, K_)
_empreinte("Empreinte de la place 20", "après les 20 fois où les 3 derniers numéros de cette place seule ressemblaient le plus aux 3 derniers", lambda H, t: [0], 20)


def _f_place(H, i, K=25):
    v0 = [H[k][i] for k in range(3)]
    proches = sorted(range(1, min(len(H), 1500) - 3), key=lambda t: sum(abs(H[t + k][i] - v0[k]) for k in range(3)))[:K]
    return _ordre(collections.Counter(_u(H, t - 1, i) for t in proches))


idee("Trace de la place", "après les 25 fois où les 3 derniers numéros de cette place ressemblaient le plus aux 3 derniers")(_f_place)
idee("Trace longue de la place", "après les 60 fois où les 3 derniers numéros de cette place ressemblaient le plus aux 3 derniers")(lambda H, i: _f_place(H, i, 60))

# ---------- D. LES PORTRAITS (ce que le dernier tirage avait de spécial)
_forme("Portrait somme haute", "après les tirages dont la somme était du même côté de 127 que le dernier", lambda d: sum(d[:5]) > 127)
_forme("Portrait petit départ", "après les tirages dont le n1 était petit (moins de 8) ou non, comme le dernier", lambda d: d[0] < 8)
_forme("Portrait grande arrivée", "après les tirages dont le n5 dépassait 44 ou non, comme le dernier", lambda d: d[4] > 44)
_forme("Portrait grande étoile", "après les tirages dont e2 dépassait 9 ou non, comme le dernier", lambda d: d[6] > 9)
_forme("Portrait étoiles collées", "après les tirages dont les 2 étoiles se suivaient ou non, comme le dernier", lambda d: d[6] - d[5] == 1)
_forme("Portrait serré", "après les tirages dont 3 numéros tenaient dans 10 ou non, comme le dernier", lambda d: any(d[k + 2] - d[k] <= 10 for k in range(3)))
_forme("Portrait trou", "après les tirages qui avaient un trou de plus de 18 entre deux numéros ou non, comme le dernier", lambda d: max(d[k + 1] - d[k] for k in range(4)) > 18)
_forme("Portrait tranche vide", "après les tirages où les mêmes tranches étaient vides", lambda d: tuple(sorted(set(range(5)) - {_tr(x) for x in d[:5]})))
_forme("Portrait chiffres hauts", "après les tirages qui avaient autant de numéros finissant par 5 à 9", lambda d: sum(x % 10 >= 5 for x in d[:5]))
_forme("Portrait étoile dans les numéros", "après les tirages où une étoile était aussi un numéro ou non, comme le dernier", lambda d: bool(set(d[5:]) & set(d[:5])))
_forme("Portrait milieu", "après les tirages dont le n3 était dans la même tranche et de même parité", lambda d: (_tr(d[2]), d[2] % 2))
_forme("Portrait des extrêmes", "après les tirages dont n1 et n5 finissaient par les mêmes chiffres", lambda d: (d[0] % 10, d[4] % 10))
_forme("Portrait étoiles et départ", "après les tirages qui avaient la même e1 et le même chiffre de n1", lambda d: (d[5], d[0] % 10))
_forme("Portrait double tranche", "après les tirages qui avaient la même tranche en double", lambda d: collections.Counter(_tr(x) for x in d[:5]).most_common(1)[0])
idee("Portrait recopié", "après les tirages qui reprenaient autant de numéros du tirage d'avant que le dernier")(
    lambda H, i: _apres(H[:-1], i, lambda d, t: len(set(d[:5]) & set(H[t + 1][:5])) == len(set(H[0][:5]) & set(H[1][:5]))))
idee("Portrait étoile recopiée", "après les tirages qui reprenaient autant d'étoiles du tirage d'avant que le dernier")(
    lambda H, i: _apres(H[:-1], i, lambda d, t: len(set(d[5:]) & set(H[t + 1][5:])) == len(set(H[0][5:]) & set(H[1][5:]))))
idee("Portrait de la montée", "après les tirages où la somme avait monté ou baissé comme entre les 2 derniers")(
    lambda H, i: _apres(H[:-1], i, lambda d, t: (sum(d[:5]) > sum(H[t + 1][:5])) == (sum(H[0][:5]) > sum(H[1][:5]))))

# ---------- E. LES PONTS (une place en explique une autre)
for Q in range(7):
    idee(f"Pont depuis {NP[Q]}", f"le chiffre le plus sorti ici quand {NP[Q]} du tirage d'avant avait le même numéro exact qu'au dernier tirage, à 2 près")(
        lambda H, i, Q=Q: _apres(H, i, lambda d, t: abs(d[Q] - H[0][Q]) <= 2))
    idee(f"Pont de l'écart avec {NP[Q]}", f"le dernier numéro de cette place plus son écart le plus fréquent avec {NP[Q]} du tirage d'avant")(
        lambda H, i, Q=Q: [(H[0][Q] + e) % 10 for e, _ in collections.Counter(H[t - 1][i] - H[t][Q] for t in range(1, min(len(H), 400))).most_common(4)])


@idee("Milieu des voisins", "le dernier chiffre du milieu entre les deux numéros voisins au dernier tirage")
def _(H, i):
    return [round((H[0][i - 1] + H[0][i + 1]) / 2) % 10] if 0 < i < 4 else []


@idee("Écart le plus fidèle", "le numéro de gauche au dernier tirage plus l'écart le plus fréquent entre ces deux places")
def _(H, i):
    if not 0 < i < 5: return []
    return [(H[0][i - 1] + e) % 10 for e, _ in collections.Counter(H[t][i] - H[t][i - 1] for t in range(min(len(H), 500))).most_common(4)]


@idee("Écart récent", "le numéro de gauche au dernier tirage plus l'écart moyen des 6 derniers tirages entre ces deux places")
def _(H, i):
    if not 0 < i < 5: return []
    m = round(sum(H[t][i] - H[t][i - 1] for t in range(6)) / 6); return [(H[0][i - 1] + m) % 10, (H[0][i - 1] + m + 1) % 10, (H[0][i - 1] + m - 1) % 10]


@idee("Somme constante", "le chiffre qui garderait la somme des derniers chiffres du tirage à sa valeur la plus fréquente")
def _(H, i):
    if i >= 5: return []
    cible = [s for s, _ in collections.Counter(sum(x % 10 for x in d[:5]) for d in H[:600]).most_common(3)]
    reste = sum(H[0][q] % 10 for q in range(5) if q != i)
    return [(s - reste) % 10 for s in cible]


@idee("Étoile guide", "le chiffre le plus sorti ici quand les deux étoiles du tirage d'avant avaient la même somme qu'au dernier")
def _(H, i): return _apres(H, i, lambda d, t: d[5] + d[6] == H[0][5] + H[0][6])


@idee("Étoile miroir", "pour une étoile : 13 moins l'autre étoile du dernier tirage ; pour un numéro : le chiffre de 51 moins son voisin d'en face")
def _(H, i): return [(13 - H[0][11 - i]) % 10] if i >= 5 else [(51 - H[0][4 - i]) % 10]


# ---------- F. LES NUMÉROS ENTIERS (on raisonne sur le numéro, puis on garde son chiffre)
def _num(nom, texte, f):
    idee(nom, texte)(lambda H, i: [x % 10 for x in f(H, i)][:8])


_num("Numéros dus", "les numéros entiers pas sortis depuis le plus longtemps à cette place, parmi ceux qui y viennent souvent",
     lambda H, i: (lambda c, vu: sorted([x for x, n in c.most_common(18)], key=lambda x: -vu.get(x, 999)))(
         collections.Counter(d[i] for d in H), {H[t][i]: t for t in range(min(len(H), 600) - 1, -1, -1)}))
_num("Numéros chauds", "les numéros entiers les plus sortis à cette place sur les 40 derniers tirages",
     lambda H, i: [x for x, _ in collections.Counter(H[t][i] for t in range(40)).most_common(8)])
_num("Numéros fidèles", "les numéros entiers qui suivent le plus souvent, à cette place, le dernier numéro de la place",
     lambda H, i: [x for x, _ in collections.Counter(H[t - 1][i] for t in range(1, len(H)) if H[t][i] == H[0][i]).most_common(8)])
_num("Numéros voisins fidèles", "les numéros entiers qui suivent le plus souvent un numéro à 1 près du dernier de cette place",
     lambda H, i: [x for x, _ in collections.Counter(H[t - 1][i] for t in range(1, len(H)) if abs(H[t][i] - H[0][i]) <= 1).most_common(8)])
_num("Numéros compagnons", "les numéros entiers sortis le plus souvent à cette place au tirage d'après un numéro du dernier tirage",
     lambda H, i: [x for x, _ in collections.Counter(H[t - 1][i] for t in range(1, len(H)) if set(H[t][:5]) & set(H[0][:5])).most_common(8)])
_num("Numéros du même jour", "les numéros entiers les plus sortis à cette place un tirage sur deux, sur 300 tirages",
     lambda H, i: [x for x, _ in collections.Counter(H[t][i] for t in range(1, min(len(H), 300), 2)).most_common(8)])
_num("Numéros en retour", "les numéros entiers sortis à cette place il y a 2 à 6 tirages, le plus récent d'abord",
     lambda H, i: [H[t][i] for t in range(1, 6)])
_num("Numéros oubliés du tirage", "les numéros entiers jamais sortis (toutes places) depuis le plus longtemps, qui peuvent tomber à cette place",
     lambda H, i: (lambda vu, c: sorted([x for x in range(1, 51 if i < 5 else 13) if c[x] >= 5], key=lambda x: -vu.get(x, 999)))(
         {x: t for t in range(min(len(H), 200) - 1, -1, -1) for x in (H[t][:5] if i < 5 else H[t][5:])}, collections.Counter(d[i] for d in H)))


# =====================================================================================
#  LA CARTE (idée de Moon, 14/11/2026) : un tirage est vu comme des coordonnées sur une carte.
#  Pour la place i, le point est (numéro de la place i, numéro d'une place voisine j) ; la carte est
#  recouverte d'un quadrillage de carrés de côté G. On regarde de combien de carrés et dans quelle
#  direction le point se déplace d'un tirage au suivant, puis on lit le numéro là où il arrive.
# =====================================================================================
import math as _m


def _pt(H, t, i, j): return (H[t][i], H[t][j])


def _lire(x, i):
    lo, hi = (1, 50) if i < 5 else (1, 12)
    x = int(round(x)); x = lo + (x - lo) % (hi - lo + 1)
    return [x % 10, (x + 1) % 10, (x - 1) % 10]


def _carte(i):
    return [j for j in ((i - 1, i + 1) if i < 5 else (11 - i,)) if 0 <= j < 7 and (j < 5) == (i < 5)] or [0 if i else 1]


for G in (1, 2, 5):
    for V in (0, 1):
        def _trajet(H, i, G=G, V=V):
            j = _carte(i)[V % len(_carte(i))]
            return _lire(H[0][i] + round((H[0][i] - H[1][i]) / G) * G, i)
        idee(f"Carte même trajet {G}-{V}", f"sur la carte (carrés de {G}), le point refait le même déplacement que la dernière fois")(_trajet)

        def _habituel(H, i, G=G, V=V):
            j = _carte(i)[V % len(_carte(i))]; q = lambda a, b: (round((a[0] - b[0]) / G), round((a[1] - b[1]) / G))
            der = q(_pt(H, 0, i, j), _pt(H, 1, i, j)); c = collections.Counter()
            for t in range(1, min(len(H), 1500) - 1):
                if q(_pt(H, t, i, j), _pt(H, t + 1, i, j)) == der: c[q(_pt(H, t - 1, i, j), _pt(H, t, i, j))[0]] += 1
            out = []
            for dx, _ in c.most_common(3): out += _lire(H[0][i] + dx * G, i)[:1]
            return out
        idee(f"Carte trajet habituel {G}-{V}", f"sur la carte (carrés de {G}), le déplacement qui suit le plus souvent un déplacement comme le dernier")(_habituel)

        def _distance(H, i, G=G, V=V):
            j = _carte(i)[V % len(_carte(i))]; sect = lambda a, b: round(_m.atan2(a[1] - b[1], a[0] - b[0]) / (_m.pi / 4)) % 8
            p0, p1 = _pt(H, 0, i, j), _pt(H, 1, i, j); d = _m.dist(p0, p1); s0 = sect(p0, p1); c = collections.Counter()
            for t in range(1, min(len(H), 1500) - 1):
                if sect(_pt(H, t, i, j), _pt(H, t + 1, i, j)) == s0: c[sect(_pt(H, t - 1, i, j), _pt(H, t, i, j))] += 1
            out = []
            for s, _ in c.most_common(3): out += _lire(p0[0] + round(d * _m.cos(s * _m.pi / 4) / G) * G, i)[:1]
            return out
        idee(f"Carte même distance {G}-{V}", f"sur la carte (carrés de {G}), le point repart de la même distance, dans la direction qui suit le plus souvent la dernière")(_distance)

        def _case(H, i, G=G, V=V):
            j = _carte(i)[V % len(_carte(i))]; case = lambda t: (H[t][i] // (G * 3), H[t][j] // (G * 3)); c = collections.Counter()
            for t in range(1, min(len(H), 1500)):
                if case(t) == case(0): c[H[t - 1][i]] += 1
            return [x % 10 for x, _ in c.most_common(5)]
        idee(f"Carte case chaude {G}-{V}", f"sur la carte, les numéros où le point va le plus souvent quand il part de la même case (carrés de {G * 3})")(_case)
for K in (2, 3, 5, 8):
    idee(f"Carte trajet moyen {K}", f"sur la carte, le point continue du déplacement moyen de ses {K} derniers trajets")(
        lambda H, i, K=K: _lire(H[0][i] + (H[0][i] - H[K][i]) / K, i))
    idee(f"Carte retour au centre {K}", f"sur la carte, le point revient vers le centre de ses {K * 3} dernières positions, de la même distance que son dernier trajet")(
        lambda H, i, K=K: (lambda c, d: _lire(H[0][i] + (d if c > H[0][i] else -d), i))(sum(H[t][i] for t in range(K * 3)) / (K * 3), abs(H[0][i] - H[1][i])))
    idee(f"Carte distance habituelle {K}", f"sur la carte, le point bouge de sa distance la plus fréquente sur {K * 40} tirages, dans le sens du dernier trajet puis dans l'autre")(
        lambda H, i, K=K: (lambda d, s: _lire(H[0][i] + s * d, i)[:1] + _lire(H[0][i] - s * d, i)[:1])(
            collections.Counter(abs(H[t][i] - H[t + 1][i]) for t in range(min(len(H) - 1, K * 40))).most_common(1)[0][0], 1 if H[0][i] >= H[1][i] else -1))
idee("Carte rebond", "sur la carte, le point repart en sens inverse de la même distance (il rebondit)")(lambda H, i: _lire(H[1][i], i))
idee("Carte triangle", "sur la carte, le point ferme le triangle formé par ses 3 dernières positions")(lambda H, i: _lire(H[0][i] + H[2][i] - H[1][i], i))
idee("Carte milieu", "sur la carte, le point va au milieu de ses 2 dernières positions")(lambda H, i: _lire((H[0][i] + H[1][i]) / 2, i))
idee("Carte spirale", "sur la carte, le déplacement tourne : il devient celui de la place voisine au tirage d'avant")(
    lambda H, i: _lire(H[0][i] + (H[0][_carte(i)[0]] - H[1][_carte(i)[0]]), i))
idee("Carte voyage entier", "sur la carte, la place refait le déplacement moyen de tout le tirage (les 5 numéros ensemble)")(
    lambda H, i: _lire(H[0][i] + sum(H[0][q] - H[1][q] for q in range(5)) / 5, i))


# =====================================================================================
#  LA CARTE DE MOON (sa vraie formule) : latitude = n1,n2 et longitude = n3,n4n5.
#  Exemple : 15 27 40 47 48 → 15,27° N et 40,4748° E. Les étoiles ne servent pas.
#  Quadrillage de carrés de G degrés : on compte de combien de carrés le point bouge d'un tirage à l'autre.
# =====================================================================================
def _geo(d): return (d[0] + d[1] / 100.0, d[2] + (d[3] * 100 + d[4]) / 10000.0)


def _degeo(lat, lon):
    lat = min(50.99, max(1.0, lat)); lon = min(50.9999, max(1.0, lon))
    n1 = int(lat); n2 = int(round((lat - n1) * 100)); n3 = int(lon); r = int(round((lon - n3) * 10000))
    b = lambda x: min(50, max(1, x))
    return [b(n1), b(n2), b(n3), b(r // 100), b(r % 100)]


def _geo_lire(pt, i):
    if i >= 5: return []
    x = _degeo(*pt)[i]; return [x % 10, (x + 1) % 10, (x - 1) % 10]


for G in (0.1, 0.5, 1.0, 2.0, 5.0):
    q = lambda a, b, G=G: (round((a[0] - b[0]) / G), round((a[1] - b[1]) / G))

    def _m1(H, i, G=G, q=q):
        p0, p1 = _geo(H[0]), _geo(H[1]); d = q(p0, p1)
        return _geo_lire((p0[0] + d[0] * G, p0[1] + d[1] * G), i)
    idee(f"Carte de Moon même trajet {G}", f"latitude n1,n2 et longitude n3,n4n5 : le point refait le même nombre de carrés de {G}° que la dernière fois")(_m1)

    def _m2(H, i, G=G, q=q):
        P = [_geo(H[t]) for t in range(min(len(H), 1500))]; der = q(P[0], P[1]); c = collections.Counter()
        for t in range(1, len(P) - 1):
            if q(P[t], P[t + 1]) == der: c[q(P[t - 1], P[t])] += 1
        out = []
        for (a, b), _ in c.most_common(3): out += _geo_lire((P[0][0] + a * G, P[0][1] + b * G), i)[:1]
        return out
    idee(f"Carte de Moon trajet habituel {G}", f"latitude n1,n2 et longitude n3,n4n5 : le déplacement (en carrés de {G}°) qui suit le plus souvent un déplacement comme le dernier")(_m2)

    def _m3(H, i, G=G):
        P = [_geo(H[t]) for t in range(min(len(H), 1500))]; sect = lambda a, b: round(_m.atan2(a[1] - b[1], a[0] - b[0]) / (_m.pi / 4)) % 8
        d = round(_m.dist(P[0], P[1]) / G) * G; s0 = sect(P[0], P[1]); c = collections.Counter()
        for t in range(1, len(P) - 1):
            if sect(P[t], P[t + 1]) == s0: c[sect(P[t - 1], P[t])] += 1
        out = []
        for s, _ in c.most_common(3): out += _geo_lire((P[0][0] + d * _m.cos(s * _m.pi / 4), P[0][1] + d * _m.sin(s * _m.pi / 4)), i)[:1]
        return out
    idee(f"Carte de Moon même distance {G}", f"latitude n1,n2 et longitude n3,n4n5 : même nombre de carrés de {G}°, dans la direction qui suit le plus souvent la dernière")(_m3)

    def _m4(H, i, G=G):
        P = [_geo(H[t]) for t in range(min(len(H), 1500))]; case = lambda p: (int(p[0] // G), int(p[1] // G)); c = collections.Counter()
        for t in range(1, len(P)):
            if case(P[t]) == case(P[0]): c[H[t - 1][i]] += 1
        return [x % 10 for x, _ in c.most_common(5)] if i < 5 else []
    idee(f"Carte de Moon case {G}", f"latitude n1,n2 et longitude n3,n4n5 : les numéros qui sortent le plus après un point dans le même carré de {G}°")(_m4)

    def _m5(H, i, G=G):
        P = [_geo(H[t]) for t in range(min(len(H), 400))]
        d = collections.Counter(round(_m.dist(P[t], P[t + 1]) / G) for t in range(len(P) - 1)).most_common(1)[0][0] * G
        n = _m.dist(P[0], P[1]) or 1.0; u = ((P[0][0] - P[1][0]) / n, (P[0][1] - P[1][1]) / n)
        return _geo_lire((P[0][0] + u[0] * d, P[0][1] + u[1] * d), i)[:1] + _geo_lire((P[0][0] - u[0] * d, P[0][1] - u[1] * d), i)[:1]
    idee(f"Carte de Moon distance habituelle {G}", f"latitude n1,n2 et longitude n3,n4n5 : le point bouge de son nombre de carrés de {G}° le plus fréquent, dans le sens du dernier trajet puis dans l'autre")(_m5)
for K in (2, 3, 5):
    idee(f"Carte de Moon trajet moyen {K}", f"latitude n1,n2 et longitude n3,n4n5 : le point continue du déplacement moyen de ses {K} derniers trajets")(
        lambda H, i, K=K: (lambda a, b: _geo_lire((a[0] + (a[0] - b[0]) / K, a[1] + (a[1] - b[1]) / K), i))(_geo(H[0]), _geo(H[K])))
    idee(f"Carte de Moon retour au centre {K}", f"latitude n1,n2 et longitude n3,n4n5 : le point revient vers le centre de ses {K * 4} dernières positions, de la distance de son dernier trajet")(
        lambda H, i, K=K: (lambda P: (lambda c, d, n: _geo_lire((P[0][0] + (c[0] - P[0][0]) / n * d, P[0][1] + (c[1] - P[0][1]) / n * d), i))(
            (sum(p[0] for p in P) / len(P), sum(p[1] for p in P) / len(P)), _m.dist(P[0], P[1]),
            _m.dist(P[0], (sum(p[0] for p in P) / len(P), sum(p[1] for p in P) / len(P))) or 1.0))([_geo(H[t]) for t in range(K * 4)]))
idee("Carte de Moon triangle", "latitude n1,n2 et longitude n3,n4n5 : le point ferme le triangle de ses 3 dernières positions")(
    lambda H, i: (lambda a, b, c: _geo_lire((a[0] + c[0] - b[0], a[1] + c[1] - b[1]), i))(_geo(H[0]), _geo(H[1]), _geo(H[2])))
idee("Carte de Moon voisins", "latitude n1,n2 et longitude n3,n4n5 : les numéros sortis après les 30 points les plus proches du dernier sur la carte")(
    lambda H, i: [] if i >= 5 else [x % 10 for x, _ in collections.Counter(H[t - 1][i] for t in sorted(range(1, min(len(H), 1500)), key=lambda t: _m.dist(_geo(H[t]), _geo(H[0])))[:30]).most_common(5)])


# =====================================================================================
#  LA CARTE, SUITE : d'autres façons de lire les coordonnées et d'autres mouvements sur la carte.
#   A = formule de Moon (n1,n2 / n3,n4n5)   B = n1,n2n3 / n4,n5   C = n1,n2 / n4,n5 (n3 à part)
# =====================================================================================
def _b50(x): return min(50, max(1, int(x)))


_FORMES = {
    "A": (_geo, lambda la, lo: dict(enumerate(_degeo(la, lo)))),
    "B": (lambda d: (d[0] + (d[1] * 100 + d[2]) / 10000.0, d[3] + d[4] / 100.0),
          lambda la, lo: (lambda la, lo: {0: _b50(la), 1: _b50(round((la - int(la)) * 10000) // 100), 2: _b50(round((la - int(la)) * 10000) % 100),
                                          3: _b50(lo), 4: _b50(round((lo - int(lo)) * 100))})(min(50.9999, max(1.0, la)), min(50.99, max(1.0, lo)))),
    "C": (lambda d: (d[0] + d[1] / 100.0, d[3] + d[4] / 100.0),
          lambda la, lo: (lambda la, lo: {0: _b50(la), 1: _b50(round((la - int(la)) * 100)), 3: _b50(lo), 4: _b50(round((lo - int(lo)) * 100))})(
              min(50.99, max(1.0, la)), min(50.99, max(1.0, lo)))),
}
_NOMF = {"A": "latitude n1,n2 et longitude n3,n4n5", "B": "latitude n1,n2n3 et longitude n4,n5", "C": "latitude n1,n2 et longitude n4,n5"}


def _atlas(nom, texte, mouv, formes="ABC"):
    for F in formes:
        enc, dec = _FORMES[F]
        def f(H, i, enc=enc, dec=dec):
            if i >= 5: return []
            P = [enc(H[t]) for t in range(min(len(H), 1200))]; out = []
            for pt in mouv(P, H, i):
                x = dec(*pt).get(i)
                if x is not None and x % 10 not in out: out.append(x % 10)
            return out[:5]
        idee(f"Atlas {nom} {F}", f"{_NOMF[F]} : {texte}")(f)


_rot = lambda v, s: (-v[1] * s, v[0] * s)
_vec = lambda a, b: (a[0] - b[0], a[1] - b[1])
_add = lambda a, v, k=1.0: (a[0] + v[0] * k, a[1] + v[1] * k)
_atlas("cap gardé", "le point garde exactement son cap et sa distance (ligne droite)", lambda P, H, i: [_add(P[0], _vec(P[0], P[1]))])
_atlas("virage à droite", "le point tourne d'un quart de tour à droite, même distance", lambda P, H, i: [_add(P[0], _rot(_vec(P[0], P[1]), -1))])
_atlas("virage à gauche", "le point tourne d'un quart de tour à gauche, même distance", lambda P, H, i: [_add(P[0], _rot(_vec(P[0], P[1]), 1))])
_atlas("demi-tour", "le point revient d'où il vient", lambda P, H, i: [P[1]])
_atlas("virage répété", "le point tourne du même angle qu'entre ses deux derniers trajets, même distance",
       lambda P, H, i: (lambda a, b: (lambda ang, d: [(P[0][0] + d * _m.cos(ang), P[0][1] + d * _m.sin(ang))])(
           2 * _m.atan2(a[1], a[0]) - _m.atan2(b[1], b[0]), _m.hypot(*a)))(_vec(P[0], P[1]), _vec(P[1], P[2])))
_atlas("spirale", "le point continue en changeant de distance dans la même proportion qu'entre ses deux derniers trajets",
       lambda P, H, i: (lambda a, b: [_add(P[0], a, min(3.0, (_m.hypot(*a) / (_m.hypot(*b) or 1.0))))])(_vec(P[0], P[1]), _vec(P[1], P[2])))
_atlas("pas ralenti", "le point continue dans la même direction, de la moitié de la distance", lambda P, H, i: [_add(P[0], _vec(P[0], P[1]), 0.5)])
_atlas("pas doublé", "le point continue dans la même direction, du double de la distance", lambda P, H, i: [_add(P[0], _vec(P[0], P[1]), 2.0)])
_atlas("miroir du centre", "le point saute de l'autre côté du centre de la carte (25,5 ; 25,5)", lambda P, H, i: [(51 - P[0][0], 51 - P[0][1])])
_atlas("miroir nord-sud", "le point garde sa longitude et passe de l'autre côté en latitude", lambda P, H, i: [(51 - P[0][0], P[0][1])])
_atlas("miroir est-ouest", "le point garde sa latitude et passe de l'autre côté en longitude", lambda P, H, i: [(P[0][0], 51 - P[0][1])])
_atlas("échange", "la latitude devient la longitude et l'inverse", lambda P, H, i: [(P[0][1], P[0][0])])
_atlas("centre de gravité", "le point va au centre de ses 6 dernières positions", lambda P, H, i: [(sum(p[0] for p in P[:6]) / 6, sum(p[1] for p in P[:6]) / 6)])
_atlas("fuite du centre", "le point s'éloigne du centre de ses 6 dernières positions, de la même distance",
       lambda P, H, i: (lambda c: [_add(P[0], _vec(P[0], c))])((sum(p[0] for p in P[:6]) / 6, sum(p[1] for p in P[:6]) / 6)))
_atlas("parallélogramme", "le point complète le parallélogramme de ses 3 dernières positions", lambda P, H, i: [_add(P[0], _vec(P[2], P[1]))])
_atlas("rebond sur le bord", "le point continue son trajet et rebondit sur le bord de la carte s'il sort",
       lambda P, H, i: (lambda p: [tuple((2 - x) if x < 1 else (102 - x) if x > 51 else x for x in p)])(_add(P[0], _vec(P[0], P[1]))))
for K in (1, 5, 20, 60):
    _atlas(f"plus proches {K}", f"le point va là où sont allés, juste après, les {K} points de l'histoire les plus proches du dernier",
           lambda P, H, i, K=K: [P[t - 1] for t in sorted(range(1, len(P)), key=lambda t: _m.dist(P[t], P[0]))[:K]])
    _atlas(f"même trajet d'histoire {K}", f"le point refait le trajet qui a suivi les {K} trajets de l'histoire les plus proches du dernier",
           lambda P, H, i, K=K: (lambda v0: [_add(P[0], _vec(P[t - 1], P[t])) for t in sorted(range(1, len(P) - 1), key=lambda t: _m.dist(_vec(P[t], P[t + 1]), v0))[:K]])(_vec(P[0], P[1])))
_atlas("même cap d'histoire", "le point prend la distance la plus fréquente après un trajet du même cap (8 directions) et de la même longueur à 1° près",
       lambda P, H, i: (lambda v0, sect: [_add(P[0], _vec(P[t - 1], P[t])) for t in range(1, len(P) - 1)
                                         if sect(_vec(P[t], P[t + 1])) == sect(v0) and abs(_m.hypot(*_vec(P[t], P[t + 1])) - _m.hypot(*v0)) <= 1.0][:12])(
           _vec(P[0], P[1]), lambda v: round(_m.atan2(v[1], v[0]) / (_m.pi / 4)) % 8))
_atlas("pays le plus visité", "le point va dans le carré de 5° le plus visité juste après un passage dans son carré actuel",
       lambda P, H, i: (lambda case: [(c[0] * 5 + 2.5, c[1] * 5 + 2.5) for c, _ in collections.Counter(case(P[t - 1]) for t in range(1, len(P)) if case(P[t]) == case(P[0])).most_common(3)])(
           lambda p: (int(p[0] // 5), int(p[1] // 5))))


# ---------- LA CARTE : LES DIRECTIONS (haut = nord, bas = sud, droite = est, gauche = ouest)
def _d4(v): return ("H" if v[0] > 0 else "B") if abs(v[0]) >= abs(v[1]) else ("D" if v[1] > 0 else "G")


def _pas(P, d):
    """déplacement habituel (médiane) quand le point part dans la direction d."""
    L = [_vec(P[t - 1], P[t]) for t in range(1, min(len(P), 600)) if _d4(_vec(P[t - 1], P[t])) == d]
    if not L: return (0.0, 0.0)
    return (sorted(v[0] for v in L)[len(L) // 2], sorted(v[1] for v in L)[len(L) // 2])


def _suite_dir(P, n):
    """les directions qui suivent le plus souvent les n dernières directions, de la plus fréquente à la moins."""
    D_ = [_d4(_vec(P[t], P[t + 1])) for t in range(len(P) - 1)]; motif = D_[:n]; c = collections.Counter()
    for t in range(1, len(D_) - n):
        if D_[t:t + n] == motif: c[D_[t - 1]] += 1
    return [d for d, _ in c.most_common()]


for N_ in (1, 2, 3, 4):
    _atlas(f"boussole {N_}", f"la direction (haut, bas, gauche, droite) qui suit le plus souvent ses {N_} dernière(s) direction(s), avec le pas habituel de cette direction",
           lambda P, H, i, N_=N_: [_add(P[0], _pas(P, d)) for d in _suite_dir(P, N_)[:2]])
    _atlas(f"boussole même distance {N_}", f"la direction qui suit le plus souvent ses {N_} dernière(s) direction(s), avec la distance de son dernier trajet",
           lambda P, H, i, N_=N_: (lambda L: [_add(P[0], {"H": (L, 0), "B": (-L, 0), "D": (0, L), "G": (0, -L)}[d]) for d in _suite_dir(P, N_)[:2]])(_m.hypot(*_vec(P[0], P[1]))))


def _axe(P, axe, n):
    """sur un seul axe (0 = haut/bas, 1 = gauche/droite) : le sens qui suit le plus souvent les n derniers sens."""
    S = [1 if P[t][axe] > P[t + 1][axe] else -1 for t in range(len(P) - 1)]; motif = S[:n]; c = collections.Counter()
    for t in range(1, len(S) - n):
        if S[t:t + n] == motif: c[S[t - 1]] += 1
    L = sorted(abs(P[t][axe] - P[t + 1][axe]) for t in range(min(len(P) - 1, 300)))
    return [(s, L[len(L) // 2]) for s, _ in c.most_common()]


for N_ in (1, 2, 3):
    _atlas(f"girouette haut-bas {N_}", f"le point monte ou descend selon ce qui suit le plus souvent ses {N_} dernier(s) mouvement(s) haut/bas, sans changer de longitude",
           lambda P, H, i, N_=N_: [(P[0][0] + s * d, P[0][1]) for s, d in _axe(P, 0, N_)[:1]])
    _atlas(f"girouette gauche-droite {N_}", f"le point va à gauche ou à droite selon ce qui suit le plus souvent ses {N_} dernier(s) mouvement(s), sans changer de latitude",
           lambda P, H, i, N_=N_: [(P[0][0], P[0][1] + s * d) for s, d in _axe(P, 1, N_)[:1]])
    _atlas(f"girouette double {N_}", f"haut/bas et gauche/droite décidés chacun de son côté d'après les {N_} dernier(s) mouvement(s)",
           lambda P, H, i, N_=N_: (lambda a, b: [(P[0][0] + a[0][0] * a[0][1], P[0][1] + b[0][0] * b[0][1])] if a and b else [])(_axe(P, 0, N_), _axe(P, 1, N_)))
_atlas("vent dominant", "le point repart dans la direction la plus fréquente de ses 10 derniers trajets",
       lambda P, H, i: (lambda d: [_add(P[0], _pas(P, d))])(collections.Counter(_d4(_vec(P[t], P[t + 1])) for t in range(10)).most_common(1)[0][0]))
_atlas("contre-vent", "le point repart dans la direction la moins prise de ses 10 derniers trajets",
       lambda P, H, i: (lambda c: [_add(P[0], _pas(P, min("HBDG", key=lambda d: c[d])))])(collections.Counter(_d4(_vec(P[t], P[t + 1])) for t in range(10))))
_atlas("quadrant", "le point va dans le quart de carte où il va le plus souvent quand il part du quart où il est",
       lambda P, H, i: (lambda q: [(12.5 + 25 * a, 12.5 + 25 * b) for (a, b), _ in collections.Counter(q(P[t - 1]) for t in range(1, len(P)) if q(P[t]) == q(P[0])).most_common(2)])(
           lambda p: (int(p[0] > 25.5), int(p[1] > 25.5))))
_atlas("longue marche", "si le point va dans la même direction depuis plusieurs trajets : ce qu'il a fait le plus souvent après une marche aussi longue",
       lambda P, H, i: (lambda D_: (lambda n: [_add(P[0], _pas(P, d)) for d, _ in collections.Counter(
           D_[t - 1] for t in range(1, len(D_) - n) if len(set(D_[t:t + n])) == 1 and D_[t] == D_[0]).most_common(2)])(
           next((k for k in range(1, 6) if D_[k] != D_[0]), 6)))([_d4(_vec(P[t], P[t + 1])) for t in range(len(P) - 1)]))


# =====================================================================================
#  REPRIS DES PROGRAMMES DE MOON (irm_method.py, methode2.py, recherche.py, appris.py, exact.py) :
#  les familles qui n'étaient pas encore dans la réserve.
# =====================================================================================
for L_ in (3, 5, 8):
    def _ctx(H, i, L_=L_):
        S = [_u(H, t, i) for t in range(min(len(H), 1500))]
        for n in range(L_, 0, -1):                      # le plus long passé déjà vu
            c = collections.Counter(S[t - 1] for t in range(1, len(S) - n) if S[t:t + n] == S[:n])
            if sum(c.values()) >= 2: return _ordre(c)
        return []
    idee(f"Contexte long {L_}", f"(methode2) le plus long enchaînement de chiffres déjà vu à cette place (jusqu'à {L_}) et ce qui l'a suivi")(_ctx)
for W in (40, 80, 160):
    def _periode(H, i, W=W):
        S = [_u(H, t, i) for t in range(W)]
        T = max(range(2, W // 3), key=lambda T: sum(S[t] == S[t + T] for t in range(W - T)) / (W - T))
        return [S[T - 1], S[2 * T - 1]] if 2 * T - 1 < W else [S[T - 1]]
    idee(f"Période {W}", f"(methode2) la période la plus régulière des chiffres de cette place sur {W} tirages, lue un tour et deux tours en arrière")(_periode)
idee("Miroir 9", "(methode2) le complément à 9 du dernier chiffre de cette place, puis ses voisins")(lambda H, i: [(9 - _u(H, 0, i)) % 10, (10 - _u(H, 0, i)) % 10, (8 - _u(H, 0, i)) % 10])
for MOD in (2, 3, 5):
    for L_ in (2, 3, 4):
        def _res(H, i, MOD=MOD, L_=L_):
            S = [_u(H, t, i) for t in range(min(len(H), 1500))]; motif = [x % MOD for x in S[:L_]]
            return _ordre(collections.Counter(S[t - 1] for t in range(1, len(S) - L_) if [x % MOD for x in S[t:t + L_]] == motif))
        idee(f"Résonance mod {MOD} sur {L_}", f"(IRM) après le même enchaînement des restes par {MOD} des {L_} derniers chiffres de cette place")(_res)
for Q in range(7):
    idee(f"Somme de paire avec {NP[Q]}", f"(IRM) le chiffre qui suit le plus souvent la même somme (dernier chiffre) entre cette place et {NP[Q]}")(
        lambda H, i, Q=Q: _apres(H, i, lambda d, t: (d[i] + d[Q]) % 10 == (H[0][i] + H[0][Q]) % 10) if Q != i else [])
for a in (1, 2, 3):
    for b in (-1, 0, 1, 2):
        for c in (-1, 0, 1):
            idee(f"Bande serrée {a}x{b:+d}y{c:+d}", f"(recherche) le chiffre de {a} × dernier {b:+d} × avant-dernier {c:+d}, puis ses deux voisins")(
                lambda H, i, a=a, b=b, c=c: (lambda d: [d, (d + 1) % 10, (d - 1) % 10])((a * _u(H, 0, i) + b * _u(H, 1, i) + c) % 10))
            idee(f"Bande large {a}x{b:+d}y{c:+d}", f"(recherche) le chiffre de {a} × dernier {b:+d} × avant-dernier {c:+d}, puis +3 et +7")(
                lambda H, i, a=a, b=b, c=c: (lambda d: [d, (d + 3) % 10, (d + 7) % 10])((a * _u(H, 0, i) + b * _u(H, 1, i) + c) % 10))
for W in (32, 64, 128):
    def _spectre(H, i, W=W):
        S = [_u(H, t, i) for t in range(W)][::-1]; m = sum(S) / W; best = []
        for k in range(1, W // 2):
            re = sum((S[t] - m) * _m.cos(2 * _m.pi * k * t / W) for t in range(W)); im = sum((S[t] - m) * _m.sin(2 * _m.pi * k * t / W) for t in range(W))
            best.append((re * re + im * im, k, re, im))
        v = m + sum(2 / W * (re * _m.cos(2 * _m.pi * k) + im * _m.sin(2 * _m.pi * k)) for _, k, re, im in sorted(best, reverse=True)[:4])
        v = int(round(v)) % 10; return [v, (v + 1) % 10, (v - 1) % 10]
    idee(f"Spectre {W}", f"(appris) les 4 ondes les plus fortes dans les chiffres de cette place sur {W} tirages, prolongées d'un pas")(_spectre)


def _loi_exacte(H, i):
    """loi exacte du chiffre de la k-ième plus petite boule sur 50 (ou étoile sur 12), sans mémoire."""
    n, k, tot = (50, i + 1, 5) if i < 5 else (12, i - 4, 2); c = collections.Counter()
    for x in range(1, n + 1): c[x % 10] += _m.comb(x - 1, k - 1) * _m.comb(n - x, tot - k)
    return _ordre(c)


idee("Loi exacte", "(exact) le chiffre le plus probable par le calcul pour cette place, sans regarder l'historique")(_loi_exacte)
idee("Écart de tri", "(methode2) le chiffre du voisin de gauche au dernier tirage plus l'écart de chiffre le plus fréquent entre ces deux places")(
    lambda H, i: [(_u(H, 0, i - 1) + e) % 10 for e, _ in collections.Counter((H[t][i] - H[t][i - 1]) % 10 for t in range(min(len(H), 500))).most_common(4)] if 0 < i < 5 else [])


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
