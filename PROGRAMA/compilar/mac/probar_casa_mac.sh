#!/bin/bash
# Tráiler automático · CINEMA PRODUCTIONS
# compilar/mac/probar_casa_mac.sh - (30-dic, la persona: «que de verdad tenga todo en esa carpeta donde lo instale, todo») EN UNA MAC (la usa GitHub Actions,
# «Probar instalador Mac»): instala en una carpeta elegida, con espacios y tildes, y comprueba que el programa abre, que TODO queda dentro, qué escribe
# fuera, que la segunda vez no pregunta, que sigue funcionando si la persona mueve la carpeta, y que no deja instalar donde no se puede.
set -u
export LANG=en_US.UTF-8 LC_ALL=en_US.UTF-8        # (VISTO: sin esto, pgrep, grep y find no reconocen la ñ de la carpeta y todo «fallaba»)
AQUI="$(cd "$(dirname "$0")" && pwd)"
BASE="$(cd "$AQUI/../../.." && pwd)"
SAL="${GITHUB_WORKSPACE:-$BASE}/prueba/casa"
mkdir -p "$SAL"; : > "$SAL/resultado.txt"
MAL=0
ok() { echo "OK     $1" | tee -a "$SAL/resultado.txt"; }
falla() { echo "FALLA  $1" | tee -a "$SAL/resultado.txt"; MAL=1; }
foto() { screencapture -x "$SAL/$1.png" 2>/dev/null || true; }
INSTALADOR="Instalar Trailer automatico.app"
NOMBRE="TrailerAutomatico.app"
VIEJOS="$HOME/Library/Application Support/TrailerAutomatico"
ETQ="com.cinemaproductions.trailerautomatico.actualizar"
C="$HOME/Mis programas ñandú/TrailerAutomatico"
DMG="$(ls "$BASE/INSTALADORES/Mac/"*.dmg 2>/dev/null | head -1)"
[ -f "$DMG" ] || { falla "no hay .dmg en INSTALADORES/Mac"; exit 1; }

# ---- 0. una Mac limpia
pkill -f "$NOMBRE/Contents/MacOS/TrailerAutomatico" 2>/dev/null; sleep 2
launchctl bootout "gui/$(id -u)" "$HOME/Library/LaunchAgents/$ETQ.plist" 2>/dev/null
sudo rm -rf "/Applications/$NOMBRE" "$HOME/Applications/$NOMBRE" "$VIEJOS" /Users/Shared/TrailerAutomatico "$HOME/.trailer_automatico" "$HOME/Library/LaunchAgents/$ETQ.plist" \
    "$HOME/Library/Logs/TrailerAutomatico_actualizar.log" "$(dirname "$C")" "$HOME/Movies/PROXIES TRAILER AUTOMATICO" "$HOME/Otro sitio"      # (lo que dejó la prueba de «donde siempre»)
M="$(hdiutil attach "$DMG" -nobrowse -noverify | awk -F'\t' '/\/Volumes\//{print $NF}' | tail -1 | sed 's/[[:space:]]*$//')"
INST="$M/$INSTALADOR/Contents/MacOS/instalar"
[ -x "$INST" ] || { falla "no está el instalador en '$M'"; exit 1; }

# ---- 1. dónde se puede y dónde no
prueba_sitio() { R="$("$INST" --probar-sitio "$1" 2>/dev/null)"; case "$R" in $2) ok "sitio: $3 -> $R";; *) falla "sitio: $3 -> «${R}» (se esperaba $2)";; esac; }
prueba_sitio "$C" "bien" "una carpeta nueva con espacios y ñ"
prueba_sitio "$HOME/Desktop/TrailerAutomatico" "*Escritorio*" "el Escritorio"
prueba_sitio "$HOME/Documents/TrailerAutomatico" "*Documentos*" "Documentos"
prueba_sitio "$M/TrailerAutomatico" "*no deja escribir*" "un disco de solo lectura"
prueba_sitio "/System/TrailerAutomatico" "*no se puede escribir*" "una carpeta del sistema"
mkdir -p "$HOME/Ocupada/TrailerAutomatico"; echo hola > "$HOME/Ocupada/TrailerAutomatico/mio.txt"
prueba_sitio "$HOME/Ocupada/TrailerAutomatico" "*otra cosa*" "una carpeta con cosas de la persona"
if hdiutil create -size 40m -fs ExFAT -volname MEMORIA "$SAL/mem.dmg" -quiet 2>/dev/null && hdiutil attach "$SAL/mem.dmg" -nobrowse -quiet; then
    prueba_sitio "/Volumes/MEMORIA/TrailerAutomatico" "*exFAT*" "una memoria exFAT"
    hdiutil detach /Volumes/MEMORIA -quiet -force; fi
rm -rf "$SAL/mem.dmg" "$HOME/Ocupada"

# ---- 2. la ventana que pregunta (solo se mira)
"$INST" --demo-donde & P=$!; sleep 6; foto 1_donde; kill $P 2>/dev/null

# ---- 3. se instala en la carpeta elegida
touch "$SAL/desde"; sleep 1; INI=$(date +%s)
open "$M/$INSTALADOR" --args --casa "$C"
sleep 8; foto 2_instalando
for i in $(seq 1 300); do pgrep -f "$INSTALADOR/Contents/MacOS/instalar" >/dev/null || break; sleep 1; done
pgrep -f "$INSTALADOR/Contents/MacOS/instalar" >/dev/null && falla "el instalador sigue abierto a los 5 minutos" || ok "el instalador terminó en $(( $(date +%s) - INI )) s"
[ -x "$C/Programa/$NOMBRE/Contents/MacOS/TrailerAutomatico" ] && ok "el programa está en la carpeta" || falla "el programa no está en $C/Programa"
[ -f "$C/TrailerAutomatico.casa" ] && ok "la carpeta tiene su marca" || falla "falta la marca"
[ -d "/Applications/$NOMBRE" ] && falla "también dejó uno en Aplicaciones" || ok "nada en Aplicaciones"
for i in $(seq 1 60); do pgrep -f "$NOMBRE/Contents/MacOS/TrailerAutomatico\$" >/dev/null && break; sleep 1; done
pgrep -f "$NOMBRE/Contents/MacOS/TrailerAutomatico\$" >/dev/null && ok "se abrió solo desde su carpeta" || falla "no se abrió"
sleep 40; foto 3_abierto
V="$(/usr/libexec/PlistBuddy -c 'Print CFBundleShortVersionString' "$C/Programa/$NOMBRE/Contents/Info.plist" 2>/dev/null)"
[ -n "$V" ] && [ "$(tr -d '[:space:]' < "$C/Datos/instalado.txt" 2>/dev/null)" = "$V" ] && ok "su primer arranque quedó hecho ($V)" || falla "instalado.txt no dice $V"
R="$C/Datos/registro/registro.log"
grep -q "datos: $C/Datos" "$R" 2>/dev/null && ok "el programa sabe cuál es su carpeta" || falla "el registro no dice su carpeta: $(grep 'datos: ' "$R" 2>/dev/null | tail -1)"
grep -E "ERROR|Traceback" "$R" 2>/dev/null | head -5 > "$SAL/errores.txt"; [ -s "$SAL/errores.txt" ] && falla "hay errores en el registro: $(head -1 "$SAL/errores.txt" | cut -c1-160)" || ok "sin errores en el registro"
cp "$R" "$SAL/registro.log" 2>/dev/null; cp "$C/Datos/registro/instalador_mac.log" "$SAL/" 2>/dev/null

# ---- 4. qué quedó FUERA
for d in "$VIEJOS" /Users/Shared/TrailerAutomatico "$HOME/.trailer_automatico" "$HOME/Library/Logs/TrailerAutomatico_actualizar.log" "$HOME/Movies/PROXIES TRAILER AUTOMATICO" "$HOME/Desktop"/EVENTO*; do
    [ -e "$d" ] && falla "quedó fuera: $d" ; done
find "$HOME" /Users/Shared /Applications -newer "$SAL/desde" \( -type f -o -type l \) -not -path "$C/*" -not -path "$SAL/*" -not -path "$BASE/*" 2>/dev/null \
    | grep -iE "trailer|cinemaproductions" | grep -v "/TrailerAutomatico/" > "$SAL/fuera.txt"
H="$(ls -d "$HOME"/Mis\ programas* | wc -l | tr -d ' ')"
[ "$H" = 1 ] && ok "una sola carpeta, con su ñ y su tilde" || falla "hay $H carpetas «Mis programas…»: $(ls -d "$HOME"/Mis\ programas* | tr '\n' ' ')"
# lo que macOS exige que viva en su sitio: el aviso de las actualizaciones, los ajustes de la ventana y las letras que lee DaVinci
grep -vE "/Library/(LaunchAgents|Preferences|Saved Application State|Fonts|HTTPStorages|Caches|WebKit)/|/DiagnosticReports/" "$SAL/fuera.txt" > "$SAL/fuera_mal.txt"
[ -s "$SAL/fuera_mal.txt" ] && falla "escribió fuera: $(head -3 "$SAL/fuera_mal.txt" | tr '\n' ' ')" || ok "NADA FUERA (lo de macOS: $(wc -l < "$SAL/fuera.txt" | tr -d ' ') archivos)"
( cd "$C" && du -sm * 2>/dev/null; echo; ls Datos ) > "$SAL/la_carpeta.txt"; cat "$SAL/la_carpeta.txt"

# ---- 5. la segunda vez no pregunta: abre el que ya está
pkill -f "$NOMBRE/Contents/MacOS/TrailerAutomatico" 2>/dev/null; sleep 4
M="$(hdiutil attach "$DMG" -nobrowse -noverify | awk -F'\t' '/\/Volumes\//{print $NF}' | tail -1 | sed 's/[[:space:]]*$//')"
open "$M/$INSTALADOR"
for i in $(seq 1 60); do pgrep -f "$NOMBRE/Contents/MacOS/TrailerAutomatico\$" >/dev/null && break; sleep 1; done
pgrep -f "$NOMBRE/Contents/MacOS/TrailerAutomatico\$" >/dev/null && ok "segunda vez: encuentra la carpeta sin preguntar" || falla "segunda vez: no la encontró"
foto 4_segunda_vez; pkill -f "$INSTALADOR/Contents/MacOS/instalar" 2>/dev/null

# ---- 6. la persona mueve la carpeta
pkill -f "$NOMBRE/Contents/MacOS/TrailerAutomatico" 2>/dev/null; sleep 5
N="$HOME/Otro sitio/TrailerAutomatico"; mkdir -p "$(dirname "$N")"; mv "$C" "$N"
open "$N/Programa/$NOMBRE"; sleep 45; foto 5_movida
grep -q "datos: $N/Datos" "$N/Datos/registro/registro.log" 2>/dev/null && ok "movida la carpeta, abre y usa la nueva" || falla "movida la carpeta, no la reconoce"
grep -c "$C" "$HOME/Library/LaunchAgents/$ETQ.plist" 2>/dev/null | grep -q "^0$" && ok "el servicio de actualizaciones apunta a la nueva" || falla "el servicio de actualizaciones sigue apuntando a la de antes"
[ -e "$VIEJOS" ] && falla "al moverla, volvió a escribir donde siempre" || ok "y sigue sin escribir fuera"
pkill -f "$NOMBRE/Contents/MacOS/TrailerAutomatico" 2>/dev/null
echo; [ $MAL = 0 ] && echo "TODO BIEN" || echo "CON FALLAS"
exit $MAL
