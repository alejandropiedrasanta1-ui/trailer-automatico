# -*- coding: utf-8 -*-
"""
restaurar_pc.py - (1.9.40, la persona: «mete todas las IA o archivos que están fuera de su carpeta, por si se borra la
PC: API keys y todo eso») Devuelve a su sitio lo que guarda PROGRAMA/respaldo_pc (en .gitignore: NUNCA al repo).

Que hay en el respaldo (lo arma herramientas/respaldar_pc.ps1) y a donde vuelve:
  ia/huggingface/hub        -> %USERPROFILE%/.cache/huggingface/hub   (Gemma 4, CLIP, SigLIP 2, Whisper, X-CLIP, Florence,
                                                                       WavLM, SAM 2.1, pyannote, Qwen3...)
  claves/huggingface/*      -> %USERPROFILE%/.cache/huggingface/      (token de Hugging Face: pyannote lo pide)
  claves/TrailerAutomatico_claves -> %USERPROFILE%/TrailerAutomatico_claves (firma de licencias y actualizaciones;
                                     otra copia en PROGRAMA/claves_privadas, con lo del servidor web)
  ia/ia_local, ia/ia_gemma  -> %LOCALAPPDATA%/TrailerAutomatico/      (motor local de IA y Gemma propia)
  ia/CineCaptions           -> %LOCALAPPDATA%/CineCaptions             (su Python con torch: lo usan CLIP y Gemma)
  ia/earshot                -> %APPDATA%/uv/tools/earshot              (el oido; uv tool install earshot rehace el atajo)
  datos_programa            -> %LOCALAPPDATA%/TrailerAutomatico        (analisis, plantillas tuyas, musica, trabajo)
  davinci/Fusion_Templates  -> %APPDATA%/Blackmagic Design/DaVinci Resolve/Support/Fusion/Templates (mWedding...)
  davinci/LUT_MCP           -> %PROGRAMDATA%/Blackmagic Design/DaVinci Resolve/Support/LUT/MCP
  davinci/Biblioteca_de_proyectos -> …/DaVinci Resolve/Support/Resolve Project Library (el molde EVENTOS CINEMA y cada evento
                                     editable). Con DaVinci instalado y CERRADO
  davinci/Preferencias, Fusion, LUT, Galeria, Copias_de_proyectos -> cada una a su sitio de DaVinci
  claves/.trailer_automatico -> %USERPROFILE%/.trailer_automatico       (la licencia)
  claude/<proyecto>         -> %USERPROFILE%/.claude/projects/<proyecto> (la memoria de Claude y sus chats de este programa)
  listas/*.txt              -> NO se restauran: qué programas y qué paquetes de Python había
  fuentes/*                 -> se instalan para el usuario (las de los titulos del pack y del programa)
  y la union %LOCALAPPDATA%/TrailerAutomatico/packs -> PROGRAMA/plugins (el pack con licencia).

Nunca pisa un archivo que ya este y sea igual o mas nuevo. Sin --hacer solo dice lo que haria.
Uso:  python PROGRAMA/herramientas/restaurar_pc.py            (prueba: lista)
      python PROGRAMA/herramientas/restaurar_pc.py --hacer    (lo copia)
"""
import os
import re
import shutil
import subprocess
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
PROGRAMA = os.path.dirname(AQUI)
RESPALDO = os.path.join(PROGRAMA, "respaldo_pc")
U, L, A = os.path.expanduser("~"), os.environ.get("LOCALAPPDATA", ""), os.environ.get("APPDATA", "")
PD = os.environ.get("PROGRAMDATA", r"C:\ProgramData")
CHATS = re.sub(r"[^A-Za-z0-9]", "-", os.path.dirname(PROGRAMA))      # así llama Claude Code a la carpeta de este proyecto
DESTINOS = [
    ("ia/huggingface/hub", os.path.join(U, ".cache", "huggingface", "hub")),
    ("claves/huggingface", os.path.join(U, ".cache", "huggingface")),
    ("claves/TrailerAutomatico_claves", os.path.join(U, "TrailerAutomatico_claves")),
    ("ia/ia_local", os.path.join(L, "TrailerAutomatico", "ia_local")),
    ("ia/ia_gemma", os.path.join(L, "TrailerAutomatico", "ia_gemma")),
    ("ia/CineCaptions", os.path.join(L, "CineCaptions")),
    ("ia/earshot", os.path.join(A, "uv", "tools", "earshot")),
    ("datos_programa", os.path.join(L, "TrailerAutomatico")),
    ("davinci/Fusion_Templates", os.path.join(A, "Blackmagic Design", "DaVinci Resolve", "Support", "Fusion", "Templates")),
    ("davinci/LUT_MCP", os.path.join(PD, "Blackmagic Design", "DaVinci Resolve", "Support", "LUT", "MCP")),
    ("davinci/Biblioteca_de_proyectos", os.path.join(A, "Blackmagic Design", "DaVinci Resolve", "Support", "Resolve Project Library")),
    ("davinci/Preferencias", os.path.join(A, "Blackmagic Design", "DaVinci Resolve", "Preferences")),
    ("davinci/Fusion", os.path.join(A, "Blackmagic Design", "DaVinci Resolve", "Support", "Fusion")),
    ("davinci/LUT", os.path.join(PD, "Blackmagic Design", "DaVinci Resolve", "Support", "LUT")),
    ("davinci/Galeria", os.path.join(U, "Videos", ".gallery")),
    ("davinci/Copias_de_proyectos", os.path.join(U, "Videos", "Resolve Project Backups")),
    ("claves/.trailer_automatico", os.path.join(U, ".trailer_automatico")),
    ("claude/" + CHATS, os.path.join(U, ".claude", "projects", CHATS)),
]


def copiar(origen, destino, hacer):
    """Copia lo que falta o es mas viejo en el destino. Devuelve (archivos, bytes)."""
    n = b = 0
    for raiz, dirs, archivos in os.walk(origen):
        rel = os.path.relpath(raiz, origen)
        for f in archivos:
            o = os.path.join(raiz, f)
            d = os.path.normpath(os.path.join(destino, rel, f))
            try:
                so = os.stat(o)
                if os.path.exists(d):
                    sd = os.stat(d)
                    if sd.st_mtime >= so.st_mtime - 2 and sd.st_size == so.st_size:
                        continue
                    if sd.st_mtime > so.st_mtime:
                        continue                         # el de la PC es mas nuevo: no se pisa
                if hacer:
                    os.makedirs(os.path.dirname(d), exist_ok=True)
                    shutil.copy2(o, d)
                n += 1
                b += so.st_size
            except OSError as ex:
                print("   no se pudo: %s (%s)" % (o, ex))
    return n, b


def fuentes(hacer):
    """Instala para el usuario las fuentes del respaldo que no esten (carpeta de fuentes del usuario + registro)."""
    carpeta = os.path.join(RESPALDO, "fuentes")
    if not os.path.isdir(carpeta) or os.name != "nt":
        return 0
    import winreg
    dest = os.path.join(L, "Microsoft", "Windows", "Fonts")
    n = 0
    for f in os.listdir(carpeta):
        if not f.lower().endswith((".ttf", ".otf", ".ttc")):
            continue
        if os.path.exists(os.path.join(r"C:\Windows\Fonts", f)) or os.path.exists(os.path.join(dest, f)):
            continue
        n += 1
        if hacer:
            os.makedirs(dest, exist_ok=True)
            shutil.copy2(os.path.join(carpeta, f), os.path.join(dest, f))
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows NT\CurrentVersion\Fonts", 0,
                                winreg.KEY_SET_VALUE) as k:
                tipo = "OpenType" if f.lower().endswith(".otf") else "TrueType"
                winreg.SetValueEx(k, "%s (%s)" % (os.path.splitext(f)[0], tipo), 0, winreg.REG_SZ,
                                  os.path.join(dest, f))
    return n


def union_packs(hacer):
    """%LOCALAPPDATA%/TrailerAutomatico/packs -> PROGRAMA/plugins (si no esta)."""
    j = os.path.join(L, "TrailerAutomatico", "packs")
    p = os.path.join(PROGRAMA, "plugins")
    if os.path.exists(j) or not os.path.isdir(p):
        return False
    if hacer:
        os.makedirs(os.path.dirname(j), exist_ok=True)
        subprocess.run(["cmd", "/c", "mklink", "/J", j, p], capture_output=True)
    return True


def main():
    hacer = "--hacer" in sys.argv
    if not os.path.isdir(RESPALDO):
        print("No hay respaldo en %s" % RESPALDO)
        return
    print("%s desde %s" % ("RESTAURANDO" if hacer else "PRUEBA (sin --hacer no copia nada)", RESPALDO))
    total = 0
    for rel, destino in DESTINOS:
        o = os.path.join(RESPALDO, rel)
        if not os.path.isdir(o):
            continue
        n, b = copiar(o, destino, hacer)
        total += b
        print("  %-32s -> %s: %d archivos, %.2f GB" % (rel, destino, n, b / 1e9))
    print("  fuentes por instalar: %d" % fuentes(hacer))
    print("  union packs -> plugins: %s" % ("hecha" if union_packs(hacer) else "ya estaba o no hace falta"))
    print("Total: %.2f GB%s" % (total / 1e9, "" if hacer else " (prueba)"))
    if hacer:
        print("Falta a mano: instalar DaVinci Resolve Studio 21 y abrirlo una vez; el programa (3 INSTALADORES); "
              "y «uv tool install earshot» si el oido no arranca.")


if __name__ == "__main__":
    main()
