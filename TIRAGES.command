#!/bin/zsh
# Double-clic : ouvre le site Tirages dans le navigateur. Fermer cette fenêtre arrête le site.
cd "$(dirname "$0")"
exec python3 -u tirages.py
