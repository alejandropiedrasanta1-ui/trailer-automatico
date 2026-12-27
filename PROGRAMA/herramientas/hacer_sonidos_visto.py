# -*- coding: utf-8 -*-
"""hacer_sonidos_visto.py - (26-dic) Pone en recursos/audio/SFX/VISTO/<TIPO> (fuera de git) los sonidos de armado/sonido_visto.py: solo grabaciones de verdad de la
biblioteca de la persona, comprobadas con el AST de AudioSet (campana 88 %, celebrar 38-56 %, aplauso 52-57 %; cada grabación, en un solo tipo: así no se repite). Los FOLEY son sonidos de icono: no sirven."""
import os, shutil
PROG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = os.path.join(PROG, "recursos", "audio"); V = os.path.join(A, "SFX", "VISTO")
B = os.path.join(os.path.dirname(os.path.dirname(PROG)), "CINECAPTIONS", "PROGRAMA", "2_recursos")
L = os.path.join(B, "sfx_library")
aplausos = lambda *n: [os.path.join(L, "Aplausos", x) for x in n]
COPIAR = {"CAMPANA": [os.path.join(A, "CAMPANAS IGLESIA.mp3")], "SALEN": [os.path.join(A, "Cheer_Short1_1.wav")],
          "RAMO VUELA": aplausos("Cheer SicilianBeachParty.mp3", "APLAUSOS (1).mp3"), "APLAUSO": aplausos("APLAUSOS (14).mp3", "Cheer Big3.mp3")}
if __name__ == "__main__":
    if os.path.isdir(V): shutil.rmtree(V)                        # (la tanda de antes, que hizo este mismo guion)
    for tipo, fs in COPIAR.items():
        for f in fs:
            if not os.path.isfile(f): print("no esta:", f); continue
            os.makedirs(os.path.join(V, tipo), exist_ok=True); shutil.copy2(f, os.path.join(V, tipo, os.path.basename(f)))
    print({d: len(os.listdir(os.path.join(V, d))) for d in sorted(os.listdir(V))})
