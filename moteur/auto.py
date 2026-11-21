"""À CHAQUE NOUVEAU TIRAGE, tout seul : il note ses erreurs, les retient, puis refait tous les tests
pour le tirage suivant (sur le Mac : tous ; en ligne : les tests rapides et LOTERIE).

Le cerveau travaille tout seul (lancé par le Mac toutes les heures, sans rien demander).
À chaque passage, après avoir vérifié s'il y a un nouveau tirage :
 1. il rejoue 6 tirages passés de plus (jusqu'à 300), chacun avec seulement les tirages d'avant ;
 2. il pioche 120 idées ou réglages dans sa réserve sur toute sa mémoire et garde ceux qui font plus de points ;
 3. il refait sa décision pour le prochain tirage avec ce qu'il vient d'apprendre.
Il ne fait rien si un calcul est déjà en cours."""
import os, sys, time, traceback
from . import config as C

JOURNAL = C.DONNEES / "auto.log"
MAX_PASSE = 300


def note(msg):
    with open(JOURNAL, "a") as f:
        f.write(time.strftime("%d/%m %H:%M ") + str(msg) + "\n")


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
    avant = C.charger(cerveau.REGLAGES, {}).get("points")
    C.ecrire(cerveau.ETAT, {"en_cours": True, "fait": 0, "total": 0, "debut": time.time()})
    try:
        R = cerveau.ameliorer(120)
    finally:
        C.ecrire(cerveau.ETAT, {"en_cours": False, "fin": time.time()})
    cerveau.repenser()
    m = cerveau.modele()
    note(f"{m['entrees']} tirages en mémoire, {R['essais']} essais en tout, points : {avant} → {R['points']}")
    if C.LIEU == "M":            # en ligne, c'est l'étape suivante du travail automatique qui envoie
        try:
            if synchro.envoyer(): note("mémoire envoyée sur GitHub")
        except Exception as ex: note(f"synchro (envoyer) impossible : {ex}")


if __name__ == "__main__":
    try:
        main()
    except Exception as ex:
        note(f"ERREUR : {ex}\n{traceback.format_exc()[-600:]}")
        sys.exit(1)
