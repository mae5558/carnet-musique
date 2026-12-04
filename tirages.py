#!/usr/bin/env python3
"""Site local Tirages : http://localhost:8777
Un bouton « Mettre à jour » télécharge les tirages, fait le bilan du dernier tirage sorti,
ajuste les poids, relance tous les tests pour le prochain tirage et affiche la synthèse."""
import json, mimetypes, os, shutil, sys, threading, time, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

RACINE = Path(__file__).resolve().parent
sys.path.insert(0, str(RACINE))
from moteur import config as C, pipeline, cerveau  # noqa: E402
import subprocess

PORT = int(os.environ.get("TIRAGES_PORT", "8777"))


def _idees(R):
    return cerveau.resume_idees()


ALERTES_VUES = C.DONNEES / "alertes_vues.json"      # jusqu'où Moon a lu le journal (clic sur « Vu »)
SIGNES_PLANTAGE = ("ERREUR", "impossible", "me refuse")
SEUIL_DISQUE_MO = int(os.environ.get("TIRAGES_ALERTE_DISQUE_MO", "500"))   # en dessous, le cerveau risque de planter
SILENCE_H = 12


def alertes():
    """Pour prévenir Moon : les plantages du cerveau notés dans auto.log depuis son dernier « Vu »,
    le disque presque plein (cause des plantages de novembre) et un cerveau qui ne note plus rien depuis 12 h."""
    f = C.DONNEES / "auto.log"
    plantages, silence_h = [], None
    if f.exists():
        b = f.read_bytes()
        vu = C.charger(ALERTES_VUES, {}).get("octet", 0)
        if not isinstance(vu, int) or vu > len(b): vu = 0
        for l in b[vu:].decode("utf-8", "replace").splitlines():
            if any(s in l for s in SIGNES_PLANTAGE):
                plantages.append(l.strip() + (" (disque plein)" if "Errno 28" in l else ""))
        h = (time.time() - f.stat().st_mtime) / 3600
        if h >= SILENCE_H: silence_h = int(h)
    libre = shutil.disk_usage(C.RACINE).free // (1024 * 1024)
    return {"plantages": plantages, "disque_libre_mo": libre, "seuil_disque_mo": SEUIL_DISQUE_MO,
            "disque_plein": libre < SEUIL_DISQUE_MO, "silence_h": silence_h}


def alertes_vues():
    f = C.DONNEES / "auto.log"
    C.ecrire(ALERTES_VUES, {"octet": f.stat().st_size if f.exists() else 0, "date": time.strftime("%d/%m/%Y %H:%M")})


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _json(self, obj, code=200):
        b = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        p = urlparse(self.path).path
        if p == "/api/etat": return self._json(pipeline.etat())
        if p == "/api/resultat": return self._json(C.charger(C.RESULTAT, {}))
        if p == "/api/bilan": return self._json(C.charger(cerveau.BILAN, {}))
        if p == "/api/cerveau":
            m = C.charger(cerveau.MODELE, {})
            return self._json({"entrees": m.get("entrees", 0), "bulletin": m.get("bulletin", {}), "sequence": m.get("sequence", {}),
                               "erreurs": m.get("erreurs", {}), "lecons": m.get("lecons", []), "derniers": m.get("derniers", []), "etat": C.charger(cerveau.ETAT, {})})
        if p == "/api/epreuve":
            R = C.charger(cerveau.REGLAGES, {}); E = R.get("epreuve", {})
            net = lambda d: {k: v for k, v in d.items() if k != "reglages"} if d else None
            return self._json({"reference": net(E.get("reference")), "candidat": net(E.get("candidat")),
                               "verdicts": E.get("verdicts", [])[-6:], "n": cerveau.EPREUVE_TIRAGES,
                               "anciens": len(R.get("archive", [])), "abandonnes": len(R.get("rejetes", []))})
        if p == "/api/auto":
            f = C.DONNEES / "auto.log"
            R = C.charger(cerveau.REGLAGES, {})
            return self._json({"lignes": f.read_text().splitlines()[-12:] if f.exists() else [],
                               "essais": R.get("essais", 0), "points": R.get("points"), "progres": R.get("journal", [])[-6:],
                               "idees": _idees(R)})
        if p == "/api/alertes": return self._json(alertes())
        if p == "/api/carnet": return self._json(C.charger(C.DONNEES / "carnet.json", {"notes": []}))
        if p == "/api/tirages": return self._json([{"date": d, "tirage": t} for d, t in C.lire_tirages()[:12]])
        if p == "/api/truc": return self._json(C.charger(C.TRUC_ETAT, {}))
        if p == "/api/series":
            from moteur import loterie
            return self._json([{k: v for k, v in s.items() if k != "methodes"} for s in loterie.series()])
        f = RACINE / ("index.html" if p == "/" else p.lstrip("/"))
        if f.is_file() and RACINE in f.resolve().parents:
            b = f.read_bytes(); self.send_response(200)
            self.send_header("Content-Type", mimetypes.guess_type(str(f))[0] or "text/plain")
            self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
        else:
            self.send_response(404); self.end_headers()

    def do_POST(self):
        p = urlparse(self.path).path
        n = int(self.headers.get("Content-Length") or 0)
        corps = json.loads(self.rfile.read(n) or b"{}") if n else {}
        if p == "/api/maj":
            ok = pipeline.lancer(corps.get("mode", "complet"))
            return self._json({"lance": ok})
        if p == "/api/alertes/vu":
            alertes_vues(); return self._json({"ok": True})
        if p == "/api/entrainer":
            if C.charger(cerveau.ETAT, {}).get("en_cours"): return self._json({"lance": False})
            C.ecrire(cerveau.ETAT, {"en_cours": True, "fait": 0, "total": 0})
            subprocess.Popen([sys.executable, "-m", "moteur.cerveau", "entrainer", str(int(corps.get("n", 100)))], cwd=RACINE,
                             stdout=open(C.DONNEES / "entrainement.log", "a"), stderr=subprocess.STDOUT)
            return self._json({"lance": True})
        self._json({"erreur": "inconnu"}, 404)


if __name__ == "__main__":
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), H)
    print(f"Tirages : http://localhost:{PORT}  (Ctrl+C pour arrêter)")
    if not os.environ.get("TIRAGES_SANS_NAVIGATEUR"):
        threading.Timer(0.8, lambda: webbrowser.open(f"http://localhost:{PORT}")).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
