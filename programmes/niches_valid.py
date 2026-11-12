#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
NICHES_VALID  --  boite a outils commune.

CE FICHIER NE SE LANCE PAS TOUT SEUL.
Il doit juste etre present dans le meme dossier que les autres scripts
(explorer.py, intersection.py, formes2.py, chercheur.py, trieur.py,
gabarits.py). Tous font « import niches_valid » au demarrage.

Il contient :
  - la lecture de sequences.txt
  - le chargement de cache_grilles.json
  - la liste des niches possibles
  - la lecture des unites d'une niche dans une grille
  - la classe Scanner qui fait le lien entre les deux
"""

import json
import os
import sys

# ---------------------------------------------------------------- format

DOMAINS = [(1, 50)] * 5 + [(1, 12)] * 2      # 5 numeros, 2 etoiles
NPOS = 7
POS_NAMES = ["n1", "n2", "n3", "n4", "n5", "e1", "e2"]

NICHE_LIGNE_MAX = 10        # ligne de depart max d'une niche
NICHE_HAUTEUR_MAX = 4       # hauteur max
MAX_CASES = 14              # nombre de cases max


class C:
    """Couleurs terminal (desactivees si la sortie est redirigee)."""
    if sys.stdout.isatty():
        R = "\033[0m"; B = "\033[1m"; DIM = "\033[2m"
        RED = "\033[31m"; GRN = "\033[32m"; YEL = "\033[33m"
        BLU = "\033[34m"; MAG = "\033[35m"; CYA = "\033[36m"
    else:
        R = B = DIM = RED = GRN = YEL = BLU = MAG = CYA = ""


def rule(ch="-", n=76):
    return ch * n


# ---------------------------------------------------------------- donnees

def parse_sequences(path):
    """Lit sequences.txt.
    La LIGNE 1 DU FICHIER EST LA PLUS RECENTE : aucun reverse.
    Accepte les separateurs | ; / * et les zeros devant (05, 08...)."""
    if not os.path.exists(path):
        print(f"{C.RED}Fichier introuvable : {path}{C.R}")
        sys.exit(1)
    rows = []
    for raw in open(path, encoding="utf-8", errors="replace"):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        for s in ("|", ";", "/", "*"):
            line = line.replace(s, " ")
        try:
            v = [int(x) for x in line.replace(",", " ").split()]
        except ValueError:
            continue
        if len(v) == NPOS and all(DOMAINS[i][0] <= v[i] <= DOMAINS[i][1]
                                  for i in range(NPOS)):
            rows.append(tuple(v))
    return rows


def load_cache(path):
    """Lit cache_grilles.json : 600 paires "num-etoile" -> liste de tirages."""
    if not os.path.exists(path):
        print(f"{C.RED}Cache introuvable : {path}{C.R}")
        sys.exit(1)
    raw = json.loads(open(path, encoding="utf-8").read())
    return {tuple(map(int, k.split("-"))): v for k, v in raw.items()}


# ---------------------------------------------------------------- niches

def niche_defs(max_cases=MAX_CASES, min_cases=1):
    """Toutes les niches rectangulaires possibles.
    Une niche = (depuis, ligne_depart, hauteur, colonne_a, colonne_b)."""
    out = []
    for dep in ("haut", "bas"):
        for st in range(1, NICHE_LIGNE_MAX + 1):
            for h in range(1, NICHE_HAUTEUR_MAX + 1):
                for a in range(1, 6):
                    for b in range(a, 6):
                        n = (b - a + 1) * h
                        if min_cases <= n <= max_cases:
                            out.append((dep, st, h, a, b))
    return out


def niche_units(grid, nd):
    """Unites presentes dans la niche. None si elle sort de la grille."""
    dep, st, h, a, b = nd
    n = len(grid)
    r0 = st - 1 if dep == "haut" else n - st - h + 1
    if r0 < 0 or r0 + h > n:
        return None
    us = set()
    for r in range(r0, r0 + h):
        row = grid[r][0]                 # [0] = les 5 numeros
        for c in range(a - 1, b):
            if c < len(row):
                us.add(row[c] % 10)
    return frozenset(us)


# ---------------------------------------------------------------- scanner

class Scanner:
    """Fait le lien entre sequences.txt et cache_grilles.json."""

    def __init__(self, rows, cache, nds):
        self.rows = rows
        self.cache = cache
        self.nds = nds
        self.memo = {}

    def units_of(self, pair, nd):
        """Unites lues dans la niche nd de la grille ouverte par pair."""
        k = (pair, nd)
        if k not in self.memo:
            g = self.cache.get(pair)
            self.memo[k] = niche_units(g, nd) if g else None
        return self.memo[k]

    def pair_for(self, t, d1, c1, d2, c2):
        """t = index de la cible dans le fichier (0 = ligne 1, -1 = future).
        Descend d1 lignes pour le numero (colonne c1),
        d2 lignes pour l'etoile (colonne c2).
        Renvoie la paire (numero, etoile) qui ouvre une grille."""
        j1, j2 = t + d1, t + d2
        if j1 >= len(self.rows) or j2 >= len(self.rows) or j1 < 0 or j2 < 0:
            return None
        return (self.rows[j1][c1 - 1], self.rows[j2][5 + c2 - 1])