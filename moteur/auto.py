"""À CHAQUE NOUVEAU TIRAGE, tout seul : il note ses erreurs, les retient, puis refait tous les tests
pour le tirage suivant (sur le Mac : tous ; en ligne : les tests rapides et LOTERIE).

Le cerveau travaille tout seul (lancé par le Mac toutes les heures, sans rien demander).
À chaque passage, après avoir vérifié s'il y a un nouveau tirage :
 1. il rejoue 6 tirages passés de plus (jusqu'à 300), chacun avec seulement les tirages d'avant ;
 2. il pioche 120 idées ou réglages dans sa réserve sur toute sa mémoire et garde ceux qui font plus de points ;
 3. il refait sa décision pour le prochain tirage avec ce qu'il vient d'apprendre.
Il ne fait rien si un calcul est déjà en cours."""
import os, shutil, subprocess, sys, time, traceback
from . import config as C

JOURNAL = C.DONNEES / "auto.log"
MAX_PASSE = 300
PLANTAGE = ("ERREUR", "impossible", "me refuse")     # mêmes signes que la barre rouge du site (tirages.py)
DISQUE_MIN_MO = 500                                  # en dessous, il risque de planter (disque plein en novembre)
DISQUE_ARRET_MO = 200                                # en dessous, il ne travaille pas ce passage : écrire idees_rangs.json (65 Mo)
#                                                      ou envoyer sa mémoire (23 Mo) le ferait planter (19/12/2026 : 81 Mo à 01 h 13, 47 Mo à 16 h 13)
NOTIFICATION = C.DONNEES / "notification.json"
_prevenu = False


def prevenir(titre, texte):
    """Notification du Mac, même quand le site est fermé. Au plus une par passage,
    et pas deux fois le même genre d'alerte en 6 h (sinon il sonnerait toutes les heures)."""
    global _prevenu
    if C.LIEU != "M" or _prevenu: return False
    try:
        d = C.charger(NOTIFICATION, {})
        if d.get("titre") == titre and time.time() - d.get("t", 0) < 6 * 3600: return False
    except Exception: pass
    _prevenu = True
    s = lambda x: str(x).replace("\\", "\\\\").replace('"', '\\"')[:230]
    try:
        r = subprocess.run(["osascript", "-e", f'display notification "{s(texte)}" with title "{s(titre)}" sound name "Basso"'],
                           capture_output=True, timeout=30)
        if r.returncode: return False
    except Exception: return False
    try: C.ecrire(NOTIFICATION, {"titre": titre, "texte": texte, "t": time.time()})
    except Exception: pass
    return True


def note(msg):
    m = str(msg).split("\n")[0]
    try:
        with open(JOURNAL, "a") as f:
            f.write(time.strftime("%d/%m %H:%M ") + str(msg) + "\n")
    except OSError: pass        # disque plein : le journal ne doit pas faire planter le passage (la notification part quand même)
    finally:
        if any(s in m for s in PLANTAGE):
            prevenir("Cerveau Tirages : problème", m + (" (disque plein)" if "Errno 28" in m else "") + ". Détails sur le site.")


def libre_mo():
    return shutil.disk_usage(C.RACINE).free // (1024 * 1024)


def preparer_disque():
    """D'abord de la place : son historique jamais compressé avait rempli le disque (plantages des 17, 19 et 23/11).
    Disque presque plein : il compresse tout de suite, même sous le seuil habituel (le 19/12/2026, à 81 Mo libres,
    il ne l'avait pas fait et il a planté). S'il reste presque plein, il prévient Moon par une notification du Mac.
    Rend False s'il reste trop peu de place pour travailler sans planter (le passage est alors sauté)."""
    from . import synchro
    try:
        seuil = 1024 if libre_mo() < DISQUE_MIN_MO else synchro.SEUIL_COMPACTER_KO     # presque plein : dès 1 Mo en vrac
        if synchro.compacter(seuil): note("historique compressé (rien n'est perdu), de la place libérée sur le disque")
    except Exception as ex: note(f"compression de l'historique impossible : {ex}")
    libre = libre_mo()
    if libre < DISQUE_MIN_MO:
        prevenir("Cerveau Tirages : disque presque plein", f"Plus que {libre} Mo libres sur le Mac : je risque de planter. Il faut faire de la place.")
        note(f"disque presque plein : {libre} Mo libres")
    return libre >= DISQUE_ARRET_MO


def rester_eveille():
    """Le Mac se met en veille au bout d'1 minute sans rien faire : un passage restait figé pendant des heures
    (16/12/2026 : de 04 h 25 à 13 h 44 ; 17/12 : de 02 h 05 à 16 h 14). Pendant un passage, il garde le Mac éveillé ;
    caffeinate s'arrête tout seul à la fin du passage (-w : il attend la fin de ce programme)."""
    if C.LIEU != "M": return None
    try:
        return subprocess.Popen(["/usr/bin/caffeinate", "-i", "-w", str(os.getpid())],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as ex:
        note(f"impossible de garder le Mac éveillé : {ex}"); return None


def occupe():
    from . import pipeline, cerveau
    e = pipeline.etat(); k = C.charger(cerveau.ETAT, {})
    recent = lambda t: t and time.time() - t < 6 * 3600
    return (e.get("en_cours") and recent(e.get("debut"))) or (k.get("en_cours") and recent(k.get("debut")))


def main():
    from . import cerveau
    if C.LIEU == "M":          # le Mac protège Téléchargements : on vérifie qu'on a bien le droit d'y lire les programmes
        try: os.listdir(C.BACKTESTS)
        except PermissionError: note("le Mac me refuse le dossier Téléchargements : les tests complets ne pourront pas tourner tout seuls")
        except OSError: pass
    if occupe():
        note("un calcul tourne déjà, je passe"); return
    from . import synchro
    if C.LIEU == "M":
        rester_eveille()
        if not preparer_disque():
            note(f"disque trop plein ({libre_mo()} Mo libres) : je ne travaille pas ce passage, pour ne pas planter au milieu"); return
    try:
        if synchro.recevoir(): note("j'ai repris ce que l'autre machine a appris")
    except Exception as ex: note(f"synchro (recevoir) impossible : {ex}")
    # ---- un nouveau tirage est-il sorti ? Si oui : bilan de ses erreurs + tous les tests, sans rien demander
    try:
        from . import telecharger, pipeline
        tirages, _ = telecharger.mettre_a_jour(lambda m: None)
        cle = C.cle(tirages[0][1]); r = C.charger(C.RESULTAT, None)
        if not r or r.get("apres_cle") != cle:
            mode = "complet" if C.LIEU == "M" else "leger"
            note(f"nouveau tirage {C.texte(tirages[0][1])} : je note mes erreurs et je refais les tests ({mode})")
            pipeline._maj(en_cours=True, mode=mode, debut=time.time(), fin=None, erreur=None,
                          etapes={n: "à faire" for n in pipeline.ETAPES}, journal=[])
            try:
                pipeline._pipeline(mode); pipeline._maj(en_cours=False, fin=time.time(), etape="fini")
                note("tests finis, nouvelle séquence prête")
            except Exception as ex:
                pipeline._maj(en_cours=False, fin=time.time(), erreur=str(ex)); note(f"ERREUR pendant les tests : {ex}")
    except Exception as ex:
        note(f"vérification du tirage impossible : {ex}")
    if C.LIEU == "M":          # le TEST TRUC du tirage en cours manque (il avait planté) : il le refait tout seul
        try:
            from . import truc, pipeline
            et = truc.etat(); r = C.charger(C.RESULTAT, None); cle = C.cle(C.tirages_seuls()[0])
            if et and et.get("apres") != cle and r and r.get("apres_cle") == cle:
                note("je refais le TEST TRUC pour le prochain tirage"); pipeline.truc_seul(); note("TEST TRUC refait")
        except Exception as ex: note(f"TEST TRUC impossible : {ex}")
    D = C.tirages_seuls()
    exp = C.charger(cerveau.EXPERIENCE, {})
    n = min(MAX_PASSE, sum(1 for e in exp.values() if "lot_diz" in e) + 6)
    if any("lot_diz" not in exp.get(C.cle(D[t + 1]), {}) for t in range(n)):
        note(f"je rejoue des tirages plus anciens (jusqu'à {n})")
        cerveau.entrainer(n, 2)
    try:        # il rejoue aussi la grande recherche LOTERIE sur le passé, pour apprendre son vrai poids
        from . import loterie
        loterie.rejouer(3 if C.LIEU == "G" else 1, note)
    except Exception as ex: note(f"grande recherche rejouée impossible : {ex}")
    R0 = C.charger(cerveau.REGLAGES, {})
    avant = R0.get("points") if R0.get("mesure") == cerveau.MESURE else None     # un ancien compte ne se compare pas au nouveau
    C.ecrire(cerveau.ETAT, {"en_cours": True, "fait": 0, "total": 0, "debut": time.time()})
    if C.LIEU == "G": cerveau.DUREE_ESSAIS_S = 25 * 60     # en ligne (dépôt public, minutes illimitées) : 25 min d'essais par passage, toutes les heures
    try:
        R = cerveau.ameliorer(120)
    finally:
        C.ecrire(cerveau.ETAT, {"en_cours": False, "fin": time.time()})
    for texte in cerveau.ANNONCES: note(texte)          # épreuve des vrais tirages : réglage affiché changé, abandonné, nouveau à l'épreuve
    cerveau.repenser()
    m = cerveau.modele()
    note(f"{m['entrees']} tirages en mémoire, {R['essais']} essais en tout, numéros à leur place (1re séquence, 50 derniers tirages) : "
         + (f"{avant} → {R['points']}" if avant is not None else f"{R['points']} (nouveau compte)"))
    if C.LIEU == "M":            # en ligne, c'est l'étape suivante du travail automatique qui envoie
        try:
            note("mémoire envoyée sur GitHub" if synchro.envoyer() else "mémoire pas envoyée sur GitHub (pas de réseau ?) : je réessaierai au prochain passage")
        except Exception as ex: note(f"synchro (envoyer) impossible : {ex}")


if __name__ == "__main__":
    try:
        main()
    except Exception as ex:
        note(f"ERREUR : {ex}\n{traceback.format_exc()[-600:]}")
        sys.exit(1)
