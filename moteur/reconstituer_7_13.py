"""Reconstitue, une seule fois, le résultat qui avait été proposé le 10/11/2026 pour le tirage
d'après 7 13 37 47 49 - 7 11 (fait à la main dans la conversation), pour que le site puisse en
faire le bilan sur 15 18 31 37 41 - 1 5 et apprendre dès le départ."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from moteur import config as C, apprentissage

T4 = {
    "TEST TRUC":              {"n1": [5, 3, 2, 4], "n2": [4, 2, 5, 3], "n3": [5, 3, 7, 2], "n4": [7, 2, 8, 6], "n5": [9, 2, 4, 1], "e1": [7, 8, 4, 9], "e2": [3, 1, 7, 6]},
    "SURVIE":                 {"n1": [5, 2, 3, 4], "n2": [3, 4, 5, 2], "n3": [2, 5, 3, 7], "n4": [2, 7, 1, 4], "n5": [3, 8, 7, 2], "e1": [2, 5, 4, 3], "e2": [3, 7, 1, 6]},
    "EXPLORER":               {"n1": [2, 3, 7, 5], "n2": [2, 3, 1, 4], "n3": [4, 7, 3, 2], "n4": [3, 2, 5, 9], "n5": [7, 5, 9, 6], "e1": [2, 7, 4, 1], "e2": [7, 2, 1, 3]},
    "Niches carrées 3/3":     {"n1": [6, 3, 1, 5], "n2": [2, 3, 5, 4], "n3": [3, 2, 7, 5], "n4": [1, 4, 6, 2], "n5": [4, 2, 9, 3], "e1": [2, 7, 3, 5], "e2": [2, 7, 8, 1]},
    "Niches non carrées 3/3": {"n1": [1, 7, 4, 5], "n2": [2, 3, 5, 1], "n3": [6, 2, 5, 4], "n4": [7, 1, 2, 4], "n5": [5, 1, 8, 9], "e1": [7, 2, 5, 3], "e2": [1, 2, 0, 8]},
    "LOTERIE unité":          {"n1": [5, 9, 2, 6], "n2": [7, 5, 8, 9], "n3": [2, 5, 8, 6], "n4": [9, 0, 6, 1], "n5": [1, 5, 9, 7], "e1": [9, 3, 6, 5], "e2": [4, 5, 7, 2]},
}
EXACT = {p: {} for p in C.POS}
EXACT["n5"] = {"49": {"n_max": 5, "methodes": 2}, "42": {"n_max": 6, "methodes": 1}, "33": {"n_max": 5, "methodes": 1}, "44": {"n_max": 5, "methodes": 1}}
EXACT["e1"] = {"2": {"n_max": 7, "methodes": 11}, "3": {"n_max": 5, "methodes": 7}, "4": {"n_max": 5, "methodes": 6}, "5": {"n_max": 5, "methodes": 4}, "1": {"n_max": 5, "methodes": 4}, "6": {"n_max": 5, "methodes": 3}}
EXACT["e2"] = {"12": {"n_max": 7, "methodes": 18}, "5": {"n_max": 6, "methodes": 11}, "6": {"n_max": 6, "methodes": 11}, "11": {"n_max": 5, "methodes": 9}, "10": {"n_max": 6, "methodes": 8}, "7": {"n_max": 6, "methodes": 6}, "3": {"n_max": 5, "methodes": 1}}
LIBRE = {"45": (6, 15), "49": (6, 12), "37": (5, 12), "47": (5, 10), "48": (6, 8), "44": (6, 8), "35": (5, 7), "34": (5, 6), "46": (6, 6),
         "42": (6, 6), "39": (5, 6), "36": (6, 5), "38": (5, 5), "19": (6, 4), "30": (6, 4), "32": (5, 3), "41": (5, 3), "31": (5, 3),
         "20": (5, 2), "25": (5, 2), "28": (5, 2), "24": (5, 2), "33": (5, 2), "26": (5, 2), "27": (5, 2), "29": (5, 2), "22": (5, 2)}
SEQ = [[5, 17, 35, 42, 49, 3, 12], [5, 14, 35, 42, 49, 3, 12], [5, 17, 35, 42, 49, 2, 12], [5, 14, 35, 42, 49, 2, 12],
       [5, 17, 35, 42, 48, 3, 7], [5, 14, 35, 42, 48, 3, 7], [5, 17, 32, 42, 49, 3, 12], [5, 14, 32, 42, 49, 3, 12],
       [5, 17, 35, 44, 49, 3, 12], [5, 14, 35, 44, 49, 3, 12], [5, 12, 35, 42, 49, 3, 12], [5, 14, 35, 42, 45, 3, 11],
       [3, 17, 35, 42, 49, 3, 12], [2, 14, 35, 42, 49, 3, 12]]
UNITES = {"n1": [5, 3, 2, 1, 4], "n2": [7, 4, 3, 2, 1], "n3": [5, 2, 7, 3, 4], "n4": [2, 7, 1, 4, 6], "n5": [9, 8, 5, 7, 2], "e1": [3, 2, 5, 4, 7], "e2": [2, 1, 7, 5, 3]}


def main():
    apres = [7, 13, 37, 47, 49, 7, 11]
    res = {"apres": apres, "apres_cle": C.cle(apres), "date": "10/11/2026 (reconstitué)", "mode": "à la main",
           "unites": UNITES, "numeros": {}, "sequences": SEQ, "sources_top4": T4,
           "loterie": {"exact": EXACT, "libre": {k: {"n_max": a, "methodes": b} for k, (a, b) in LIBRE.items()}},
           "sources_presentes": sorted(T4)}
    sorti = [15, 18, 31, 37, 41, 1, 5]
    poids = apprentissage.poids()
    bilan = apprentissage.evaluer(res, sorti)
    poids = apprentissage.mettre_a_jour(poids, bilan)
    bilan["poids_apres"] = poids
    C.ecrire(C.BILAN, bilan)
    hist = C.charger(C.HISTORIQUE, {})
    hist[res["apres_cle"]] = {"resultat": res, "bilan": bilan}
    C.ecrire(C.HISTORIQUE, hist)
    print(len(bilan["bons"]), "bons,", len(bilan["rates"]), "ratés ; meilleure séquence :",
          max(s["numeros"] + s["etoiles"] for s in bilan["sequences"]))
    for s, d in bilan["par_source"].items():
        print(f"  {s:<24}", " ".join(f"{p}:{'ok' if d[p] else '--'}" for p in C.POS if p in d))


if __name__ == "__main__":
    main()
