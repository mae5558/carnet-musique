#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
EXPLORER
========
A CHAQUE LANCEMENT :
  - les REGLAGES changent tout seuls (k, taille de niche, nombre d'unites)
  - les niches sont tirees au hasard PARMI CELLES QUI VALIDENT (jamais au hasard tout court)
  - la SEQUENCE CIBLE montre TOUTES les propositions, cote a cote et numerotees

Exemple d'affichage :
    n3   #1 [4,7]   #2 [7,8]   #3 [0,9]

Si le #3 te plait, tu remontes dans la liste de n3, tu lis la ligne #3 :
elle te donne la position exacte de la niche, et tu peux la coller dans
mes_niches.txt pour la garder.

Usage :
    python3 explorer.py                  # reglages tires au hasard
    python3 explorer.py --pos 3          # une seule position (rapide)
    python3 explorer.py --n 5            # 5 propositions par position
    python3 explorer.py --fixe --k 6 --cases 8 --maxu 3   # reglages imposes
    python3 explorer.py --graine 42      # rejouer exactement le meme tirage
"""

import argparse
import os
import random

import niches_valid as N

C = N.C
F_OUT = "niches_trouvees.txt"
F_GARD = "mes_niches.txt"
F_RES = "mes_resultats.txt"


def lire_gardees():
    if not os.path.exists(F_GARD):
        open(F_GARD, "w", encoding="utf-8").write(
            "# Colle ici les lignes que tu veux garder (une par ligne).\n")
        return []
    out = []
    for raw in open(F_GARD, encoding="utf-8"):
        s = raw.split("#")[0].strip()
        if not s:
            continue
        try:
            p1, p2, p3 = [x.strip() for x in s.split("|")]
            pos = N.POS_NAMES.index(p1)
            d1, c1, d2, c2 = map(int, p2.split())
            m = p3.split()
            out.append((pos, d1, c1, d2, c2,
                        (m[0], int(m[1]), int(m[2]), int(m[3]), int(m[4]))))
        except Exception:
            print(f"  {C.YEL}ligne illisible : {s}{C.R}")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("fichier", nargs="?", default="sequences.txt")
    ap.add_argument("--cache", default="cache_grilles.json")
    ap.add_argument("--n", type=int, default=4, help="propositions par position")
    ap.add_argument("--pos", type=int, default=0)
    ap.add_argument("--fixe", action="store_true", help="ne pas tirer les reglages")
    ap.add_argument("--k", type=int, default=6)
    ap.add_argument("--cases", type=int, default=8)
    ap.add_argument("--maxu", type=int, default=3)
    ap.add_argument("--graine", type=int, default=0)
    ap.add_argument("--groupes", type=int, default=5,
                    help="nombre de propositions independantes par position")
    ap.add_argument("--cible", type=int, default=2,
                    help="on arrete le croisement a ce nombre d'unites")
    a = ap.parse_args()

    rng = random.Random(a.graine if a.graine else None)

    if a.fixe:
        k, cases, maxu = a.k, a.cases, a.maxu
    else:
        k = rng.choice([5, 6, 6, 7, 8, 9])
        cases = rng.choice([3, 4, 6, 8, 10, 14])
        maxu = rng.choice([2, 3, 3, 4, 5])

    gard = lire_gardees()

    rows = N.parse_sequences(a.fichier)
    cache = N.load_cache(a.cache)
    nds = N.niche_defs(cases, 1)
    combos = [(d1, c1, d2, c2)
              for d1 in range(1, 7) for d2 in range(1, 7) if d1 != d2
              for c1 in range(1, 6) for c2 in range(1, 3)]
    sc = N.Scanner(rows, cache, nds)

    print(f"\n{C.B}{C.CYA}{'EXPLORER':^76}{C.R}")
    print(N.rule("="))
    print(f"  {len(rows)} sequences")
    print(f"  {C.B}reglages de ce lancement :{C.R} "
          f"{C.YEL}k={k}  niches <= {cases} cases  max {maxu} unites{C.R}"
          + ("" if a.fixe else f"   {C.DIM}(tires au hasard){C.R}"))

    lignes_fichier = []
    toutes = {}
    tous_groupes = {}

    boucle = [] if gard else (range(7) if a.pos == 0 else [a.pos - 1])
    if gard:
        print(f"\n  {C.YEL}{len(gard)} niches gardees dans {F_GARD}")
        print(f"  -> aucune recherche au hasard, on applique UNIQUEMENT "
              f"les tiennes.{C.R}")
        print(f"  {C.DIM}(vide {F_GARD} si tu veux relancer une "
              f"recherche){C.R}")

    for pos in boucle:
        vraies = [rows[t][pos] % 10 for t in range(k)]
        valides = []
        vus = set()
        for (d1, c1, d2, c2) in combos:
            pf = sc.pair_for(-1, d1, c1, d2, c2)
            if pf is None:
                continue
            pairs, ok = [], True
            for t in range(k):
                pr = sc.pair_for(t, d1, c1, d2, c2)
                if pr is None:
                    ok = False
                    break
                pairs.append(pr)
            if not ok:
                continue
            for nd in nds:
                bon = True
                for t in range(k):
                    S = sc.units_of(pairs[t], nd)
                    if S is None or vraies[t] not in S:
                        bon = False
                        break
                if not bon:
                    continue
                Sf = sc.units_of(pf, nd)
                if not Sf or len(Sf) > maxu:
                    continue
                cle = (d1, c1, d2, c2)          # pas de doublon de grille
                if cle in vus:
                    continue
                vus.add(cle)
                L = k
                while L < 30:
                    pr = sc.pair_for(L, d1, c1, d2, c2)
                    if pr is None:
                        break
                    S = sc.units_of(pr, nd)
                    if S is None or rows[L][pos] % 10 not in S:
                        break
                    L += 1
                valides.append((sorted(Sf), L, d1, c1, d2, c2, nd))

        nom = N.POS_NAMES[pos]
        print(f"\n{C.B}=== {nom} ==={C.R}  unites des {k} premieres : {vraies}")
        if not valides:
            print(f"  {C.YEL}aucune niche ne valide ces reglages.{C.R}")
            continue
        print(f"  {C.DIM}{len(valides)} niches valident | "
              f"{min(a.n, len(valides))} tirees au hasard parmi elles{C.R}")
        rng.shuffle(valides)
        choisies = valides[:a.n]
        toutes[pos] = [c[0] for c in choisies]
        for i, (S, L, d1, c1, d2, c2, nd) in enumerate(choisies, 1):
            dep, st, h, aa, bb = nd
            print(f"  {C.B}#{i}{C.R} propose {C.GRN}{S}{C.R}   {C.DIM}"
                  f"{nom} | {d1} {c1} {d2} {c2} | {dep} {st} {h} {aa} {bb}{C.R}")
            nue = f"{nom} | {d1} {c1} {d2} {c2} | {dep} {st} {h} {aa} {bb}"
            lignes_fichier.append((nue, f"serie={L}  propose={S}"))

    # ------------------- sequence cible : TOUT, cote a cote -------------------
    if toutes:
        print(f"\n{C.B}{C.MAG}>>> SEQUENCE CIBLE <<<{C.R}")
        print(N.rule("="))
        for pos in sorted(toutes):
            cases_txt = "   ".join(
                f"{C.DIM}#{i}{C.R} {C.GRN}{'/'.join(map(str, S))}{C.R}"
                for i, S in enumerate(toutes[pos], 1))
            print(f"  {C.B}{N.POS_NAMES[pos]:<4}{C.R} {cases_txt}")
        print(N.rule())
        print(f"  {C.DIM}Un resultat te plait ? Remonte a sa position, "
              f"lis la ligne du meme numero.{C.R}")

    # Le fichier ne contient QUE les lignes de position : tu peux en
    # selectionner autant que tu veux, rien d'autre ne viendra avec.
    # Les propositions s'affichent dans le terminal, pas ici.
    with open(F_OUT, "w", encoding="utf-8") as f:
        for nue, det in lignes_fichier:
            f.write(nue + "\n")
    print(f"\n  {C.GRN}{len(lignes_fichier)} niches ecrites dans {F_OUT}{C.R}")

    # ------------------- niches gardees -------------------
    if gard:
        prop, detail = {}, {}
        for (pos, d1, c1, d2, c2, nd) in gard:
            pf = sc.pair_for(-1, d1, c1, d2, c2)
            S = sc.units_of(pf, nd) if pf else None
            if not S:
                continue
            prop.setdefault(pos, []).append(sorted(S))
            detail.setdefault(pos, []).append(
                (sorted(S), d1, c1, d2, c2, nd, pf))
        print(f"\n  {C.DIM}{len(gard)} niches lues dans {F_GARD}{C.R}")

        if prop:
            print(f"\n{C.B}{C.MAG}>>> SEQUENCE CIBLE (tes niches gardees) <<<{C.R}")
            print(N.rule("="))
            commun = {}
            tous_groupes = {}
            for pos in sorted(prop):
                # PLUSIEURS GROUPES : on croise, puis on RECOMMENCE avec les
                # niches restantes. Ainsi toutes tes niches servent, et tu as
                # plusieurs propositions independantes par position.
                restant = sorted(detail[pos], key=lambda x: len(x[0]))
                groupes = []
                while restant and len(groupes) < a.groupes:
                    inter, utilisees, laisses = None, [], []
                    for info in restant:
                        S = set(info[0])
                        nouv = S if inter is None else (inter & S)
                        if not nouv or (inter is not None
                                        and len(nouv) == len(inter)):
                            laisses.append(info)
                            continue
                        inter = nouv
                        utilisees.append(info)
                        if len(inter) <= a.cible:
                            break
                    if inter is None or not utilisees:
                        break
                    idx = restant.index(utilisees[-1])
                    groupes.append((sorted(inter), utilisees))
                    restant = laisses + restant[idx + 1:]

                if not groupes:
                    commun[pos] = []
                    print(f"  {C.B}{N.POS_NAMES[pos]:<4}{C.R} {C.RED}AUCUN{C.R}")
                    continue

                commun[pos] = groupes[0][0]
                tous_groupes[pos] = groupes
                print(f"  {C.B}{N.POS_NAMES[pos]}{C.R}  "
                      f"{C.DIM}{len(detail[pos])} niches disponibles"
                      f"{C.R}")
                for gi, (inter, utilisees) in enumerate(groupes, 1):
                    print(f"   {C.B}#{gi}{C.R} "
                          f"{C.GRN}{'/'.join(map(str, inter)):<16}{C.R}"
                          f" {C.DIM}({len(utilisees)} niches){C.R}")
                    for (S, d1, c1, d2, c2, nd, pf) in utilisees:
                        dep, st, h, aa, bb = nd
                        ligne = (f"{N.POS_NAMES[pos]} | {d1} {c1} {d2} {c2}"
                                 f" | {dep} {st} {h} {aa} {bb}")
                        print(f"        {ligne:<32} {C.DIM}"
                              f"{'/'.join(map(str, S))}{C.R}")
            print(N.rule())
            g = " | ".join("/".join(map(str, commun[p])) if commun.get(p) else "-"
                           for p in range(5) if p in commun)
            e = " | ".join("/".join(map(str, commun[p])) if commun.get(p) else "-"
                           for p in range(5, 7) if p in commun)
            print(f"  {C.B}unites :{C.R} {g}" + (f"  ||  {e}" if e else ""))

            nb = [p for p in commun if commun[p]]
            if nb:
                print(f"\n{C.B}NOMBRES{C.R}")
                print(N.rule())
                for pos in sorted(nb):
                    lo, hi = N.DOMAINS[pos]
                    cc = [v for v in range(lo, hi + 1) if v % 10 in commun[pos]]
                    print(f"  {N.POS_NAMES[pos]:<4} "
                          + "  ".join(f"{v:>2}" for v in cc))
            vides = [N.POS_NAMES[p] for p in commun if not commun[p]]
            if vides:
                print(f"\n  {C.YEL}Aucun commun pour : {', '.join(vides)}")
                print(f"  -> tu as trop de niches sur ces positions, "
                      f"elles s'annulent.{C.R}")

    else:
        print(f"\n  {C.DIM}{F_GARD} est vide.{C.R}")
    # ---------------- bloc a copier, tout en bas ----------------
    if gard and tous_groupes:
        with open(F_RES, "w", encoding="utf-8") as f:
            for pos in sorted(tous_groupes):
                for (inter, utilisees) in tous_groupes[pos]:
                    for (S, d1, c1, d2, c2, nd, pf) in utilisees:
                        dep, st, h, aa, bb = nd
                        f.write(f"{N.POS_NAMES[pos]} | {d1} {c1} {d2} {c2} | "
                                f"{dep} {st} {h} {aa} {bb}\n")
                    f.write("\n")
        print(f"\n  {C.GRN}groupes ecrits dans {F_RES}{C.R}")

    if gard:
        print(f"\n{C.B}A COPIER{C.R}  {C.DIM}(un bloc par groupe){C.R}")
        print(N.rule())
        for pos in sorted(tous_groupes):
            for (inter, utilisees) in tous_groupes[pos]:
                for (S, d1, c1, d2, c2, nd, pf) in utilisees:
                    dep, st, h, aa, bb = nd
                    print(f"{N.POS_NAMES[pos]} | {d1} {c1} {d2} {c2} | "
                          f"{dep} {st} {h} {aa} {bb}")
                print()
        print(N.rule())
    elif lignes_fichier:
        print(f"\n{C.B}A COPIER{C.R}  {C.DIM}(niches trouvees, "
              f"positions seules){C.R}")
        print(N.rule())
        for nue, _ in lignes_fichier:
            print(nue)
        print(N.rule())

    print(f"\n{N.rule('=')}")


if __name__ == "__main__":
    main()