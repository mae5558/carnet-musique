"""Enchaînement complet : télécharger → le cerveau retient le tirage sorti (bilan, erreurs) →
TEST TRUC → LOTERIE → niches → EXPLORER → SURVIE → le cerveau décide.
Le résultat est réécrit après chaque étape : la page se remplit au fur et à mesure."""
import sys, time, threading, traceback
from . import config as C

sys.path.insert(0, str(C.DOWNLOADS))

ETAPES = ["Téléchargement", "Bilan du tirage sorti", "Tests rapides", "LOTERIE", "TEST TRUC",
          "Niches non carrées", "SURVIE", "Décision du cerveau"]
_verrou = threading.Lock()


def etat():
    return C.charger(C.ETAT, {"en_cours": False, "etapes": {}, "journal": []})


def _maj(**kw):
    e = etat(); e.update(kw); C.ecrire(C.ETAT, e)


def _etape(nom, statut):
    e = etat(); e.setdefault("etapes", {})[nom] = statut; e["etape"] = nom; C.ecrire(C.ETAT, e)


def journal(msg):
    e = etat(); e.setdefault("journal", []).append(time.strftime("%H:%M ") + str(msg)); e["journal"] = e["journal"][-40:]
    C.ecrire(C.ETAT, e)


def lancer(mode="complet"):
    if not _verrou.acquire(blocking=False):
        return False
    _maj(en_cours=True, mode=mode, debut=time.time(), fin=None, erreur=None, etapes={n: "à faire" for n in ETAPES}, journal=[])
    threading.Thread(target=_run, args=(mode,), daemon=True).start()
    return True


def _run(mode):
    try:
        _pipeline(mode)
        _maj(en_cours=False, fin=time.time(), etape="fini")
    except Exception as ex:
        _maj(en_cours=False, fin=time.time(), erreur=f"{ex}\n{traceback.format_exc()[-800:]}")
        journal(f"ERREUR : {ex}")
    finally:
        _verrou.release()


def truc_seul():
    """Refait seulement le TEST TRUC pour le tirage en cours, puis la décision."""
    from . import telecharger, truc, cerveau
    D = C.tirages_seuls(); cle = C.cle(D[0]); cles = [C.cle(t) for t in D]
    e = truc.etat() or truc.initialiser(journal)
    if e["apres"] != cle:
        sorti = D[cles.index(e["apres"]) - 1] if e["apres"] in cles and cles.index(e["apres"]) >= 1 else None
        if sorti and C.cle(sorti) not in e["evalues"]: truc.evaluer(e, sorti, journal)
        e = truc.preparer(e, cle, telecharger.extra_pour_backtests(D), C.MODES["complet"]["truc_tailles_max"], journal)
    s = truc.source(e)
    r = C.charger(C.RESULTAT, None)
    if r and r.get("entree") and r.get("apres_cle") == cle:
        r["entree"]["signaux"]["TEST TRUC"] = {p: _ordre(s[p]["comptes"]) if s.get(p) else [] for p in C.POS}
        r.setdefault("details", {})["truc"] = {p: (s[p]["meilleure"] if s.get(p) else None) for p in C.POS}
        C.ecrire(C.RESULTAT, r); cerveau.repenser()
    return s


def _ordre(comptes):
    return [int(u) for u, _ in sorted(comptes.items(), key=lambda x: (-x[1], int(x[0])))]


def _pipeline(mode):
    from . import telecharger, loterie, niches, truc, cerveau
    reg = C.MODES[mode]

    _etape("Téléchargement", "en cours")
    tirages, _ = telecharger.mettre_a_jour(journal)
    D = [t for _, t in tirages]; cle = C.cle(D[0]); cles = [C.cle(t) for t in D]
    _etape("Téléchargement", "fini")

    # ---- le cerveau retient le tirage sorti
    _etape("Bilan du tirage sorti", "en cours")
    prec = C.charger(C.RESULTAT, None)
    if prec and prec.get("entree") and prec.get("apres_cle") != cle and prec["apres_cle"] in cles:
        idx = cles.index(prec["apres_cle"])
        if idx > 0:
            b = cerveau.retenir(prec, D[idx - 1])
            journal(f"bilan sur {C.texte(D[idx - 1])} : meilleure séquence {max(s['numeros'] + s['etoiles'] for s in b['sequences'])} bon(s)")
    loterie.bilan_series(D)
    _etape("Bilan du tirage sorti", "fini")

    entree = None; details = {}

    def decider():
        r = cerveau.penser(entree, D)
        r["mode"] = mode; r["details"] = details
        C.ecrire(C.RESULTAT, r)

    # ---- tests rapides (les mêmes que ceux rejoués sur le passé)
    _etape("Tests rapides", "en cours")
    entree = cerveau.entree_rapide(D, C.RUNS / "courant", explorer_runs=reg["explorer"], journal=journal)
    _etape("Tests rapides", "fini"); decider()

    # ---- LOTERIE : la série du tirage (numéros exacts)
    _etape("LOTERIE", "en cours")
    lo = loterie.calculer(D, journal=journal)
    for p in C.POS:
        for k, e in lo["exact"][p].items():
            a = entree["lot_exact"].setdefault(p, {}).get(k, [0, 0]); entree["lot_exact"][p][k] = [max(a[0], e["n_max"]), max(a[1], e["methodes"])]
    for k, e in lo["libre"].items():
        a = entree["lot_libre"].get(k, [0, 0]); entree["lot_libre"][k] = [max(a[0], e["n_max"]), max(a[1], e["methodes"])]
    details["serie"] = lo.get("serie")
    entree["lot_grand"] = {"exact": lo["exact"], "libre": lo["libre"]}
    _etape("LOTERIE", "fini"); decider()

    if mode == "leger":      # en ligne : pas les tests très longs (TEST TRUC, niches non carrées, SURVIE)
        _etape("Décision du cerveau", "en cours"); decider(); _etape("Décision du cerveau", "fini")
        journal("fini (version légère)"); return

    # ---- TEST TRUC
    _etape("TEST TRUC", "en cours")
    try:
        e = truc.etat() or truc.initialiser(journal)
        if e["apres"] != cle:
            sorti = D[cles.index(e["apres"]) - 1] if e["apres"] in cles and cles.index(e["apres"]) >= 1 else None
            if sorti and C.cle(sorti) not in e["evalues"]:      # jamais deux fois le même tirage
                bons, rates = truc.evaluer(e, sorti, journal)
                details["truc_bons"] = bons[:40]; details["truc_retirees"] = len(rates)
            e = truc.preparer(e, cle, telecharger.extra_pour_backtests(D), reg["truc_tailles_max"], journal)
        s = truc.source(e)
        entree["signaux"]["TEST TRUC"] = {p: _ordre(s[p]["comptes"]) if s.get(p) else [] for p in C.POS}
        details["truc"] = {p: (s[p]["meilleure"] if s.get(p) else None) for p in C.POS}
        _etape("TEST TRUC", "fini")
    except Exception as ex:
        journal(f"TEST TRUC : {ex}"); _etape("TEST TRUC", "erreur")
    decider()

    # ---- niches non carrées (3/3 par position)
    _etape("Niches non carrées", "en cours")
    modes = ["bas", "haut", "coin"] if mode == "rapide" else ["bas", "haut", "gauche", "droite", "coin", "hautbas", "gauchedroite", "2bas"]
    v = niches.resumer_variantes(niches.variantes([tuple(t) for t in D], modes, reg["nc_cibles"], journal=journal))
    entree["signaux"]["Niches non carrées"] = {p: _ordre(v["non_carrees_3sur3"]["comptes"][p]) for p in C.POS}
    _etape("Niches non carrées", "fini"); decider()

    # ---- SURVIE
    _etape("SURVIE", "en cours")
    sv = niches.survie_tests(reg["survie"], journal)
    entree["signaux"]["SURVIE"] = {p: _ordre(sv["presence"][p]) for p in C.POS}
    _etape("SURVIE", "fini")

    _etape("Décision du cerveau", "en cours"); decider()
    r = C.charger(C.RESULTAT, {}); r["complet"] = True; C.ecrire(C.RESULTAT, r)
    _etape("Décision du cerveau", "fini")
    journal("tout est fini")
