"""LE CERVEAU du site.

Il a une mémoire (donnees/experience.json) : pour chaque tirage passé, ce que chaque test
disait AVANT le tirage (calculé seulement avec les tirages plus anciens) et ce qui est sorti.

Avec cette mémoire il apprend, tirage après tirage, du plus ancien au plus récent :
  - pour chaque test et chaque position : quand ce test met un chiffre 1er, 2e, 3e…,
    combien de fois ce chiffre est vraiment sorti ;
  - quelles niches (cases, bons, cibles) sont fiables à quelle position ;
  - combien de fois les numéros LOTERIE sont sortis ;
  - ses propres résultats (son bulletin), calculés à chaque fois AVANT d'apprendre le tirage.

Pour le prochain tirage il croise tous les tests selon ce qu'il a appris, passe du chiffre
au numéro entier (place habituelle du numéro, numéros LOTERIE), puis forme les séquences
en gardant ses 1ers choix, rangés (numéros et étoiles). Il explique chaque choix et,
quand le tirage sort, il note ses erreurs et qui avait raison."""
import collections, math, sys, time
from . import config as C

EXPERIENCE = C.DONNEES / "experience.json"
MODELE = C.DONNEES / "cerveau.json"
ETAT = C.DONNEES / "etat_cerveau.json"
BILAN = C.DONNEES / "bilan_cerveau.json"

REGLAGES = C.DONNEES / "reglages.json"
DEPART = {"A": 6.0, "conf": 8.0, "clip": 1.2, "rel": 2.0, "suite": 0.5, "ecarte": [], "idees": [], "tranches": [], "k_idees": 6, "seuil": 0.2, "serie": 0.0, "serie_n": 0.0, "flou": 0.0,
          "p2": 0.0, "p4": 0.0, "p5": 0.0, "p6": 0.0, "p7": 0.0}
#  p2 … p7 : force des pistes 2, 4, 5, 6, 7 du carnet (0 tant qu'elles n'ont pas prouvé qu'elles font gagner des points)
#  serie / serie_n : bonus pour un test / une niche qui a eu bon plusieurs fois D'AFFILÉE à cette place
_CACHE = {}
#  A      : prudence (un test peu vu pèse peu)      conf : expérience qu'il faut pour faire confiance
#  clip   : poids maximum d'un seul test            rel  : préférence pour les niches les plus fiables
#  suite  : importance des numéros qui se suivent   ecarte : tests que le cerveau a décidé de ne plus écouter
P = dict(DEPART); P.update(C.charger(REGLAGES, {}).get("meilleur", {}))
P.setdefault("tranches", []); P.setdefault("k_idees", 6); P.setdefault("seuil", 0.2); P.setdefault("serie", 0.0); P.setdefault("serie_n", 0.0); P.setdefault("flou", 0.0)
P["ecarte"] = []; P["idees"] = []      # nos tests ne sont plus jamais écartés ; les idées passent par la preuve
RANGS = C.DONNEES / "idees_rangs.json"
FENETRE = 50        # il ne se juge que sur ses 50 tirages rejoués les plus récents (les anciens sont trop anciens, dit Moon)
PREUVE_MIN = 20     # une idée n'est crue qu'avec au moins 20 cas de preuve sur les 25 tirages de preuve de cette fenêtre
SEUIL = 0.25        # … et si son 1er chiffre sort assez souvent : au moins 8 fois sur 25 (5 sur 20, c'est trop peu)
_PLAN = {}
_CH = "0123456789a"
RANG = [1.0, .85, .72, .6]
T_NICHES = [2, 3, 4]
LEGER = (1, 12, 1, 80, 12, 0, "sp")   # petite recherche LOTERIE (unités + numéros exacts)
RANGS_TXT = ["1er", "2e", "3e", "4e", "entre 5e et 7e", "8e ou plus loin", "absent"]
VIVANTS = {  # tests trop longs pour être rejoués sur le passé : confiance de départ, puis expérience réelle
    "TEST TRUC":          {"n1": .7, "n2": .3, "n3": .3, "n4": .7, "n5": .7, "e1": .5, "e2": .3},
    "Niches non carrées": {"n1": .6, "n2": .3, "n3": .3, "n4": .6, "n5": .5, "e1": .4, "e2": .3},
    "SURVIE":             {p: .25 for p in C.POS},
}
ARTICLE = {"Niches": "les niches", "EXPLORER": "EXPLORER", "LOTERIE unité": "LOTERIE", "Place habituelle": "l'historique de cette place",
           "Tirage d'après": "ce qui suit d'habitude ce tirage", "Même chiffre": "la répétition du dernier tirage",
           "Chiffre d'il y a 2 tirages": "le tirage d'il y a 2 tirages", "TEST TRUC": "le TEST TRUC",
           "Niches non carrées": "les niches non carrées", "SURVIE": "SURVIE"}


def bucket(r):
    return r if r < 4 else (4 if r < 7 else 5)


# ------------------------------------------------------------------ signaux rapides (rejouables sur le passé)
def signaux_histoire(H):
    out = {"Place habituelle": {}, "Tirage d'après": {}, "Même chiffre": {}, "Chiffre d'il y a 2 tirages": {}}
    der = H[0]
    for i, p in enumerate(C.POS):
        c = collections.Counter(d[i] % 10 for d in H)
        out["Place habituelle"][p] = [u for u, _ in c.most_common()]
        a = collections.Counter()
        for j in range(1, len(H)):
            k = len(set(H[j][:5]) & set(der[:5])) if i < 5 else len(set(H[j][5:]) & set(der[5:]))
            if k: a[H[j - 1][i] % 10] += k
        out["Tirage d'après"][p] = [u for u, _ in a.most_common()]
        out["Même chiffre"][p] = [der[i] % 10]
        out["Chiffre d'il y a 2 tirages"][p] = [H[1][i] % 10]
    return out


def entree_rapide(H, dossier, explorer_runs=6, journal=lambda m: None):
    """Tout ce que les tests rapides disent pour le tirage qui suit H[0] (H = tirages connus)."""
    from . import niches, loterie
    dossier.mkdir(parents=True, exist_ok=True)
    sig = signaux_histoire(H)
    # niches carrées : chaque variante garde son classement
    ALL = [tuple(t) for t in H]
    nd = {}
    nn = {}
    for v in niches.variantes(ALL, ["carre"], T_NICHES, journal=journal, numeros=nn):
        d = {p: [int(u) for u, _ in sorted(v["comptes"][p].items(), key=lambda x: -x[1])][:7] for p in C.POS}
        if any(d.values()): nd[f"{v['cibles']}:{v['cases']}:{v['bons']}"] = d
    # EXPLORER
    seq = dossier / "sequences.txt"
    seq.write_text("\n".join(f"{' '.join(map(str, t[:5]))} | {' '.join(map(str, t[5:]))}" for t in H) + "\n")
    ex = niches.explorer_tests(explorer_runs, journal=lambda m: None, paralleles=1, sequences=seq, dossier=dossier / "explorer")
    sig["EXPLORER"] = {p: [int(u) for u, _ in sorted(ex["comptes"][p].items(), key=lambda x: -x[1])] for p in C.POS}
    # LOTERIE légère
    r = loterie.resumer(loterie.Moteur(H).chercher(LEGER, min_exact=5, min_unite=4, min_diz=6))
    sig["LOTERIE unité"] = {p: [int(u) for u, _ in sorted(r["unite"][p].items(), key=lambda x: -x[1]["methodes"])] for p in C.POS}
    return {"apres": C.cle(H[0]), "tirage": None, "signaux": sig, "niches": nd,
            "lot_diz": {p: {k: [x["n_max"], x["methodes"]] for k, x in r["dizaine"][p].items()} for p in C.POS[:5]},
            "niches_num": {C.POS[i]: {str(x): c for x, c in nn.get(i, collections.Counter()).most_common(40)} for i in range(5)},
            "lot_exact": {p: {k: [e["n_max"], e["methodes"]] for k, e in r["exact"][p].items()} for p in C.POS},
            "lot_libre": {k: [e["n_max"], e["methodes"]] for k, e in r["libre"].items()}}


def _passee(t):
    D = C.tirages_seuls()
    e = entree_rapide(D[t + 1:], C.RUNS / "entrainement" / C.cle(D[t + 1]))
    e["tirage"] = D[t]
    return e


def entrainer(n=60, procs=3):
    """Rejoue les n derniers tirages (chacun avec seulement les tirages plus anciens)."""
    from concurrent.futures import ProcessPoolExecutor, as_completed
    D = C.tirages_seuls(); exp = C.charger(EXPERIENCE, {})
    todo = [t for t in range(n) if "lot_diz" not in exp.get(C.cle(D[t + 1]), {})]
    C.ecrire(ETAT, {"en_cours": True, "fait": 0, "total": len(todo), "debut": time.time()})
    fait = 0
    with ProcessPoolExecutor(procs) as ex:
        futs = [ex.submit(_passee, t) for t in todo]
        for f in as_completed(futs):
            e = f.result()
            exp = C.charger(EXPERIENCE, {})
            anc = exp.get(e["apres"], {})
            for s, d in anc.get("signaux", {}).items():      # garde les tests vivants déjà notés
                e["signaux"].setdefault(s, d)
            exp[e["apres"]] = e; C.ecrire(EXPERIENCE, exp)
            fait += 1
            C.ecrire(ETAT, {"en_cours": True, "fait": fait, "total": len(todo), "debut": C.charger(ETAT, {}).get("debut")})
            print(f"{fait}/{len(todo)}", flush=True)
    apprendre()
    repenser()
    C.ecrire(ETAT, {"en_cours": False, "fait": fait, "total": len(todo), "fin": time.time()})


# ------------------------------------------------------------------ apprentissage
def _vide():
    return [[0, 0] for _ in range(7)]


def _prior(s, p, b):
    if s in VIVANTS:
        return 0.1 + 0.08 * VIVANTS[s].get(p, .3) if b <= 3 else 0.075
    return 0.1


def estime(m, s, p, b):
    h, e = m["tables"].get(s, {}).get(p, _vide())[b]
    return (h + P["A"] * _prior(s, p, b)) / (e + P["A"])


def agreger_niches(nd, rel, p):
    votes = collections.Counter(); mur = any(rel.get(v, {}).get(p, [0, 0])[1] >= 5 for v in nd)
    for v, d in nd.items():
        o = d.get(p) or []
        h, n = rel.get(v, {}).get(p, [0, 0])
        if not o or (mur and n < 5): continue
        r = (h + 1) / (n + 2.5)
        bonus = 1 + P.get("serie_n", 0) * min(rel.get(v, {}).get("s:" + p, 0), 5)
        for i, u in enumerate(o[:4]): votes[u] += r ** P["rel"] * RANG[i] * bonus
    return [u for u, _ in votes.most_common()]


def signaux_complets(m, e, H=None):
    sig = dict(e.get("signaux", {}))
    if H is not None and P.get("idees"):
        from . import idees
        for nom in P["idees"]:
            if nom not in idees.IDEES: continue
            k = (nom, C.cle(H[0]))
            if k not in _CACHE:
                d = {}
                for i, p in enumerate(C.POS):
                    try: d[p] = list(idees.IDEES[nom][1](H, i))
                    except Exception: d[p] = []
                _CACHE[k] = d
            sig["Idée : " + nom] = _CACHE[k]
    if e.get("niches"):
        sig["Niches"] = {p: agreger_niches(e["niches"], m["rel"], p) for p in C.POS}
    return sig


_VECU = {}


def _vecu(s, p):
    """Ce qu'il a vécu sur les vrais tirages : un avis qui a souvent poussé un mauvais choix à cette place
    pèse moins (jusqu'à 2 fois moins), un avis qui a soutenu ses bons numéros pèse plus."""
    if "M" not in _VECU: _VECU["M"] = C.charger(C.DONNEES / "bons_choix.json", {})
    M = _VECU["M"]; b = M.get("par", {}).get(p, {}).get(s, 0); k = M.get("contre", {}).get(p, {}).get(s, 0)
    return 0.5 + (b + 2.0) / (b + k + 4.0) if (b + k) else 1.0


def scores_unites(m, sig, p, extras=()):
    """score de chaque chiffre + ce que chaque test apporte (apport, nom, rang, sorti h fois sur e)."""
    sc = {u: 0.0 for u in range(10)}; apports = {u: [] for u in range(10)}
    lim = lambda est: max(-P["clip"], min(P["clip"], math.log(est / 0.1)))
    for s, d in sig.items():
        o = d.get(p) or []
        if not o: continue
        n = m["n"].get(s, {}).get(p, 0)
        conf = n / (n + P["conf"])
        if s in VIVANTS: conf = max(conf, 0.5)
        if conf == 0: continue
        conf *= 1 + P.get("serie", 0) * min(m.get("affilee", {}).get(s, {}).get(p, 0), 5)
        conf *= _vecu(s, p)
        tab = m["tables"].get(s, {}).get(p, _vide())
        for u in range(10):
            b = bucket(o.index(u)) if u in o else 6
            c = lim(estime(m, s, p, b)) * conf
            sc[u] += c
            if abs(c) > 0.02: apports[u].append((c, s, b, tab[b][0], tab[b][1]))
    for nom, o, tab, n in extras:          # idées : choisies sur une moitié de la mémoire, prouvées sur l'autre
        if not o: continue
        conf = n / (n + P["conf"])
        for u in range(10):
            b = bucket(o.index(u)) if u in o else 6
            h, e = tab[b]
            c = lim((h + P["A"] * 0.1) / (e + P["A"])) * conf
            sc[u] += c
            if abs(c) > 0.02: apports[u].append((c, "Idée : " + nom, b, h, e))
    z = sum(math.exp(v) for v in sc.values())
    return {u: math.exp(v) / z for u, v in sc.items()}, apports


# ------------------------------------------------------------------ les idées : mesurées, choisies, prouvées
def maj_rangs():
    """Pour chaque idée de la réserve et chaque tirage rejoué : à quel rang elle mettait le bon chiffre
    (calculé une seule fois, avec seulement les tirages d'avant)."""
    from . import idees
    D = C.tirages_seuls(); cles = [C.cle(t) for t in D]
    exp = C.charger(EXPERIENCE, {}); R = C.charger(RANGS, {}); n = 0
    for e in exp.values():
        if not e.get("tirage") or e["apres"] not in cles: continue
        manque = [nom for nom in idees.IDEES if e["apres"] not in R.get(nom, {})]
        if not manque: continue
        H = D[cles.index(e["apres"]):]
        for nom in manque:
            f = idees.IDEES[nom][1]; t = ""
            for i in range(7):
                try: o = list(f(H, i))[:10]
                except Exception: o = []
                u = e["tirage"][i] % 10
                t += (_CH[o.index(u)] if u in o else "a") + _CH[len(o)]
            R.setdefault(nom, {})[e["apres"]] = t; n += 1
    if n: C.ecrire(RANGS, R)
    return n


def plan_idees(ent):
    """Pour chaque tirage rejoué (et pour le prochain) : les meilleures idées par position.
    Raisonnement en deux temps pour ne pas se tromper soi-même :
      - CHOIX  : sur les tirages passés de rang pair, on classe les idées (leurs 2 premiers chiffres sortent-ils ?)
      - PREUVE : on ne croit une idée choisie que d'après les tirages passés de rang impair, qu'elle n'a pas servi à choisir.
    Seulement sur les 50 tirages rejoués les plus récents (FENETRE) : 25 pour choisir, 25 pour prouver."""
    from . import idees
    cle = (len(ent), ent[-1]["apres"] if ent else "", len(idees.IDEES))
    if cle in _PLAN: return _PLAN[cle]
    R = C.charger(RANGS, {}); hist = {}; plan = []

    def choisir():
        out = {}
        for i, p in enumerate(C.POS):
            l = []
            for nom, hh in hist.items():
                a = hh[0][i]
                if a[0][1] < 8: continue
                l.append(((a[0][0] + a[1][0] + 1.0) / (a[0][1] + a[1][1] + 10.0), nom))
            l.sort(reverse=True)
            out[p] = [[nom, [list(x) for x in hist[nom][1][i]], hist[nom][1][i][0][1]] for _, nom in l[:12]]
        return out

    def compte(e, k, sg):          # sg = +1 : le tirage entre dans la fenêtre ; -1 : il en sort (trop ancien)
        par = k % 2
        for nom, d in R.items():
            t = d.get(e["apres"])
            if not t or nom not in idees.IDEES: continue
            hh = hist.get(nom)
            if hh is None: hh = hist[nom] = [[[[0, 0] for _ in range(7)] for _ in range(7)] for _ in range(2)]
            for i in range(7):
                L = _CH.index(t[2 * i + 1]); tb = hh[par][i]
                for b in range(4): tb[b][1] += sg * (L > b)
                tb[4][1] += sg * min(max(L - 4, 0), 3); tb[5][1] += sg * max(L - 7, 0); tb[6][1] += sg * (10 - L)
                r = t[2 * i]; tb[6 if r == "a" else bucket(int(r))][0] += sg

    for k, e in enumerate(ent):
        plan.append(choisir())
        compte(e, k, 1)
        if k >= FENETRE: compte(ent[k - FENETRE], k - FENETRE, -1)
    plan.append(choisir())
    _PLAN.clear(); _PLAN[cle] = plan
    return plan


def _ordre_idee(nom, H, i):
    from . import idees
    k = ("I", nom, C.cle(H[0]), i)
    if k not in _CACHE:
        try: _CACHE[k] = list(idees.IDEES[nom][1](H, i))[:10]
        except Exception: _CACHE[k] = []
    return _CACHE[k]


DIZ = ["place", "apres", "methodes"]
DIZ_TXT = {"place": "la place habituelle", "niches": "les numéros lus dans les niches", "apres": "les numéros qui suivent d'habitude ce tirage",
           "methodes": "les méthodes de recherche de la dizaine (6 d'affilée ou plus)"}


def dizaines(H, i, e):
    """Trois façons de passer du chiffre au numéro entier : compte des numéros par source."""
    der = H[0]
    place = collections.Counter(d[i] for d in H)
    ap = collections.Counter()
    for j in range(1, len(H)):
        k = len(set(H[j][:5]) & set(der[:5])) if i < 5 else len(set(H[j][5:]) & set(der[5:]))
        if k: ap[H[j - 1][i]] += k
    out = {"place": place, "apres": ap}
    # (les cases des grilles ne sont pas des numéros du tirage rangés par place : elles ne servent
    #  qu'aux unités. Vérifié le 12/11/2026 : les « numéros lus dans les niches » sont retirés.)
    if i < 5 and P.get("tranches"):          # idées de tranche adoptées
        from . import idees
        for nom in P["tranches"]:
            if nom not in idees.TRANCHES: continue
            k = ("T", nom, C.cle(H[0]), i)
            if k not in _CACHE:
                try: o = list(idees.TRANCHES[nom][1](H, i))
                except Exception: o = []
                _CACHE[k] = collections.Counter({x: (5 - o.index(min(x // 10, 4))) for x in C.DOMAINES[i] if min(x // 10, 4) in o})
            if _CACHE[k]: out["Idée : " + nom] = _CACHE[k]
    ld = e.get("lot_diz", {}).get(C.POS[i])
    if ld:   # méthodes LOTERIE qui donnent la bonne dizaine d'affilée : chaque numéro reçoit le score de sa dizaine
        out["methodes"] = collections.Counter({x: sum(v[1] * (v[0] - 4) for k, v in ld.items() if int(k) == x // 10) for x in C.DOMAINES[i]})
    return out


def poids_diz(m, p):
    w = collections.defaultdict(lambda: 1.0 / 3.0)
    for s, (h, n) in m.get("diz", {}).get(p, {}).items(): w[s] = (h + 1.0) / (n + 3.0)
    for s in DIZ: w[s] = w[s]
    return w


_EXP = {}


def _precedente(H):
    """La fiche du tirage d'avant : sa recherche LOTERIE a été faite un tirage plus tôt (rien du futur)."""
    if len(H) < 2: return {}
    if not _EXP: _EXP.update(C.charger(EXPERIENCE, {}))
    return _EXP.get(C.cle(H[1]), {})


def _chiffres_p2(m, e, p):
    """PISTE 2 : les 2 chiffres que donnent les niches à 3/3 (bonnes les 3 dernières fois à cette place) et le TEST TRUC."""
    c = collections.Counter()
    for v, d in e.get("niches", {}).items():
        if m["rel"].get(v, {}).get("s:" + p, 0) >= 3:
            for r, u in enumerate((d.get(p) or [])[:4]): c[u] += 4 - r
    for s_, d in e.get("signaux", {}).items():
        if "TRUC" in s_:
            for r, u in enumerate((d.get(p) or [])[:4]): c[u] += 2 * (4 - r)
    return [u for u, _ in c.most_common(2)]


def _pistes_numero(m, H, i, e):
    """Pour chaque numéro de LOTERIE à cette place : les pistes du carnet qui le soutiennent.
      2 : son chiffre vient des niches à 3/3 / du TEST TRUC et LOTERIE (sans place fixe) le donne
      4 : LOTERIE le donnait déjà à la série d'avant (il tient encore après un nouveau tirage)
      5 : sa méthode tient 7 fois d'affilée ou plus, ou sa série a grandi depuis la série d'avant
      6 : la dizaine trouvée par les méthodes de dizaine LOTERIE est d'accord avec lui"""
    p = C.POS[i]; lx = e.get("lot_exact", {}).get(p, {}); ll = e.get("lot_libre", {}) if i < 5 else {}
    pr = _precedente(H); px = pr.get("lot_exact", {}).get(p, {}); pl = pr.get("lot_libre", {}) if i < 5 else {}
    dz = e.get("lot_diz", {}).get(p, {}) if i < 5 else {}
    ch2 = _chiffres_p2(m, e, p) if i < 5 else []
    out = collections.defaultdict(set)
    for src, prev, libre in ((lx, px, False), (ll, pl, True)):
        for k, v in src.items():
            x = int(k); n = v[0]
            if libre and x % 10 in ch2: out[x].add(2)
            if k in prev: out[x].add(4)
            if n >= 7 or (k in prev and n > prev[k][0]): out[x].add(5)
            if str(x // 10) in dz: out[x].add(6)
    return out


def _piste7(H, i, e):
    """PISTE 7 (n2 et n3) : sans passer par le chiffre, les numéros LOTERIE qui tombent d'habitude à cette place."""
    ll = e.get("lot_libre", {})
    if i not in (1, 2) or not ll: return {}
    W = H[:600]; place = collections.Counter(d[i] for d in W); tout = collections.Counter(x for d in W for x in d[:5])
    q = {int(k): (place[int(k)] + 0.1) / (tout[int(k)] + 1.0) * max(v[0] - 4, 1) for k, v in ll.items() if int(k) in C.DOMAINES[i]}
    z = sum(q.values())
    return {x: v / z for x, v in q.items()} if z else {}


def numeros(m, H, i, PU, e):
    p = C.POS[i]; lot_exact = e.get("lot_exact", {}); lot_libre = e.get("lot_libre", {})
    src = dizaines(H, i, e); w = poids_diz(m, p)
    wt = sum(w[s] for s in src)
    he, ne = m["lot"]["exact"].get(p, [0, 0]); hl, nl = m["lot"]["libre"]
    base = 1 / 12 if i >= 5 else 0.05
    ge = max(0.0, min(3.0, ((he + base * 4) / (ne + 4)) / base - 1))
    gl = max(0.0, min(3.0, ((hl + 0.1 * 10) / (nl + 10)) / 0.1 - 1))
    tot = {s: collections.Counter() for s in src}
    for s, c in src.items():
        for x in C.DOMAINES[i]: tot[s][x % 10] += c[x] + 0.3
    out = {}
    for x in C.DOMAINES[i]:
        cond = sum(w[s] / wt * (src[s][x] + 0.3) / tot[s][x % 10] for s in src)
        v = PU[x % 10] * cond
        if str(x) in lot_exact.get(p, {}): v *= 1 + ge * min(lot_exact[p][str(x)][1], 3)
        if i < 5 and str(x) in lot_libre: v *= 1 + gl * min(lot_libre[str(x)][1], 4) / 2
        out[x] = v
    lg = e.get("lot_grand")
    if lg:        # la grande recherche LOTERIE pèse selon ce que ses séries passées ont vraiment donné, rang par rang
        from . import loterie
        st = m.get("serie_rangs") or {"exact": [[0, 0]] * 4, "libre": [[0, 0]] * 4}
        taux = lambda b, base: (b[0] + base * 3) / (b[1] + 3)
        for r, k in enumerate(loterie._classe(lg["exact"].get(p, {}))):
            if int(k) in out: out[int(k)] *= 1 + 10 * taux(st["exact"][min(r, 3)], 0.15)
        if i < 5:
            for r, k in enumerate(loterie._classe(lg["libre"])):
                if int(k) in out: out[int(k)] *= 1 + 10 * taux(st["libre"][min(r // 3, 3)], 0.1)
    if any(P.get(k_, 0) for k_ in ("p2", "p4", "p5", "p6")):      # pistes du carnet (seulement si elles ont prouvé qu'elles aident)
        for x, ks in _pistes_numero(m, H, i, e).items():
            if x in out:
                for k_ in ks: out[x] *= 1 + P.get(f"p{k_}", 0)
    z = sum(out.values()); pn = {x: v / z for x, v in out.items()}
    q7 = _piste7(H, i, e) if P.get("p7", 0) > 0 else {}
    if q7: pn = {x: (1 - P["p7"]) * v + P["p7"] * q7.get(x, 0.0) for x, v in pn.items()}
    return pn


def sequences(H, PN, nb=6):
    """Regarde l'ensemble : numéros rangés, et il garde ses 1ers choix. (Plus de préférence pour les numéros « qui se suivent
    souvent » depuis le 09/12 : 26 → 35 numéros à leur place sur 50 tirages. Plus de limite « au plus 1 repris du tirage
    d'avant » depuis le 10/12 : elle jetait ses 1ers choix, comme le 36 du 08/12 ; 35 → 37 sur 50 tirages, 160 sur 306.
    Plus de bonus « paire d'étoiles sortie souvent ensemble » depuis le 10/12 au soir : compté sur tout le passé depuis 2004,
    il défavorisait les étoiles 10, 11 et 12 (qui n'existent que depuis 2011 et 2016) et jetait le 1er choix pour e2 dans
    10 tirages sur 50 ; les 2 étoiles sont maintenant les 1ers choix du cerveau pour e1 et e2 : 37 → 40 sur 50 tirages.)"""
    cand = [sorted(PN[i], key=lambda x: -PN[i][x])[:9] for i in range(5)]
    beam = [(math.log(PN[0][x]), (x,)) for x in cand[0]]
    for i in range(1, 5):
        nv = []
        for sc, s in beam:
            for x in cand[i]:
                if x > s[-1]: nv.append((sc + math.log(PN[i][x]), s + (x,)))
        beam = sorted(nv, reverse=True)[:400]
    choisies = []
    for sc, s in beam:
        if all(len(set(s) ^ set(o)) >= 4 for o in choisies): choisies.append(s)
        if len(choisies) == nb: break
    et = sorted(((PN[5][a] * PN[6][b], a, b) for a in PN[5] for b in PN[6] if a < b), reverse=True)
    out = []
    for k, s in enumerate(choisies):
        ok = [(a, b) for _, a, b in et]
        a, b = ok[min(k, 2) % len(ok)] if k < 3 else ok[k % min(3, len(ok))]
        out.append(list(s) + [a, b])
    return out


def predire(m, e, H, plan=None):
    """sig = nos tests (ils apprennent) ; aff = nos tests + les idées retenues, pour l'affichage."""
    from . import idees
    sig = signaux_complets(m, e, H); aff = {s: dict(d) for s, d in sig.items()}
    PU, AP, PN = [], [], []
    for i, p in enumerate(C.POS):
        extras = []
        for nom, tab, n in (plan or {}).get(p, [])[:int(P["k_idees"])]:
            if nom not in idees.IDEES: continue
            # une idée n'est écoutée que si elle est PROUVÉE : sur la moitié « preuve », son 1er chiffre doit sortir assez souvent
            if tab[0][1] < PREUVE_MIN or (tab[0][0] + 1.0) / (tab[0][1] + 10.0) < SEUIL: continue
            o = _ordre_idee(nom, H, i); extras.append((nom, o, tab, n))
            aff.setdefault("Idée : " + nom, {})[p] = o
        pu, ap = scores_unites(m, sig, p, extras)
        PU.append(pu); AP.append(ap)
        pn = numeros(m, H, i, pu, e)
        ec = m.get("diag", {}).get(p, {}).get("ecarts", {}); tot = sum(v for k, v in ec.items() if abs(int(k)) <= 3)
        if P.get("flou", 0) > 0 and tot >= 15:      # il se sert de ses écarts passés : s'il est souvent 1 trop haut, il redescend
            f = P["flou"]; nv = {x: (1 - f) * v for x, v in pn.items()}
            for k, v in ec.items():
                d_ = int(k)
                if abs(d_) > 3: continue
                for x, px in pn.items():
                    if x - d_ in nv: nv[x - d_] += f * px * v / tot
            z = sum(nv.values()); pn = {x: v / z for x, v in nv.items()}
        PN.append(pn)
    return sig, PU, AP, PN, aff


def apprendre(ecrire=True, sequences_aussi=True):
    """Relit toute la mémoire du plus ancien au plus récent. Avant d'apprendre un tirage,
    le cerveau fait sa prédiction avec ce qu'il savait : c'est son bulletin."""
    D = C.tirages_seuls(); cles = [C.cle(t) for t in D]
    exp = C.charger(EXPERIENCE, {}); _EXP.clear(); _EXP.update(exp)
    ent = sorted((e for e in exp.values() if e.get("tirage") and e["apres"] in cles), key=lambda e: -cles.index(e["apres"]))
    m = {"tables": {}, "n": {}, "rel": {}, "lot": {"exact": {}, "libre": [0, 0]}, "entrees": len(ent),
         "bulletin": {p: {"n": 0, "top1": 0, "top4": 0, "exact": 0, "exact3": 0} for p in C.POS},
         "sequence": {"n": 0, "numeros": 0, "etoiles": 0, "meilleur": 0}, "accord": {}, "derniers": [], "diz": {},
         "erreurs": {p: {"exact": 0, "dizaine": 0, "top4": 0, "rate": 0} for p in C.POS}}
    plan = plan_idees(ent); notes_e = []; dates = {tuple(t): d for d, t in C.lire_tirages()}
    for k, e in enumerate(ent):
        H = D[cles.index(e["apres"]):]; vrai = e["tirage"]
        sig, PU, AP, PN, aff = predire(m, e, H, plan[k])
        if k >= max(10, len(ent) - FENETRE):          # bulletin et points : seulement ses 50 tirages les plus récents
            ligne = {"apres": e["apres"], "tirage": vrai, "pos": {}}; pts = 0
            for i, p in enumerate(C.POS):
                o = sorted(PU[i], key=lambda u: -PU[i][u]); on = sorted(PN[i], key=lambda x: -PN[i][x])
                b = m["bulletin"][p]; b["n"] += 1
                b["top1"] += vrai[i] % 10 == o[0]; b["top4"] += vrai[i] % 10 in o[:4]
                b["exact"] += vrai[i] == on[0]; b["exact3"] += vrai[i] in on[:3]
                pts += (vrai[i] % 10 in o[:4]) + 2 * (vrai[i] in on[:3]) + 3 * (vrai[i] == on[0])
                na = sum(1 for d in aff.values() if (d.get(p) or [None])[0] == o[0])
                a = m["accord"].setdefault(str(min(na, 4)), [0, 0]); a[1] += 1; a[0] += vrai[i] % 10 == o[0]
                ligne["pos"][p] = {"top4": o[:4], "numero": on[0], "ok": vrai[i] % 10 in o[:4]}
                dg = m.setdefault("diag", {}).setdefault(p, {"n": 0, "a1": 0, "tranche": 0, "autre_place": 0, "chiffre_ailleurs": 0, "biais": 0, "ecarts": {}})
                dg["n"] += 1; d_ = on[0] - vrai[i]
                dg["a1"] += abs(d_) == 1; dg["tranche"] += min(on[0] // 10, 4) == min(vrai[i] // 10, 4)
                dg["biais"] += d_; dg["ecarts"][str(d_)] = dg["ecarts"].get(str(d_), 0) + 1
                if i < 5:
                    dg["autre_place"] += on[0] != vrai[i] and on[0] in vrai[:5]
                    if on[0] != vrai[i] and on[0] in vrai[:5]:
                        k_ = str(vrai.index(on[0]) - i); dg.setdefault("decal", {}); dg["decal"][k_] = dg["decal"].get(k_, 0) + 1
                    dg["chiffre_ailleurs"] += o[0] != vrai[i] % 10 and o[0] in [x % 10 for x in vrai[:5]]
                er = m["erreurs"][p]      # le type d'erreur : c'est ce qui décide comment il se corrige
                if on[0] == vrai[i]: er["exact"] += 1
                elif on[0] % 10 == vrai[i] % 10: er["dizaine"] += 1
                elif vrai[i] % 10 in o[:4]: er["top4"] += 1
                else: er["rate"] += 1
            seqs = sequences(H, PN, 6) if sequences_aussi else []
            if sequences_aussi:     # ce que Moon compte : les numéros de la 1re séquence sortis à leur place
                m.setdefault("pts_seq", []).append(sum(a == b for a, b in zip(seqs[0], vrai)) if seqs else 0)
            if seqs:
                s = m["sequence"]; s["n"] += 1
                s["numeros"] += len(set(seqs[0][:5]) & set(vrai[:5])); s["etoiles"] += len(set(seqs[0][5:]) & set(vrai[5:]))
                s["meilleur"] += max(len(set(q[:5]) & set(vrai[:5])) + len(set(q[5:]) & set(vrai[5:])) for q in seqs)
            m["derniers"] = (m["derniers"] + [ligne])[-8:]; m.setdefault("pts", []).append(pts)
            m.setdefault("pts_cles", []).append(C.cle(vrai))      # quel tirage a donné ces points (pour l'épreuve)
        if k >= 10 and ecrire:
            # il prend une note complète pour CHAQUE tirage rejoué (même ancien), exactement comme pour un vrai tirage
            ords = [(sorted(PU[i], key=lambda u: -PU[i][u]), sorted(PN[i], key=lambda x: -PN[i][x])) for i in range(7)]
            notes_e.append(_note({"apres": H[0], "sequence": [on_[0] for _, on_ in ords],
                                  "positions": [{"pos": C.POS[i], "numero": on_[0], "chiffres": ou_[:4], "autres": on_[1:5]} for i, (ou_, on_) in enumerate(ords)],
                                  "tests": {s: {p_: (d.get(p_) or [])[:4] for p_ in C.POS} for s, d in aff.items()}}, vrai, dates.get(tuple(vrai), "?")))
        # --- il apprend ce tirage
        for s, d in sig.items():
            for i, p in enumerate(C.POS):
                o = d.get(p) or []
                if not o: continue
                af = m.setdefault("affilee", {}).setdefault(s, {})
                af[p] = af.get(p, 0) + 1 if vrai[i] % 10 in o[:4] else 0
                tab = m["tables"].setdefault(s, {}).setdefault(p, _vide())
                m["n"].setdefault(s, {}); m["n"][s][p] = m["n"][s].get(p, 0) + 1
                for u in range(10):
                    b = bucket(o.index(u)) if u in o else 6
                    tab[b][1] += 1; tab[b][0] += (u == vrai[i] % 10)
        for i, p in enumerate(C.POS):          # la dizaine : qui trouve le bon numéro quand on connaît le chiffre ?
            memes = [y for y in C.DOMAINES[i] if y % 10 == vrai[i] % 10]
            if len(memes) < 2: continue
            for s, c in dizaines(H, i, e).items():
                r = m["diz"].setdefault(p, {}).setdefault(s, [0, 0]); r[1] += 1
                r[0] += max(memes, key=lambda y: c[y]) == vrai[i]
        for v, d in e.get("niches", {}).items():
            for i, p in enumerate(C.POS):
                o = d.get(p) or []
                if not o: continue
                r = m["rel"].setdefault(v, {}).setdefault(p, [0, 0]); r[1] += 1; r[0] += vrai[i] % 10 in o[:4]
                m["rel"][v]["s:" + p] = m["rel"][v].get("s:" + p, 0) + 1 if vrai[i] % 10 in o[:4] else 0
        for i, p in enumerate(C.POS):
            for x in e.get("lot_exact", {}).get(p, {}):
                r = m["lot"]["exact"].setdefault(p, [0, 0]); r[1] += 1; r[0] += int(x) == vrai[i]
        for x in e.get("lot_libre", {}):
            m["lot"]["libre"][1] += 1; m["lot"]["libre"][0] += int(x) in vrai[:5]
    m["plan_final"] = plan[-1] if plan else {}
    from . import loterie as _L
    m["serie_rangs"] = _L.rang_stats(D)
    m["lecons"] = [x.replace("de les ", "des ").replace("à les ", "aux ").replace("de le ", "du ").replace("à le ", "au ") for x in lecons(m)]
    if ecrire:
        C.ecrire(C.DONNEES / "notes_entrainement.json", notes_e); relire()
        m["lecons"] = [x.replace("de les ", "des ").replace("à les ", "aux ").replace("de le ", "du ").replace("à le ", "au ") for x in lecons(m)]
        C.ecrire(MODELE, m)
    return m


def modele():
    return C.charger(MODELE, None) or apprendre()


# ------------------------------------------------------------------ ce qu'il a appris, en phrases
def lecons(m):
    out = []
    for i, p in enumerate(C.POS):
        l = []
        for s, d in m["tables"].items():
            n = m["n"].get(s, {}).get(p, 0)
            if n < 8 or s in ("Même chiffre", "Chiffre d'il y a 2 tirages"): continue
            h = sum(d[p][b][0] for b in range(4)); l.append((h / n, h, n, s))
        if l:
            l.sort(reverse=True)
            out.append(f"En {p}, j'écoute surtout {ARTICLE.get(l[0][3], l[0][3])} : le bon chiffre était dans son top 4 {l[0][1]} fois sur {l[0][2]}.")
            if len(l) > 1 and l[-1][3] != l[0][3]:
                out.append(f"En {p}, je me méfie de {ARTICLE.get(l[-1][3], l[-1][3])} : seulement {l[-1][1]} fois sur {l[-1][2]}.")
        best = None
        for v, d in m["rel"].items():
            h, n = d.get(p, [0, 0])
            if n >= 10 and (best is None or h / n > best[0]): best = (h / n, h, n, v)
        if best:
            T, c, b = best[3].split(":")
            out.append(f"En {p}, la niche la plus fiable est « {c} cases, {b} bons, {T} cibles » : {best[1]} fois sur {best[2]}.")
    for p in C.POS[:5]:
        er = m.get("erreurs", {}).get(p, {})
        if er and er["dizaine"] >= max(2, er["exact"]):
            out.append(f"Mon erreur en {p} : j'ai eu le bon chiffre mais la mauvaise dizaine {er['dizaine']} fois (numéro exact {er['exact']} fois). Je me corrige : ma 2e séquence change la dizaine à cette place.")
    for p in C.POS:
        dg = m.get("diag", {}).get(p)
        if not dg or dg["n"] < 15: continue
        b_ = dg["biais"] / dg["n"]
        if abs(b_) >= 2: out.append(f"En {p}, je propose en moyenne {abs(b_):.0f} {'trop haut' if b_ > 0 else 'trop bas'} : j'en tiens compte.")
        if dg["a1"] * 6 >= dg["n"]: out.append(f"En {p}, je suis tombé à 1 près {dg['a1']} fois sur {dg['n']} : je regarde aussi les voisins de mon numéro.")
        if dg.get("autre_place", 0) * 8 >= dg["n"]: out.append(f"En {p}, mon numéro est sorti mais à une autre place {dg['autre_place']} fois sur {dg['n']}.")
        if dg.get("chiffre_ailleurs", 0) * 3 >= dg["n"]: out.append(f"En {p}, mon 1er chiffre est sorti à une autre place {dg['chiffre_ailleurs']} fois sur {dg['n']} : le chiffre est bon, c'est la place qui est fausse.")
        if dg.get("decal"):
            k_, n_ = max(dg["decal"].items(), key=lambda x: x[1])
            out.append(f"En {p}, quand mon numéro sort ailleurs, c'est le plus souvent {abs(int(k_))} place(s) {'plus loin' if int(k_) > 0 else 'plus tôt'} ({n_} fois).")
    pire = max(C.POS, key=lambda p: m["erreurs"][p]["rate"]) if m.get("erreurs") else None
    if pire and m["erreurs"][pire]["rate"]:
        n = sum(m["erreurs"][pire].values())
        out.append(f"Ma position la plus difficile est {pire} : raté {m['erreurs'][pire]['rate']} fois sur {n}. J'y mets moins de poids quand je classe mes séquences.")
    for p in C.POS[:5]:
        d = m.get("diz", {}).get(p, {})
        l = sorted(((h / n, h, n, s) for s, (h, n) in d.items() if n >= 8), reverse=True)
        if l: out.append(f"Pour la dizaine en {p}, je me fie d'abord à {DIZ_TXT.get(l[0][3], l[0][3])} : bon numéro {l[0][1]} fois sur {l[0][2]}" + (f" (contre {l[-1][1]} sur {l[-1][2]} pour {DIZ_TXT.get(l[-1][3], l[-1][3])})." if len(l) > 1 else "."))
    from . import idees
    for p in C.POS:
        l = [(( t[0][0] + 1.0) / (t[0][1] + 10.0), nom, t[0][0], t[0][1]) for nom, t, n in m.get("plan_final", {}).get(p, [])[:int(P["k_idees"])] if nom in idees.IDEES and t[0][1] >= 8]
        if l:
            _, nom, h, e = max(l)
            out.append(f"En {p}, mon idée la mieux prouvée : {idees.IDEES[nom][0]}. Sur la moitié de ma mémoire qui sert de preuve, son 1er chiffre est sorti {h} fois sur {e}.")
    for k in ("3", "4"):
        if k in m["accord"] and m["accord"][k][1] >= 5:
            h, n = m["accord"][k]
            out.append(f"Quand {k}{' tests ou plus' if k == '4' else ' tests'} mettent le même chiffre en 1er que moi, ce chiffre est sorti {h} fois sur {n}.")
    for k in C.charger(C.DONNEES / "conclusions.json", []): out.append("En relisant mes notes : " + k["texte"])
    reg = C.charger(REGLAGES, {}).get("registre", {})
    if reg:
        g = sum(1 for x in reg.values() if x["garde"])
        out.append(f"Mon registre : {len(reg)} changements essayés et notés, {g} m'ont aidé, {len(reg) - g} ne m'ont pas aidé. Je ne réessaie jamais la même chose tant que ma mémoire n'a pas grandi.")
    Rg = C.charger(RANGS, {})
    if Rg: out.append(f"Mes idées : {len(Rg)} mesurées et notées tirage par tirage. Celles qui n'ont pas passé la preuve restent notées comme inutiles pour l'instant, je ne les écoute pas.")
    M = C.charger(C.DONNEES / "bons_choix.json", None)
    if M and (M["retires"] or M["gardes"]):
        out.append(f"Sur les vrais tirages, j'ai trouvé {M['retires'] + M['gardes']} bon(s) numéro(s) à la bonne place à un moment : j'en ai gardé {M['gardes']} et retiré {M['retires']}. Je ne dois pas lâcher un numéro sans une preuve plus forte.")
        for p, d in M["par"].items():
            s, n = max(d.items(), key=lambda x: x[1]); out.append(f"En {p}, mes bons numéros étaient surtout soutenus par : {s}.")
    if M:
        for p, d in M.get("contre", {}).items():
            s, n = max(d.items(), key=lambda x: x[1])
            if n >= 2: out.append(f"En {p}, ce qui m'a le plus souvent poussé vers un mauvais choix : {s} ({n} tirages). Je lui fais moins confiance à cette place.")
    hl, nl = m["lot"]["libre"]
    if nl: out.append(f"Les numéros LOTERIE « sans place fixe » sont sortis {hl} fois sur {nl}.")
    for p in ("e1", "e2", "n5"):
        h, n = m["lot"]["exact"].get(p, [0, 0])
        if n >= 5: out.append(f"Les numéros LOTERIE exacts en {p} sont sortis {h} fois sur {n}.")
    return out


def _nom(s):
    from . import idees
    if s.startswith("Idée : "):
        return "L'idée « " + idees.IDEES.get(s[7:], (s[7:],))[0] + " »"
    n = ARTICLE.get(s, s); return n[0].upper() + n[1:]


def _pourquoi(m, i, x, PU, AP, PN, e, H, aff):
    """Le raisonnement, écrit : qui est pour, qui est contre, la meilleure preuve, et la confiance réelle."""
    p = C.POS[i]; u = x % 10
    avis = [s for s, d in aff.items() if d.get(p)]
    pour = [s for s in avis if u in aff[s][p][:4]]
    txt = f"Chiffre {u} : {len(pour)} avis pour, {len(avis) - len(pour)} contre."
    preuves = sorted((a for a in AP[u] if a[0] > 0 and a[2] < 4 and a[4] >= 5), key=lambda a: -(a[3] + 1.0) / (a[4] + 10.0))[:2]
    for c, s, b, h, ex in preuves:
        nom = _nom(s)
        txt += f" {nom} le {'mettent' if nom.startswith('Les ') else 'met'} {RANGS_TXT[b]} : dans ce cas, il est sorti {h} fois sur {ex}."
    if not preuves or max((a[3] + 1.0) / (a[4] + 10.0) for a in preuves) < 0.2:
        txt += " Aucun avis n'est vraiment fort ici : c'est seulement le chiffre le mieux soutenu."
    bl = m["bulletin"][p]
    if bl["n"]: txt += f" Ma confiance à cette place : mon 1er chiffre est sorti {bl['top1']} fois sur {bl['n']}, et le bon était dans mes 4 premiers {bl['top4']} fois."
    memes = [y for y in C.DOMAINES[i] if y % 10 == u]
    if len(memes) > 1:
        src = dizaines(H, i, e); w = poids_diz(m, p)
        pour = [sn for sn, c in src.items() if max(memes, key=lambda y: c[y]) == x]
        if pour:
            best = max(pour, key=lambda sn: w[sn]); h, n = m.get("diz", {}).get(p, {}).get(best, [0, 0])
            from . import idees as _I
            nomd = DIZ_TXT.get(best) or ("l'idée « " + _I.TRANCHES.get(best[7:], (best,))[0] + " »")
            txt += f" Numéro {x} : choisi par {nomd}" + (f" (bonne dizaine {h} fois sur {n} en {p})." if n >= 5 else ".")
        else:
            txt += f" Numéro {x} : c'est le meilleur mélange des indices, mais aucun ne le met seul en tête : la dizaine reste incertaine."
    if str(x) in e.get("lot_exact", {}).get(p, {}):
        n, k = e["lot_exact"][p][str(x)]; txt += f" LOTERIE le donne exactement ici ({n} d'affilée{', ' + str(k) + ' méthodes' if k > 1 else ''})."
    elif i < 5 and str(x) in e.get("lot_libre", {}):
        n, k = e["lot_libre"][str(x)]; txt += f" LOTERIE le donne aussi ({n} d'affilée{', ' + str(k) + ' méthodes' if k > 1 else ''})."
    dits = {2: "Piste 2 : son chiffre vient des niches à 3/3 et LOTERIE le donne", 4: "Piste 4 : LOTERIE le donnait déjà à la série d'avant",
            5: "Piste 5 : sa méthode LOTERIE tient 7 fois d'affilée ou plus, ou sa série grandit", 6: "Piste 6 : la dizaine des méthodes LOTERIE est d'accord"}
    for k_ in sorted(_pistes_numero(m, H, i, e).get(x, set())):
        if P.get(f"p{k_}", 0) > 0: txt += f" {dits[k_]}."
    if P.get("p7", 0) > 0 and x in _piste7(H, i, e): txt += " Piste 7 : LOTERIE le donne et il tombe souvent à cette place."
    return txt


def penser(e, D):
    """Résultat complet pour le tirage qui suit D[0]."""
    m = modele()
    sig, PU, AP, PN, aff = predire(m, e, D, m.get("plan_final"))
    seqs = sequences(D, PN, 6)
    principal = seqs[0] if seqs else [max(PN[i], key=lambda x: PN[i][x]) for i in range(7)]
    corrige, faits = appliquer_conclusions(principal, PU, PN, aff)        # il relit ses notes avant de décider
    if faits and corrige not in seqs: seqs = [corrige] + seqs[:5]; principal = corrige
    # correction apprise de ses erreurs : là où il se trompe souvent de dizaine, la 2e séquence la change
    er = m.get("erreurs", {})
    faibles = sorted((p for p in C.POS[:5] if er.get(p, {}).get("dizaine", 0) >= max(2, er.get(p, {}).get("exact", 0))),
                     key=lambda p: -er[p]["dizaine"])[:2]
    if faibles:
        v = list(principal)
        for p in faibles:
            i = C.POS.index(p)
            for y in sorted((y for y in C.DOMAINES[i] if y % 10 == v[i] % 10 and y != v[i]), key=lambda y: -PN[i][y]):
                t = v[:i] + [y] + v[i + 1:]
                if t[:5] == sorted(set(t[:5])) and len(set(t[:5])) == 5: v = t; break
        if v != list(principal) and v not in seqs: seqs = [seqs[0], v] + seqs[1:5]
    positions = []
    for i, p in enumerate(C.POS):
        x = principal[i]
        ou = sorted(PU[i], key=lambda u: -PU[i][u]); on = sorted(PN[i], key=lambda y: -PN[i][y])
        nb = sum(1 for d in aff.values() if x % 10 in (d.get(p) or [])[:4])
        b = m["bulletin"][p]
        memes = sorted((y for y in C.DOMAINES[i] if y % 10 == x % 10 and y != x), key=lambda y: -PN[i][y])[:3]
        positions.append({"pos": p, "numero": x, "memes": memes, "chiffres": ou[:4], "autres": [y for y in on if y != x][:4], "top4": on[:4],
                          "tests_pour": nb, "tests_total": sum(1 for d in aff.values() if d.get(p)),
                          "force": round(PU[i][x % 10], 3),
                          "pourquoi": _pourquoi(m, i, x, PU[i], AP[i], PN[i], e, D, aff),
                          "bulletin": f"Sur les {b['n']} derniers tirages rejoués, le bon chiffre était dans mon top 4 {b['top4']} fois." if b["n"] else ""})
    e = dict(e); e["tirage"] = None
    # il garde TOUTES ses décisions pour ce tirage (avec les réglages du moment) pour les juger quand il sortira
    try:
        f = C.DONNEES / "decisions" / (C.cle(D[0]) + ".json"); f.parent.mkdir(exist_ok=True)
        L = C.charger(f, [])
        if not L or L[-1]["sequences"][0] != list(principal):
            L.append({"date": time.strftime("%d/%m %H:%M"), "sequences": [list(principal)] + [list(q) for q in seqs[1:]], "reglages": dict(P),
                      "pour": [[s for s, d in aff.items() if principal[i] % 10 in (d.get(p) or [])[:4]] for i, p in enumerate(C.POS)]})
            C.ecrire(f, L[-60:])
    except Exception: pass
    return {"apres": D[0], "apres_cle": C.cle(D[0]), "date": time.strftime("%d/%m/%Y %H:%M"),
            "sequence": principal, "autres": seqs[1:], "positions": positions,
            "relecture": faits,
            "tests": {(_nom(s) if s.startswith("Idée : ") else s): {p: (d.get(p) or [])[:4] for p in C.POS} for s, d in aff.items()},
            "cerveau": {"entrees": m["entrees"], "erreurs": m.get("erreurs", {}), "bulletin": m["bulletin"], "sequence": m["sequence"], "lecons": m.get("lecons", [])},
            "entree": e}


# ------------------------------------------------------------------ il s'améliore tout seul
def _points(m):
    """Ce qu'il fait sur ses 50 tirages les plus récents : les numéros de sa 1re séquence sortis à leur place (ce que
    Moon compte ; avant le 09/12 c'était un barème sur son classement par place). Rendus en 3 nombres :
    total, 25 plus anciens, 25 plus récents."""
    p = m["pts_seq"]; h = len(p) // 2
    return sum(p), sum(p[:h]), sum(p[h:])


def _compte(R):
    """Un essai de plus, compté pour la machine où il a été fait (le Mac ou GitHub)."""
    L = R.setdefault("essais_lieux", {}); L[C.LIEU] = L.get(C.LIEU, 0) + 1
    R["essais"] = sum(L.values())


EPREUVE_TIRAGES = 4      # un réglage à l'épreuve qui n'a pas battu le réglage affiché en 4 vrais tirages est abandonné pour de bon
EPREUVE_MAX = 6          # réglages à l'épreuve des vrais tirages en même temps (celui affiché compris)
ARCHIVE_MAX = 60         # ses anciens réglages, réessayés à chaque nouveau tirage
DUREE_ESSAIS_S = 50 * 60  # au plus 50 min d'essais par passage : les passages ne s'empilent pas sur le Mac
MESURE = "numeros_place_seq1_v3"   # ce qui est compté : les numéros de la 1re séquence sortis à leur place (v2 : séquence sans limite « repris du tirage d'avant », 10/12 ; v3 : étoiles sans bonus des paires, 10/12 soir)
ANNONCES = []            # ce qui a changé à l'épreuve pendant ce passage (auto.py l'écrit dans son journal)


def _sig(q):
    """Signature d'un réglage, sans la fenêtre : deux réglages identiques ont la même (ordre et 2 / 2.0 sans importance)."""
    out = []
    for a in sorted(q):
        if a in ("ecarte", "idees"): continue
        v = q[a]
        if isinstance(v, (list, tuple)): v = ",".join(sorted(map(str, v)))
        elif isinstance(v, bool): v = str(v)
        elif isinstance(v, (int, float)): v = f"{float(v):g}"
        out.append(f"{a}={v}")
    return "|".join(out)


def _propre(q):
    """Un réglage complet : les valeurs de départ pour ce qui manque, aucun test écarté, aucune idée forcée."""
    r = dict(DEPART); r.update({k: v for k, v in (q or {}).items() if k in DEPART})
    r["ecarte"] = []; r["idees"] = []; r["tranches"] = list(r.get("tranches") or [])
    return r


def _archiver(R, q, date, origine):
    """Garde un réglage dans son archive (une seule fois, avec sa première date) ; le plus récent passe à la fin."""
    A = R.setdefault("archive", []); s = _sig(_propre(q))
    deja = next((a for a in A if _sig(_propre(a["reglages"])) == s), None)
    if deja: A.remove(deja); A.append(deja)
    else: A.append({"reglages": _propre(q), "date": date, "origine": origine})
    del A[:-ARCHIVE_MAX]


def _archive_depart(R):
    """La première fois : tous les réglages qui ont servi à une vraie décision (dossier decisions/), dans l'ordre des dates."""
    L = []
    for f in (C.DONNEES / "decisions").glob("*.json"):
        for d in C.charger(f, []):
            if d.get("reglages"):
                dt = str(d.get("date", "?")); L.append(((dt[3:5], dt[0:2], dt[6:]), dt, d["reglages"]))
    for _, dt, q in sorted(L, key=lambda x: x[0]): _archiver(R, q, dt, "décision")


def _fenetre(m):
    """Sa fenêtre de jugement (ses 50 derniers tirages rejoués) : elle change à chaque nouveau tirage."""
    return f"{m.get('entrees', 0)}:{(m.get('pts_cles') or ['?'])[-1]}"


def _muter(base, rng):
    """Un petit changement au hasard dans un réglage (les mêmes sortes de changements que depuis le début)."""
    from . import idees
    for _ in range(20):
        q = dict(base); q["tranches"] = list(base.get("tranches", []))
        k = rng.choice(["A", "conf", "clip", "rel", "k_idees", "tranche", "serie", "serie_n", "flou", "flou", "flou", "piste", "piste"])
        quoi = {"A": "prudence", "conf": "expérience demandée", "clip": "poids maximum d'un avis", "rel": "préférence pour les niches fiables"}.get(k, k)
        if k == "A": q["A"] = round(max(1.0, base["A"] * rng.choice([0.5, 0.7, 1.4, 2.0])), 2)
        elif k == "conf": q["conf"] = round(max(1.0, base["conf"] * rng.choice([0.5, 0.7, 1.4, 2.0])), 2)
        elif k == "clip": q["clip"] = round(min(3.0, max(0.3, base["clip"] * rng.choice([0.6, 0.8, 1.25, 1.6]))), 2)
        elif k == "rel": q["rel"] = round(min(8.0, max(0.5, base["rel"] * rng.choice([0.5, 0.75, 1.5, 2.0]))), 2)
        elif k == "flou":
            q[k] = rng.choice([x for x in (0.0, 0.1, 0.2, 0.35, 0.5) if x != base.get(k, 0)]); quoi = f"correction par mes écarts habituels = {q[k]}"
        elif k in ("serie", "serie_n"):
            q[k] = rng.choice([x for x in (0.0, 0.1, 0.2, 0.4, 0.8) if x != base.get(k, 0)]); quoi = f"bonus d'affilée ({k}) = {q[k]}"
        elif k == "piste":
            k2 = rng.choice(["p2", "p4", "p5", "p6", "p7"])
            vals = (0.0, 0.1, 0.2, 0.35, 0.5) if k2 == "p7" else (0.0, 0.25, 0.5, 1.0, 2.0)
            q[k2] = rng.choice([x for x in vals if x != base.get(k2, 0)]); quoi = f"piste {k2[1]} du carnet = {q[k2]}"
        elif k == "k_idees":
            q["k_idees"] = max(0, min(12, int(base["k_idees"]) + rng.choice([-3, -2, -1, 1, 2, 3]))); quoi = f"{q['k_idees']} idées par position"
        else:
            n = rng.choice(list(idees.TRANCHES))
            if n in q["tranches"]: q["tranches"].remove(n); quoi = f"j'abandonne l'idée de tranche « {n} »"
            elif len(q["tranches"]) < 6: q["tranches"].append(n); quoi = f"idée de tranche « {n} »"
        if _sig(q) != _sig(base): return q, quoi
    return q, quoi


def _avec(q):
    """Ce que fait le cerveau avec le réglage q, sans rien écrire ; son réglage du moment est remis ensuite."""
    global P
    ancien = P; P = _propre(q)
    try:
        return apprendre(ecrire=False, sequences_aussi=True)
    finally:
        P = ancien


def _rangs():
    """Place de chaque tirage connu : 0 = le plus récent."""
    return {C.cle(t): i for i, t in enumerate(C.tirages_seuls())}


def _apres(m, cle, rang):
    """Ses points sur chacun des vrais tirages sortis APRÈS le tirage « cle » : ceux qu'un réglage entré à l'épreuve
    à ce moment-là n'avait jamais vus."""
    r0 = rang.get(cle)
    if r0 is None: return {}
    return {k: p for k, p in zip(m.get("pts_cles") or [], m["pts_seq"]) if rang.get(k, r0) < r0}


def _tirages_apres(n):
    return f"{n} vrai{'s' if n > 1 else ''} tirage{'s' if n > 1 else ''} sorti{'s' if n > 1 else ''} après lui"


def _nouveau(q, date, cle, origine):
    return {"reglages": _propre(q), "date": date, "cle": cle, "origine": origine, "points": {}}


def _reprendre_epreuve(R, c):
    """L'épreuve à plusieurs. L'ancienne (un réglage confirmé + un seul à l'épreuve) est reprise sans rien perdre :
    le confirmé reste affiché tant qu'un autre ne l'a pas battu, celui qui était à l'épreuve garde son entrée,
    et les dernières retouches entrent à leur tour (elles n'ont encore vu aucun tirage de plus)."""
    E = R.setdefault("epreuve", {}); E.setdefault("verdicts", [])
    maintenant = time.strftime("%d/%m %H:%M")
    if "participants" not in E:
        L = E["participants"] = []

        def entrer(q, date, cle, origine):
            if q and cle and all(_sig(x["reglages"]) != _sig(_propre(q)) for x in L): L.append(_nouveau(q, date, cle, origine))
        ref, cand = E.pop("reference", None) or {}, E.pop("candidat", None) or {}
        entrer(ref.get("reglages"), ref.get("date", "?"), ref.get("cle"), "réglage confirmé de l'ancienne épreuve")
        entrer(cand.get("reglages"), cand.get("date", "?"), cand.get("cle"), "il était à l'épreuve")
        entrer(R.get("meilleur"), maintenant, c[-1] if c else None, "mes dernières retouches")
        E["affiche"] = _sig(L[0]["reglages"]) if L else None
        E["version"] = E.get("version", 0) + 1
    L = E["participants"]
    if not any(_sig(x["reglages"]) == E.get("affiche") for x in L):     # le réglage affiché est toujours à l'épreuve lui aussi
        if not L and c: L.append(_nouveau(R.get("meilleur") or P, maintenant, c[-1], "réglage affiché"))
        E["affiche"] = _sig(L[0]["reglages"]) if L else None
        E["version"] = E.get("version", 0) + 1
    return E


def _duel(x, y):
    """Points de x et de y sur les mêmes vrais tirages : ceux sortis après leurs deux entrées."""
    communs = [k for k in x.get("points", {}) if k in y.get("points", {})]
    return sum(x["points"][k] for k in communs), sum(y["points"][k] for k in communs), len(communs)


def _verdict(R, E, x, a, px, pa, n, verdict, texte):
    maintenant = time.strftime("%d/%m %H:%M")
    E["verdicts"] = (E.get("verdicts", []) + [{"date": maintenant, "reglage_du": x["date"], "affiche_du": a["date"], "tirages": n,
                                               "points": px, "points_affiche": pa, "verdict": verdict, "mesure": MESURE}])[-30:]
    R["journal"] = (R.get("journal", []) + [f"{maintenant} {texte}"])[-40:]
    ANNONCES.append(texte)


def epreuve(R, m, evals=None):
    """Plusieurs réglages à l'épreuve des vrais tirages en même temps (EPREUVE_MAX au plus, celui affiché compris).
    À chaque nouveau tirage, chacun est noté sur les vrais tirages sortis APRÈS son entrée (qu'il n'avait jamais vus),
    tous avec la même mémoire. Le site montre toujours celui qui a fait le plus de points : deux réglages se comparent
    sur les mêmes vrais tirages, et le réglage affiché est celui qui a fait plus de points que le plus d'autres
    (à égalité, celui affiché reste). Celui qui n'a pas battu le réglage affiché en EPREUVE_TIRAGES vrais tirages est
    abandonné pour de bon : sa place se libère. Seulement sur le Mac.
    evals : {signature: calcul déjà fait dans ce passage}. Rend tous les calculs faits, pour ne pas les refaire."""
    global P
    evals = dict(evals or {})
    c = m.get("pts_cles") or []
    if not c: return evals
    E = _reprendre_epreuve(R, c)
    fen = _fenetre(m)
    if E.get("fenetre") == fen and E.get("mesure") == MESURE: return evals    # pas de nouveau tirage depuis son dernier passage
    rang = _rangs(); L = E["participants"]
    for x in L:
        s = _sig(x["reglages"])
        if s not in evals: evals[s] = _avec(x["reglages"])
        x["points"] = _apres(evals[s], x["cle"], rang)
    a = next(x for x in L if _sig(x["reglages"]) == E["affiche"])
    gagne = {id(x): 0 for x in L}; marge = {id(x): 0 for x in L}
    for i, x in enumerate(L):
        for y in L[i + 1:]:
            px, py, n = _duel(x, y)
            if not n: continue
            if px > py: gagne[id(x)] += 1
            elif py > px: gagne[id(y)] += 1
            marge[id(x)] += px - py; marge[id(y)] += py - px
    b = max(L, key=lambda x: (gagne[id(x)], x is a, marge[id(x)]))
    if b is not a:
        pb, pa, n = _duel(b, a)
        texte = (f"le réglage du {b['date']} est affiché à la place de celui du {a['date']} : "
                 + (f"{pb} numéros à leur place contre {pa} sur les mêmes {_tirages_apres(n)}" if n else
                    f"il a mis plus de numéros à leur place que {gagne[id(b)]} autre{'s' if gagne[id(b)] > 1 else ''} réglage{'s' if gagne[id(b)] > 1 else ''} sur les mêmes vrais tirages"))
        _verdict(R, E, b, a, pb, pa, n, "affiché", texte); a = b
    E["affiche"] = _sig(a["reglages"])
    for x in list(L):
        if x is a: continue
        px, pa, n = _duel(x, a)
        if n >= EPREUVE_TIRAGES and px <= pa:
            L.remove(x); R["rejetes"] = (R.get("rejetes", []) + [_sig(x["reglages"])])[-300:]
            _verdict(R, E, x, a, px, pa, n, "abandonné",
                     f"réglage du {x['date']} abandonné pour de bon : {px} numéros à leur place contre {pa} pour celui affiché sur les mêmes {_tirages_apres(n)}")
    R["meilleur"] = _propre(a["reglages"]); P = _propre(a["reglages"])
    E["fenetre"] = fen; E["mesure"] = MESURE; E["version"] = E.get("version", 0) + 1
    return evals


def resume_epreuve(R):
    """Pour la page : les réglages à l'épreuve des vrais tirages, sans leurs réglages bruts."""
    E = R.get("epreuve") or {}; L = E.get("participants") or []
    a = next((x for x in L if _sig(_propre(x["reglages"])) == E.get("affiche")), None)
    out = []
    for x in L:
        pts = x.get("points") or {}
        d = {"date": x.get("date", "?"), "origine": x.get("origine", ""), "affiche": x is a, "tirages": len(pts), "points": sum(pts.values())}
        if a is not None and x is not a:
            px, pa, n = _duel(x, a); d["contre"] = {"tirages": n, "points": px, "points_affiche": pa}
        out.append(d)
    rech = R.get("recherche") or {}
    return {"participants": out, "verdicts": E.get("verdicts", [])[-6:], "n": EPREUVE_TIRAGES, "max": EPREUVE_MAX, "mesure": E.get("mesure"),
            "anciens": len(R.get("archive", [])), "abandonnes": len(R.get("rejetes", [])),
            "recherche": {"points": rech.get("points"), "note": rech.get("note")} if rech else None}


def ameliorer(essais=20, inventions=10):
    """Il s'améliore tout seul, en raisonnant :
      1. il invente quelques idées nouvelles et mesure TOUTES les idées sur toute sa mémoire ;
      2. pour chaque position, il choisit les meilleures sur une moitié des tirages et ne les croit
         que d'après l'autre moitié (voir plan_idees) ;
      3. il essaie d'autres réglages (ses anciens d'abord) : chaque essai se règle sur les 25 plus anciens de ses
         50 tirages (il n'est gardé pour la suite que s'il y gagne des points) et se note sur les 25 plus récents,
         qu'il n'a jamais vus ; le réglage affiché ne change jamais pendant les essais ;
      4. sur le Mac, le réglage d'essai qui a une meilleure note que celui affiché passe l'épreuve des vrais tirages,
         avec d'autres en même temps, et le site montre toujours celui qui a fait le plus de points sur les vrais
         tirages sortis après lui (voir epreuve). Sur GitHub, il cherche seulement : il ne touche ni au réglage
         affiché ni à l'épreuve.
    Son registre ne vaut que pour ses 50 tirages du moment : à chaque nouveau tirage, tout peut être réessayé.
    Quand tous les petits changements ont déjà été essayés, il en fait 2 ou 3 à la fois au lieu de rien faire.
    Nos tests (niches, EXPLORER, LOTERIE, TEST TRUC, SURVIE…) ne sont jamais écartés : chacun garde
    le poids que son expérience lui donne."""
    import random
    from . import idees
    global P
    ANNONCES.clear()
    R = C.charger(REGLAGES, {"meilleur": dict(DEPART), "essais": 0, "journal": []})
    R.setdefault("journal", [])
    rng = random.Random()
    mesurees = C.charger(RANGS, {})          # lu une seule fois (46 Mo) : relu pour chaque idée, il perdait près de 2 h par passage
    if not any(n not in mesurees for n in idees.IDEES):      # réserve finie : il invente
        adoptees = [nom for p in C.POS for nom, t, n in (C.charger(MODELE, {}) or {}).get("plan_final", {}).get(p, [])[:6]]
        for _ in range(inventions): idees.inventer(rng, adoptees)
    maj_rangs(); _PLAN.clear()
    maintenant = lambda: time.strftime("%d/%m %H:%M")
    mac = C.LIEU == "M"
    aff = _propre(R.get("meilleur") or DEPART); P = dict(aff)          # le réglage affiché
    evals = {_sig(aff): _avec(aff)}
    if "archive" not in R: _archive_depart(R)
    _archiver(R, aff, maintenant(), "actuel")
    if mac:                     # l'épreuve des vrais tirages : elle peut changer le réglage affiché
        evals = epreuve(R, evals[_sig(aff)], evals)
        aff = _propre(R["meilleur"]); P = dict(aff)
        if _sig(aff) not in evals: evals[_sig(aff)] = _avec(aff)
    ma = evals[_sig(aff)]; note_aff = _points(ma)
    if mac: R["points"] = note_aff[0]
    R["mesure"] = MESURE
    fen = _fenetre(ma)
    rejetes = set(R.get("rejetes", []))
    # ses essais partent de son dernier réglage d'essai (au début : du réglage affiché)
    rech = R.get("recherche") or {}
    cur = _propre(rech.get("reglages") or aff)
    if _sig(cur) in rejetes: cur = dict(aff)
    if _sig(cur) not in evals: evals[_sig(cur)] = _avec(cur)
    base = _points(evals[_sig(cur)])
    R["recherche"] = {"reglages": cur, "fenetre": fen, "points": base[1], "note": base[2],
                      "date": rech.get("date") if rech.get("reglages") and _sig(_propre(rech["reglages"])) == _sig(cur) else maintenant()}
    reg = {k: v for k, v in R.get("registre", {}).items() if k.startswith(fen + "|") and "note" in v and v.get("mesure") == MESURE}
    # les essais des anciennes fenêtres ne comptent plus, ni ceux jugés à une ancienne façon : ils sont refaits
    R["registre"] = reg
    reg.setdefault(f"{fen}|{_sig(cur)}", {"quoi": "point de départ de mes essais", "points": base[1], "note": base[2], "avant": base[1], "garde": True, "mesure": MESURE})
    C.ecrire(REGLAGES, R)

    def essayer(q, quoi):
        """Un essai : réglé sur ses 25 plus anciens tirages (gardé pour la suite seulement s'il y gagne des points),
        noté sur ses 25 plus récents, qu'il n'a jamais vus."""
        nonlocal cur, base
        pts = _points(_avec(q)); _compte(R)
        garde = pts[1] > base[1]
        reg[f"{fen}|{_sig(q)}"] = {"quoi": quoi, "points": pts[1], "note": pts[2], "avant": base[1], "garde": garde, "mesure": MESURE}
        if len(reg) > 3000: [reg.pop(k) for k in list(reg)[:500]]
        if garde:
            R["journal"] = (R["journal"] + [f"{maintenant()} {quoi} : {base[1]} → {pts[1]} numéros à leur place sur mes 25 tirages de réglage "
                                            f"(sur les 25 récents jamais vus : {pts[2]}), je continue avec lui"])[-40:]
            cur, base = _propre(q), pts
            R["recherche"] = {"reglages": cur, "fenetre": fen, "points": pts[1], "note": pts[2], "date": maintenant()}
            _archiver(R, q, maintenant(), quoi)
        C.ecrire(REGLAGES, R)
        return garde
    # les pistes du carnet : chacune est d'abord essayée franchement (2 forces)
    faites = R.setdefault("pistes_essayees_50", [])
    for k_ in ("p2", "p4", "p5", "p6", "p7"):
        if k_ in faites: continue
        for val in ((0.2, 0.5) if k_ == "p7" else (0.5, 1.5)):
            q = dict(cur); q["tranches"] = list(cur.get("tranches", [])); q[k_] = val
            essayer(q, f"piste {k_[1]} du carnet (force {val})")
        faites.append(k_); C.ecrire(REGLAGES, R)
    candidats = R.pop("candidats", [])        # réglages d'anciennes décisions qui avaient mieux réussi sur un vrai tirage
    fin = time.time() + DUREE_ESSAIS_S
    for _ in range(essais):
        if time.time() > fin: break
        if candidats:
            q = dict(cur); q["tranches"] = list(cur.get("tranches", []))
            q.update({k_: v for k_, v in candidats.pop().items() if k_ in DEPART and k_ not in ("ecarte", "idees")})
            if _sig(q) in rejetes: continue
            essayer(q, "réglages d'une ancienne décision qui avait mieux réussi")
            continue
        q = None
        for a in reversed(R.get("archive", [])):      # d'abord ses anciens réglages, une fois par nouveau tirage
            s_ = _sig(_propre(a["reglages"]))
            if s_ in rejetes or f"{fen}|{s_}" in reg: continue
            q, quoi = _propre(a["reglages"]), f"mon ancien réglage du {a['date']}"; break
        if q is None:
            q, quoi = _muter(cur, rng)
            for _saut in range(2):                     # tous les petits changements déjà essayés : 2 ou 3 à la fois
                if f"{fen}|{_sig(q)}" not in reg and _sig(q) not in rejetes: break
                q, en_plus = _muter(q, rng); quoi += " + " + en_plus
        s = _sig(q)
        if f"{fen}|{s}" in reg or s in rejetes: continue
        essayer(q, quoi)
    if mac:    # sa note sur les 25 tirages récents bat celle du réglage affiché : il passe l'épreuve des vrais tirages
        E = R["epreuve"]; L = E["participants"]; s = _sig(cur)
        if s not in {_sig(x["reglages"]) for x in L} and s not in rejetes and base[2] > note_aff[2] and len(L) < EPREUVE_MAX:
            L.append(_nouveau(cur, maintenant(), (ma.get("pts_cles") or ["?"])[-1],
                              f"{base[2]} numéros à leur place sur mes 25 tirages récents jamais vus, contre {note_aff[2]} pour le réglage affiché"))
            E["version"] = E.get("version", 0) + 1
            texte = (f"mon réglage d'essai passe l'épreuve des vrais tirages : {base[2]} numéros à leur place sur mes 25 tirages "
                     f"récents jamais vus, contre {note_aff[2]} pour celui affiché")
            R["journal"] = (R["journal"] + [f"{maintenant()} {texte}"])[-40:]; ANNONCES.append(texte)
    if candidats and mac:           # pas eu le temps de tous les essayer : ce sera au prochain passage
        R["candidats"] = candidats
    P = dict(aff)                   # la séquence se calcule toujours avec le réglage affiché
    C.ecrire(REGLAGES, R)
    apprendre()
    return R


def resume_idees():
    """Pour la page : combien d'idées mesurées, lesquelles sont retenues et avec quelle preuve."""
    from . import idees
    m = C.charger(MODELE, {}) or {}; R = C.charger(RANGS, {})
    ret = []
    for p in C.POS:
        for nom, t, n in m.get("plan_final", {}).get(p, [])[:int(P["k_idees"])]:
            if nom in idees.IDEES and t[0][1] >= PREUVE_MIN and (t[0][0] + 1.0) / (t[0][1] + 10.0) >= SEUIL: ret.append({"pos": p, "texte": idees.IDEES[nom][0], "h": t[0][0], "e": t[0][1]})
    return {"total": len(idees.IDEES) + len(idees.TRANCHES), "mesurees": sum(1 for n in idees.IDEES if n in R),
            "inventees": sum(1 for n in idees.IDEES if n.startswith("invention")), "retenues": ret}


def repenser():
    """Après un entraînement : refait la décision en cours avec le cerveau à jour."""
    r = C.charger(C.RESULTAT, None); D = C.tirages_seuls()
    if r and r.get("entree") and r.get("apres_cle") == C.cle(D[0]):
        n = penser(r["entree"], D); n["mode"] = r.get("mode"); n["details"] = r.get("details", {}); n["complet"] = r.get("complet", False)
        C.ecrire(C.RESULTAT, n)


# ------------------------------------------------------------------ ses notes, datées, qu'il relit à chaque fois
NOTES = C.DONNEES / "notes.json"


def noter(resultat, tirage, date):
    """Note d'un VRAI tirage (gardée à part, elle remplace la note d'entraînement du même tirage)."""
    N = C.charger(NOTES, [])
    N = [n for n in N if n["tirage"] != tirage] + [_note(resultat, tirage, date)]
    C.ecrire(NOTES, N[-200:])


def _note(resultat, tirage, date):
    """Une note par place : TOUT ce qui s'est passé, pas seulement bon ou faux."""
    tests = resultat.get("tests", {}); obs = []
    for i, pos in enumerate(resultat.get("positions", [])):
        x, v = pos["numero"], tirage[i]; p = pos["pos"]
        ch = pos.get("chiffres", []); nums = [x] + list(pos.get("autres", []))
        f = {"exact": int(x == v),
             "ecart": 0 if x == v else (1 if x > v else -1),                     # trop haut / trop bas
             "a1": (x - v) if abs(x - v) == 1 else 0,                            # à 1 près, et dans quel sens
             "tranche": min(x // 10, 4) - min(v // 10, 4),                       # tranches d'écart
             "rang_chiffre": ch.index(v % 10) + 1 if v % 10 in ch else 0,        # le bon chiffre était mon 1er, 2e, 3e, 4e ?
             "rang_numero": nums.index(v) + 1 if v in nums else 0,               # le bon numéro était mon 1er, 2e… choix ?
             "decale": (tirage.index(x) - i) if i < 5 and x in tirage[:5] and x != v else 0,
             "chiffre_ailleurs": int(i < 5 and x % 10 != v % 10 and x % 10 in [y % 10 for y in tirage[:5]]),
             "recopie": int(v in resultat.get("apres", [])[:5] if i < 5 else v in resultat.get("apres", [])[5:]),
             "avis": [s for s, d in tests.items() if (d.get(p) or [None])[0] == v % 10]}   # qui mettait le bon chiffre 1er
        obs.append({"pos": p, "propose": x, "sorti": v, "faits": f})
    s = resultat.get("sequence", [0] * 7)
    tout = {"somme": (sum(s[:5]) > sum(tirage[:5])) - (sum(s[:5]) < sum(tirage[:5])), "pairs": sum(y % 2 == 0 for y in s[:5]) - sum(y % 2 == 0 for y in tirage[:5]),
            "bons": len(set(s[:5]) & set(tirage[:5])), "etoiles": len(set(s[5:]) & set(tirage[5:]))}
    return {"date": date, "tirage": tirage, "obs": obs, "tout": tout}


def _dire(k, v):
    if k == "exact": return "j'ai eu le numéro exact"
    if k == "ecart": return "j'étais trop haut" if v > 0 else "j'étais trop bas"
    if k == "a1": return "j'étais 1 trop haut" if v > 0 else "j'étais 1 trop bas"
    if k == "tranche": return f"j'étais {abs(v)} tranche(s) {'trop haut' if v > 0 else 'trop bas'}"
    if k == "rang_chiffre": return f"le bon chiffre était mon {v}{'er' if v == 1 else 'e'} chiffre"
    if k == "rang_numero": return f"le bon numéro était mon {v}{'er' if v == 1 else 'e'} choix"
    if k == "decale": return f"mon numéro est sorti {abs(v)} place(s) {'plus loin' if v > 0 else 'plus tôt'}"
    if k == "chiffre_ailleurs": return "mon chiffre est sorti à une autre place"
    if k == "recopie": return "le numéro sorti venait du tirage d'avant"
    if k == "somme": return "ma somme était trop haute" if v > 0 else "ma somme était trop basse"
    if k == "pairs": return f"j'avais {abs(v)} numéro(s) pair(s) {'en trop' if v > 0 else 'en moins'}"
    return f"{k} = {v}"


def relire():
    """Il relit TOUTES ses notes et cherche tout ce qui se répète, sur tous les faits notés :
    la même chose à la même place au moins 3 fois sur les 4 derniers tirages (ou sur le tirage entier)."""
    # toutes ses notes : celles de l'entraînement (tirages rejoués) et celles des vrais tirages, dans l'ordre des dates
    vraies = {tuple(n["tirage"]): n for n in C.charger(NOTES, [])}
    N = [vraies.pop(tuple(n["tirage"]), n) for n in C.charger(C.DONNEES / "notes_entrainement.json", [])] + list(vraies.values())
    out = []

    def bilan_regle(i, k, v):
        """Avant de suivre une répétition, il vérifie sur toutes ses notes ce que ça aurait donné A CETTE PLACE :
        chaque fois qu'elle se voyait sur 4 tirages, est-ce qu'elle a continué au tirage d'après (gagne) ou
        est-ce que c'était l'inverse (perd) ? Il retire la règle seulement là où elle fait perdre."""
        F = [n["obs"][i]["faits"] for n in N if len(n.get("obs", [])) > i and "faits" in n["obs"][i]]
        a = lambda f: (v in f.get("avis", [])) if k == "avis" else f.get(k) == v
        g = pe = 0
        for t in range(4, len(F)):
            if sum(a(f) for f in F[t - 4:t]) < 3: continue
            if a(F[t]): g += 1
            elif k in ("ecart", "tranche", "a1") and F[t].get(k, 0) * v < 0: pe += 1      # c'était l'inverse : la correction aurait fait pire
            elif k in ("avis", "rang_chiffre", "rang_numero", "decale"): pe += 1
        return g, pe

    for i, p in enumerate(C.POS):
        der = [(n["date"], n["obs"][i]["faits"]) for n in N if len(n.get("obs", [])) > i and "faits" in n["obs"][i]][-4:]
        cles = {(k, v) for _, f in der for k, v in f.items() if k != "avis" and v not in (0, None)} | {("avis", s) for _, f in der for s in f.get("avis", [])}
        for k, v in cles:
            fois = [d for d, f in der if (v in f.get("avis", []) if k == "avis" else f.get(k) == v)]
            if len(fois) < 3 or (k == "rang_chiffre" and v == 1) or (k == "rang_numero" and v == 1) or k == "exact": continue
            quoi = f"{_nom(v)} mettait le bon chiffre en 1er" if k == "avis" else _dire(k, v)
            g, pe = bilan_regle(i, k, v); garde = g >= pe
            suite = (f"Dans mes notes, suivre ça à cette place m'aurait fait gagner {g} fois et perdre {pe} fois : " + ("j'en tiens compte." if garde else "je le retire ici, seulement à cette place.")) if g + pe else "c'est la première fois : j'en tiens compte, à vérifier."
            out.append({"pos": p, "fait": k if garde else "retire", "valeur": v, "fois": len(fois), "dates": fois, "gagne": g, "perd": pe,
                        "texte": f"En {p}, {quoi} les {', '.join(fois)}. {suite}"})
    der = [(n["date"], n.get("tout", {})) for n in N][-4:]
    for k, v in {(k, v) for _, f in der for k, v in f.items() if k in ("somme", "pairs") and v}:
        fois = [d for d, f in der if f.get(k) == v]
        if len(fois) >= 3: out.append({"pos": None, "fait": k, "valeur": v, "fois": len(fois), "dates": fois, "texte": f"Sur le tirage entier, {_dire(k, v)} les {', '.join(fois)} : j'en tiens compte."})
    C.ecrire(C.DONNEES / "conclusions.json", out)
    return out


def appliquer_conclusions(seq, PU, PN, aff):
    """Corrige sa séquence d'après TOUT ce qu'il a conclu en relisant ses notes. Une correction par place,
    la plus précise d'abord, et seulement si les numéros restent rangés."""
    seq = list(seq); faits = []; K = C.charger(C.DONNEES / "conclusions.json", [])
    ordre = ["rang_numero", "avis", "rang_chiffre", "a1", "tranche", "ecart", "decale"]
    def pose(i, n, pourquoi):
        nonlocal seq
        if n is None or n == seq[i] or n not in C.DOMAINES[i]: return False
        a = seq[:i] + [n] + seq[i + 1:]
        if i < 5 and (a[:5] != sorted(a[:5]) or len(set(a[:5])) < 5): return False
        if i >= 5 and a[5] >= a[6]: return False
        faits.append(f"{C.POS[i]} : {seq[i]} → {n} ({pourquoi})"); seq = a; return True
    meilleur = lambda i, cond: max((x for x in C.DOMAINES[i] if cond(x)), key=lambda x: PN[i][x], default=None)
    for i, p in enumerate(C.POS):
        on = sorted(PN[i], key=lambda x: -PN[i][x]); ou = sorted(PU[i], key=lambda u: -PU[i][u])
        for k in sorted((k for k in K if k["pos"] == p and k["fait"] in ordre), key=lambda k: ordre.index(k["fait"])):
            f, v = k["fait"], k["valeur"]; t = _dire(f, v) if f != "avis" else f"{_nom(v)} avait raison"
            if f == "rang_numero" and v <= len(on): fait = pose(i, on[v - 1], t)
            elif f == "avis": d = (aff.get(v, {}).get(p) or [None])[0]; fait = d is not None and pose(i, meilleur(i, lambda x: x % 10 == d), t)
            elif f == "rang_chiffre" and v <= 4: fait = pose(i, meilleur(i, lambda x: x % 10 == ou[v - 1]), t)
            elif f == "a1": fait = pose(i, seq[i] - v, t)
            elif f == "tranche": fait = pose(i, meilleur(i, lambda x: min(x // 10, 4) == min(seq[i] // 10, 4) - v), t)
            elif f == "ecart": fait = pose(i, meilleur(i, lambda x: (x < seq[i]) if v > 0 else (x > seq[i])), t)
            elif f == "decale" and i < 5 and 0 <= i + v < 5:
                a = seq[:5]; a[i + v] = seq[i]; a = sorted(set(a)); fait = len(a) == 5
                if fait: faits.append(f"{p} : le {seq[i]} change de place ({t})"); seq = a + seq[5:]
            else: fait = False
            if fait: break
    for k in K:                                   # sur le tirage entier : somme trop haute ou trop basse
        if k["fait"] == "somme":
            i = 4 if k["valeur"] > 0 else 0
            if any(x.startswith(C.POS[i] + " :") for x in faits): continue      # cette place est déjà corrigée
            pose(i, meilleur(i, lambda x: (x < seq[i]) if k["valeur"] > 0 else (x > seq[i])), _dire("somme", k["valeur"]))
    return seq, faits


# ------------------------------------------------------------------ quand le tirage sort
def retenir(resultat, tirage):
    """Ajoute le tirage sorti à la mémoire, écrit le bilan (erreurs, qui avait raison), réapprend."""
    e = dict(resultat["entree"]); e["tirage"] = tirage
    exp = C.charger(EXPERIENCE, {})
    anc = exp.get(e["apres"], {})
    for s, d in anc.get("signaux", {}).items(): e["signaux"].setdefault(s, d)
    if not e.get("niches") and anc.get("niches"): e["niches"] = anc["niches"]
    exp[e["apres"]] = e; C.ecrire(EXPERIENCE, exp)
    lignes = []
    from . import loterie as _L                 # ce que LOTERIE a donné sur TOUTES ses anciennes séries, pas seulement celle-ci
    D_ = C.tirages_seuls(); ST = _L.rang_stats(D_); cl_ = [C.cle(t) for t in D_]
    NS = sum(1 for s_ in _L.series() + _L.passees() if s_["apres_cle"] in cl_ and cl_.index(s_["apres_cle"]) > 0)
    for i, pos in enumerate(resultat.get("positions", [])):
        p = pos["pos"]; v = tirage[i]
        if pos["numero"] == v: verdict = "numéro exact"
        elif pos["numero"] % 10 == v % 10: verdict = "bon chiffre, mauvais numéro"
        elif v % 10 in pos["chiffres"]: verdict = "le bon chiffre était dans mon top 4"
        else: verdict = "raté"
        raison = [s for s, d in resultat.get("tests", {}).items() if v % 10 in (d.get(p) or [])[:2]]
        lg = resultat.get("entree", {}).get("lot_grand") or {}
        if str(v) in lg.get("exact", {}).get(p, {}) or (i < 5 and str(v) in lg.get("libre", {})):
            k_ = "exact" if str(v) in lg.get("exact", {}).get(p, {}) else "libre"
            raison.append(f"la série LOTERIE (elle avait le numéro entier ; sur ses {NS} anciennes séries, ses numéros {'à place fixe' if k_ == 'exact' else 'sans place'} "
                          f"sont sortis {sum(b[0] for b in ST[k_])} fois sur {sum(b[1] for b in ST[k_])} : c'est tout ça qui décide combien je l'écoute)")
        tort = [s for s, d in resultat.get("tests", {}).items() if (d.get(p) or [None])[0] == pos["numero"] % 10 and pos["numero"] % 10 != v % 10]
        if verdict != "numéro exact":
            det = []
            if abs(pos["numero"] - v) == 1: det.append("à 1 près")
            if i < 5 and pos["numero"] in tirage[:5]: det.append(f"mon {pos['numero']} est sorti en {C.POS[tirage.index(pos['numero'])]}")
            if v in (pos.get("top4") or [pos["numero"]] + list(pos.get("autres", []))[:3]): det.append(f"le {v} était dans mon top 4")
            ou = [C.POS[j] for j, q in enumerate(resultat.get("positions", [])) if j != i and j < 5 and i < 5 and q["numero"] == v]
            if ou: det.append(f"j'avais mis le {v} en {ou[0]}")
            if det: verdict += " (" + ", ".join(det) + ")"
        lignes.append({"pos": p, "propose": pos["numero"], "sorti": v, "verdict": verdict,
                       "avaient_raison": raison, "m_ont_trompe": tort})
    seqs = [resultat["sequence"]] + resultat.get("autres", [])
    b = {"tirage": tirage, "apres": resultat["apres"], "positions": lignes,
         "sequences": [{"sequence": s, "numeros": len(set(s[:5]) & set(tirage[:5])), "etoiles": len(set(s[5:]) & set(tirage[5:]))} for s in seqs]}
    # il juge toutes ses décisions passées pour ce tirage, pas seulement la dernière
    L = C.charger(C.DONNEES / "decisions" / (C.cle(resultat["apres"]) + ".json"), [])
    note = lambda s: len(set(s[:5]) & set(tirage[:5])) + len(set(s[5:]) & set(tirage[5:])) + sum(s[i] == tirage[i] for i in range(7))
    juge = sorted(({"date": d["date"], "sequence": d["sequences"][0], "bons": len(set(d["sequences"][0][:5]) & set(tirage[:5])) + len(set(d["sequences"][0][5:]) & set(tirage[5:])),
                    "bonne_place": [C.POS[i] for i in range(7) if d["sequences"][0][i] == tirage[i]], "note": max(note(s) for s in d["sequences"]), "reglages": d["reglages"]} for d in L),
                  key=lambda x: -x["note"])
    b["decisions"] = [{k: v for k, v in j.items() if k != "reglages"} for j in juge[:8]]
    # les bons numéros à la bonne place qu'il avait trouvés à un moment, puis retirés : il retient comment il les avait eus
    M = C.charger(C.DONNEES / "bons_choix.json", {"par": {}, "retires": 0, "gardes": 0, "liste": []}); vus = set()
    for d in L:
        for i, p in enumerate(C.POS):
            if d["sequences"][0][i] != tirage[i] or (p, tirage[i]) in vus: continue
            vus.add((p, tirage[i])); garde = resultat["sequence"][i] == tirage[i]
            M["gardes" if garde else "retires"] += 1
            for s in (d.get("pour") or [[]] * 7)[i]: M["par"].setdefault(p, {}); M["par"][p][s] = M["par"][p].get(s, 0) + 1
            M["liste"] = (M["liste"] + [f"{p} = {tirage[i]} trouvé le {d['date']}" + ("" if garde else ", puis retiré") + (" ; avis pour : " + ", ".join((d.get('pour') or [[]] * 7)[i][:5]) if d.get("pour") else "")])[-30:]
    # et l'inverse : pour chaque mauvais choix, quels avis l'avaient poussé (une fois par tirage et par place)
    M.setdefault("contre", {}); faux = set()
    for d in L:
        for i, p in enumerate(C.POS):
            if d["sequences"][0][i] % 10 == tirage[i] % 10: continue
            for s in (d.get("pour") or [[]] * 7)[i]:
                if (p, s) in faux: continue
                faux.add((p, s)); M["contre"].setdefault(p, {}); M["contre"][p][s] = M["contre"][p].get(s, 0) + 1
    C.ecrire(C.DONNEES / "bons_choix.json", M)
    b["bons_choix"] = [x for x in M["liste"] if any(f"{p} = {tirage[i]} " in x for i, p in enumerate(C.POS))]
    if juge and juge[0]["note"] > max(note(s) for s in [resultat["sequence"]] + resultat.get("autres", [])):
        R = C.charger(REGLAGES, {}); R.setdefault("candidats", []).append(juge[0]["reglages"]); R["candidats"] = R["candidats"][-5:]; C.ecrire(REGLAGES, R)
        b["lecon"] = f"Ma décision du {juge[0]['date']} était meilleure que la dernière : je réessaie ses réglages."
    try:
        dates = {C.cle(t): d for d, t in C.lire_tirages()[:10]}
        resultat.setdefault('apres', []); noter(resultat, tirage, dates.get(C.cle(tirage), time.strftime("%d-%m-%Y"))); b["conclusions"] = [k["texte"] for k in relire()]
    except Exception as ex: b["conclusions"] = [f"relecture impossible : {ex}"]
    C.ecrire(BILAN, b); _VECU.clear()
    apprendre()
    return b


if __name__ == "__main__":
    if sys.argv[1] == "entrainer":
        entrainer(int(sys.argv[2]) if len(sys.argv) > 2 else 60, int(sys.argv[3]) if len(sys.argv) > 3 else 3)
    elif sys.argv[1] == "apprendre":
        m = apprendre(); print(m["entrees"], m["bulletin"]); print("\n".join(m["lecons"]))
