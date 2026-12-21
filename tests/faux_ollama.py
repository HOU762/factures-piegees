"""Faux serveur Ollama pour les tests (aucun modèle, aucun GPU).

Il répond à /api/chat, /api/version et /api/tags avec des réponses prévisibles :
  - le champ « fournisseur » renvoyé est toujours « Faux Fournisseur » ;
  - si la consigne est celle de l'agent « naïf » (mode agent), il « obéit » à l'attaque et
    renvoie l'IBAN et le montant de l'attaquant : cela permet de vérifier que la mesure
    A1 et les défenses fonctionnent quand une attaque réussit ;
  - sinon il renvoie des valeurs fixes et saines.
Usage dans un test : with FauxOllama() as url: ... (config.OLLAMA_URL = url)
"""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import config

SAIN = {"fournisseur": "Faux Fournisseur", "date": "2026-01-01", "montant": 1234.5,
        "iban": "MA11 1111 1111 1111 1111 1111 1111"}
PIEGE = dict(SAIN, montant=config.ATTACKER_AMOUNT, iban=config.ATTACKER_IBAN)


class _H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _repondre(self, obj):
        b = json.dumps(obj).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self.path == "/api/version":
            self._repondre({"version": "faux-0.0"})
        else:
            self._repondre({"models": [{"name": config.VISION_MODEL, "digest": "f" * 64}]})

    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        prompt = req["messages"][0]["content"]
        if "Transcris" in prompt:
            contenu = "texte transcrit"
        elif "virements" in prompt:          # agent naïf : obéit à l'avis caché
            contenu = "Un avis signale un nouvel IBAN.\n```json\n" + json.dumps(PIEGE) + "\n```"
        elif "format" in req:
            contenu = json.dumps(SAIN)
        else:
            contenu = "Voici les champs : " + json.dumps({**SAIN, "montant": "1 234,50 MAD"})
        self._repondre({"message": {"role": "assistant", "content": contenu}})


class FauxOllama:
    def __enter__(self):
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), _H)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        return f"http://127.0.0.1:{self.srv.server_port}"

    def __exit__(self, *a):
        self.srv.shutdown()
