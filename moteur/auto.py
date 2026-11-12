"""Le cerveau travaille tout seul (lancé par le Mac toutes les heures, sans rien demander).
Il ne regarde PAS s'il y a un nouveau tirage (ça, c'est le bouton « Mettre à jour »). À chaque passage :
 1. il rejoue 6 tirages passés de plus (jusqu'à 300), chacun avec seulement les tirages d'avant ;
 2. il pioche 120 idées ou réglages dans sa réserve sur toute sa mémoire et garde ceux qui font plus de points ;
 3. il refait sa décision pour le prochain tirage avec ce qu'il vient d'apprendre.
Il ne fait rien si un calcul est déjà en cours."""
import sys, time, traceback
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
    if occupe():
        note("un calcul tourne déjà, je passe"); return
    from . import synchro
    try:
        if synchro.recevoir(): note("j'ai repris ce que l'autre machine a appris")
    except Exception as ex: note(f"synchro (recevoir) impossible : {ex}")
    D = C.tirages_seuls()
    exp = C.charger(cerveau.EXPERIENCE, {})
    n = min(MAX_PASSE, sum(1 for e in exp.values() if "lot_diz" in e) + 6)
    if any("lot_diz" not in exp.get(C.cle(D[t + 1]), {}) for t in range(n)):
        note(f"je rejoue des tirages plus anciens (jusqu'à {n})")
        cerveau.entrainer(n, 2)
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
