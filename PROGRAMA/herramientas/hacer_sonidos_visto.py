# -*- coding: utf-8 -*-
"""hacer_sonidos_visto.py - (26-dic) Pone en recursos/audio/SFX/VISTO/<TIPO> (fuera de git) los sonidos de armado/sonido_visto.py: solo grabaciones de verdad de la
biblioteca de la persona, comprobadas con el AST de AudioSet (campana 88 %, celebrar 38-56 %, aplauso 52-57 %; cada grabación, en un solo tipo: así no se repite). Los FOLEY son sonidos de icono: no sirven.
(27-dic, mejora 3106) Y los de los gráficos: un lápiz de verdad para las frases escritas a mano (viene muy bajito y con huecos: se limpia y se junta), un brillo para el marco que
se dibuja y un aire corto para cada columna de «tres a la vez», cada uno desde su lado."""
import os, shutil, subprocess
PROG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = os.path.join(PROG, "recursos", "audio"); V = os.path.join(A, "SFX", "VISTO")
B = os.path.join(os.path.dirname(os.path.dirname(PROG)), "CINECAPTIONS", "PROGRAMA", "2_recursos")
L = os.path.join(B, "sfx_library")
aplausos = lambda *n: [os.path.join(L, "Aplausos", x) for x in n]
COPIAR = {"CAMPANA": [os.path.join(A, "CAMPANAS IGLESIA.mp3")], "SALEN": [os.path.join(A, "Cheer_Short1_1.wav")],
          "RAMO VUELA": aplausos("Cheer SicilianBeachParty.mp3", "APLAUSOS (1).mp3"), "APLAUSO": aplausos("APLAUSOS (14).mp3", "Cheer Big3.mp3"),
          "ENTRAN": [os.path.join(L, "Fiesta", "Cheer POOL PARTY.mp3")], "BRILLO": [os.path.join(L, "Idea", "Shimmer.wav")]}
LAPIZ = os.path.join(L, "Teclado y texto", "POTLOOD WRITING.wav")
AIRE = os.path.join(A, "SFX", "WHOOSH", "Swipe Transition - Wind Whoosh Air Gust Rust.wav")
LADOS = {"COLUMNA IZQUIERDA": (1.0, 0.45), "COLUMNA CENTRO": (0.85, 0.85), "COLUMNA DERECHA": (0.45, 1.0)}


def ffmpeg(*a):
    subprocess.run(["ffmpeg", "-v", "error", "-y"] + list(a), check=True)


def lapiz(sale):
    """Los primeros trazos del lápiz, seguidos y a un volumen normal (el AST lo oye frotar; con más arreglos dejaba de sonar a lápiz)."""
    ffmpeg("-i", LAPIZ, "-filter_complex", "[0:a]atrim=0:1.05,asetpts=PTS-STARTPTS,asplit=3[a][b][c];[a][b]acrossfade=d=0.06[x];[x][c]acrossfade=d=0.06,"
           "highpass=f=200,volume=25dB,alimiter=limit=0.6", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s24le", sale)


if __name__ == "__main__":
    for tipo, fs in COPIAR.items():
        for f in fs:
            if not os.path.isfile(f): print("no esta:", f); continue
            d = os.path.join(V, tipo, os.path.basename(f)); os.makedirs(os.path.dirname(d), exist_ok=True)
            if not os.path.isfile(d): shutil.copy2(f, d)
    if os.path.isfile(LAPIZ):
        os.makedirs(os.path.join(V, "LAPIZ"), exist_ok=True); lapiz(os.path.join(V, "LAPIZ", "lapiz.wav"))
    if os.path.isfile(AIRE):
        for tipo, (i, d) in LADOS.items():
            os.makedirs(os.path.join(V, tipo), exist_ok=True)
            ffmpeg("-i", AIRE, "-af", "aformat=channel_layouts=stereo,pan=stereo|c0=%.2f*c0|c1=%.2f*c1,atrim=0:1.1,afade=t=out:st=0.6:d=0.5" % (i, d), "-ar", "48000", "-c:a", "pcm_s24le",
                   os.path.join(V, tipo, "aire.wav"))
    print({d: len(os.listdir(os.path.join(V, d))) for d in sorted(os.listdir(V)) if os.path.isdir(os.path.join(V, d))})
