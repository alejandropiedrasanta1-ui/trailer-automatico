#!/bin/bash
# ============================================================================
# Tráiler automático · CINEMA PRODUCTIONS
# compilar/mac/probar_arrastrar.sh — prueba EN UNA MAC el disco de «Arrástralo a Aplicaciones» (desde la 1.5.2, como CineCaptions):
#   0. (PROBAR_VIEJAS=1) una Mac que instalo con el .pkg publicado: el paquete OCULTO del disco nuevo la actualiza (lo instala
#      su servicio de root con `installer`), y despues se desinstala todo para seguir con la Mac limpia;
#   1. el disco: la app, el enlace a Aplicaciones, el paquete oculto y el fondo; captura de la ventana;
#   2. «arrastrar»: se copia la app a /Applications como la persona (SIN sudo: no pide contrasena) y se abre; o, en el disco de
#      «Doble clic para instalar» (desde la 1.5.7), doble clic en el instalador: copia, Dock, primer arranque, abre el programa,
#      se cierra y expulsa el disco; la segunda vez solo abre el programa;
#   3. primer arranque: lo que hacia el instalador lo hace el programa (musica aparte, fuentes, servicio de actualizaciones
#      del usuario cargado, sin servicio de root);
#   4. actualizacion sin contrasena: el servicio del usuario atiende un pedido y `--tarea instalar_dmg` reemplaza la app;
#   5. (PROBAR_ACTUALIZACION=1) con una version vieja, el servicio la actualiza solo a la publicada;
#   6. (PROBAR_EXTRA=1) autoprueba, el servicio lee la version publicada y desinstalar sin dejar nada.
# La llama probar_instalacion.sh cuando el .dmg trae la app. Deja capturas y registros en prueba/ (Artifact).
# ============================================================================
set -u
AQUI="$(cd "$(dirname "$0")" && pwd)"
BASE="$(cd "$AQUI/../../.." && pwd)"
SAL="${GITHUB_WORKSPACE:-$BASE}/prueba"
mkdir -p "$SAL"
MAL=0
ok() { echo "OK     $1" | tee -a "$SAL/resultado.txt"; }
falla() { echo "FALLA  $1" | tee -a "$SAL/resultado.txt"; MAL=1; }
nota() { echo "NOTA   $1" | tee -a "$SAL/resultado.txt"; }
foto() { screencapture -x "$SAL/$1.png" 2>/dev/null || true; }
APP="/Applications/TrailerAutomatico.app"
BIN="$APP/Contents/MacOS/TrailerAutomatico"
ETQ="com.cinemaproductions.trailerautomatico.actualizar"
AGENTE="$HOME/Library/LaunchAgents/$ETQ.plist"
DATOS="$HOME/Library/Application Support/TrailerAutomatico"
OCULTO=".Actualizar Trailer automatico.pkg"
INSTALADOR="Instalar Trailer automatico.app"
# la app en el disco: en la raiz (arrastrar) o dentro del instalador (doble clic para instalar, desde la 1.5.7)
# (en este va COMPRIMIDA, Resources/TrailerAutomatico.zip: la version es la del Info.plist del instalador)
tiene_app() { [ -d "$1/TrailerAutomatico.app" ] || [ -f "$1/$INSTALADOR/Contents/Resources/TrailerAutomatico.zip" ]; }
ver_disco() {
    if [ -d "$1/TrailerAutomatico.app" ]; then VER_TXT "$1/TrailerAutomatico.app"
    else /usr/libexec/PlistBuddy -c 'Print :CFBundleShortVersionString' "$1/$INSTALADOR/Contents/Info.plist" 2>/dev/null | tr -d ' \r\n'; fi
}
# si el instalador se cayo: el informe de macOS (DiagnosticReports/instalar-*.ips) con el motivo y las primeras funciones
informe_fallo() {
    for f in "$HOME"/Library/Logs/DiagnosticReports/instalar*.ips; do
        [ -f "$f" ] && [ "$(stat -f%m "$f")" -ge "$1" ] || continue
        cp "$f" "$SAL/"
        falla "el instalador se cayo: $(python3 - "$f" <<'PY'
import json, sys
crudo = open(sys.argv[1], encoding="utf-8", errors="replace").read().split("\n", 1)
b = json.loads(crudo[1]) if len(crudo) > 1 else {}
e = b.get("exception", {})
asi = " ".join(" ".join(v) if isinstance(v, list) else str(v) for v in b.get("asi", {}).values())[:300]
imgs = b.get("usedImages", [])
hilos = [t for t in b.get("threads", []) if t.get("triggered")]
fr = []
for x in (hilos[0].get("frames", []) if hilos else [])[:10]:
    im = imgs[x["imageIndex"]].get("name", "?") if "imageIndex" in x and x["imageIndex"] < len(imgs) else "?"
    fr.append("%s:%s" % (im, x.get("symbol", "?")))
print(e.get("type"), e.get("signal"), "|", asi, "|", " < ".join(fr))
PY
)"
    done
}
VER_TXT() { cat "$(find "$1" -name version.txt 2>/dev/null | head -1)" 2>/dev/null | tr -d ' \r\n'; }
montar() { hdiutil attach "$1" -noverify ${2:-} | awk -F'\t' '/\/Volumes\//{print $NF}' | tail -1 | sed 's/[[:space:]]*$//'; }
# (25-dic) la app instalada, con un guion dentro (guion_actualizar.py) que contesta «Actualizar» a su aviso; lo demas lo hace el programa: baja la
# nueva, se cierra, el servicio la instala y lo vuelve a abrir. $1 = de quien es el boton
con_el_boton() {
    local Q="$1" DE P T INI C
    C="$SAL/$(echo "$1" | tr -c 'a-zA-Z0-9.\n' '_')"
    DE="$(VER_TXT "$APP")"
    cp "$(dirname "$0")/guion_actualizar.py" "$APP/Contents/Frameworks/medir_fluidez.py"
    codesign --force --deep --sign - "$APP" >/dev/null 2>&1
    INI=$(date +%s)
    TRAILER_MEDIR_FLUIDEZ="$C" "$BIN" > "$C.txt" 2>&1 &
    P=$!
    for i in $(seq 1 150); do
        [ "$(VER_TXT "$APP")" = "$PUBLICADA" ] && [ ! -e "$APP.nuevo" ] && [ ! -e "$APP.viejo" ] && ! kill -0 $P 2>/dev/null && pgrep -f "$BIN" >/dev/null && break
        sleep 2
    done
    T=$(( $(date +%s) - INI ))
    cp "$DATOS/actualizacion/fondo.log" "$C.fondo.log" 2>/dev/null
    grep -q "Actualizar" "$C/avisos.txt" 2>/dev/null && ok "$Q: el programa avisa de la $PUBLICADA y se pulsa «Actualizar»" \
        || falla "$Q: el programa no aviso de la version nueva: $(tail -1 "$C/avisos.txt" 2>/dev/null | cut -c1-140)"
    kill -0 $P 2>/dev/null && falla "$Q: el programa sigue abierto, no se cerro para actualizarse" || ok "$Q: el programa se cierra solo"
    [ "$(VER_TXT "$APP")" = "$PUBLICADA" ] && ok "$Q: actualizada de la $DE a la $PUBLICADA (en $T s desde que se abre, sin contrasena)" \
        || falla "$Q: no se actualizo (sigue en $(VER_TXT "$APP")): $(tail -1 "$C.fondo.log" 2>/dev/null | cut -c1-140)"
    codesign -v --deep "$APP" 2>/dev/null && ok "$Q: la firma de la app verifica" || falla "$Q: la firma de la app no verifica"
    sleep 15; foto "4_$(basename "$C")"
    pgrep -f "$BIN" >/dev/null && ok "$Q: el programa se volvio a abrir solo" || falla "$Q: el programa no se volvio a abrir"
    grep -q "Ana y Jose (cliente)" "$EST" 2>/dev/null && grep -q "no se borra" "$CAN" 2>/dev/null && ok "$Q: siguen su evento y su cancion" || falla "$Q: se perdio algo de la persona"
    pkill -f "$BIN" 2>/dev/null; sleep 4
}
# (25-dic) con otra direccion (pruebas_equipos.yml, «manifiesto») el cliente se actualiza a una compilacion sin publicar, servida desde aqui
DE_SIEMPRE="https://github.com/alejandropiedrasanta1-ui/trailer-automatico-releases/releases/latest/download/version.json"
PUBLICADA_JSON="${PUBLICADA_JSON:-$DE_SIEMPRE}"

DMG="$(ls "$BASE/INSTALADORES/Mac/"*.dmg 2>/dev/null | head -1)"
[ -f "$DMG" ] || { falla "no hay .dmg en INSTALADORES/Mac"; exit 1; }
echo "dmg: $DMG"
COMPLETO=1; case "$(basename "$DMG")" in Actualizar_*) COMPLETO=0 ;; esac     # el publico no trae musica

# ---- 0. una Mac que instalo con el .pkg publicado se actualiza con el paquete oculto del disco nuevo
#      PROBAR_VIEJAS=1: la version publicada ahora mismo.  PROBAR_VIEJAS=1.5.1: ESA version (su .dmg sigue en su release); si es
#      mas vieja que la publicada, se deja que su servicio de root se actualice SOLO (la prueba de verdad de las Mac de antes).
if [ "${PROBAR_VIEJAS:-0}" != 0 ]; then
    CLAVE="mac_arm64"; ARQ_N="AppleSilicon"; [ "$(uname -m)" = "x86_64" ] && { CLAVE="mac_x86_64"; ARQ_N="Intel"; }
    PUBLICADA="$(curl -sL "$PUBLICADA_JSON" | python3 -c 'import json,sys; print(json.load(sys.stdin)["estable"]["version"])' 2>/dev/null)"
    if [ "$PROBAR_VIEJAS" = 1 ]; then
        URL="$(curl -sL "$PUBLICADA_JSON" | python3 -c "import json,sys; print(json.load(sys.stdin)['estable']['archivos']['$CLAVE']['url'])" 2>/dev/null)"
    else
        URL="https://github.com/alejandropiedrasanta1-ui/trailer-automatico-releases/releases/download/v$PROBAR_VIEJAS/Actualizar_Trailer_automatico_Mac_${ARQ_N}_$PROBAR_VIEJAS.dmg"
    fi
    VIEJO="$SAL/publicado.dmg"
    curl -sL "$URL" -o "$VIEJO"
    M0="$(montar "$VIEJO" -nobrowse)"
    PKG0="$(ls "$M0"/*.pkg 2>/dev/null | head -1)"
    if [ -n "$PKG0" ]; then
        touch /Users/Shared/.trailer_prueba 2>/dev/null
        sudo mkdir -p /Users/Shared/TrailerAutomatico && sudo touch /Users/Shared/TrailerAutomatico/.sin_abrir
        sudo installer -pkg "$PKG0" -target / > "$SAL/viejo_installer.txt" 2>&1
        hdiutil detach "$M0" -quiet 2>/dev/null
        V0="$(VER_TXT "$APP")"
        [ -n "$V0" ] && ok "Mac con la version publicada $V0 instalada con su .pkg (servicio de root)" || falla "no se instalo la publicada"
        sudo launchctl print "system/$ETQ" >/dev/null 2>&1 && ok "tiene el servicio de root de antes" || nota "sin servicio de root"
        if [ -n "$V0" ] && [ -n "$PUBLICADA" ] && [ "$V0" != "$PUBLICADA" ]; then
            # la prueba de verdad: su servicio de root (el codigo VIEJO) baja la publicada, que ya es un disco de arrastrar,
            # y la instala con el paquete oculto, sin contrasena
            pkill -f "$BIN" 2>/dev/null; sleep 4
            sudo rm -f "/Library/Application Support/TrailerAutomatico/actualizar/fondo.json"
            sudo launchctl kickstart -k "system/$ETQ"
            INI=$(date +%s); V="$V0"
            for i in $(seq 1 300); do V="$(VER_TXT "$APP")"; [ -n "$V" ] && [ "$V" != "$V0" ] && [ ! -e "$APP.nuevo" ] && break; sleep 2; done
            sleep 8
            sudo cat "/Library/Application Support/TrailerAutomatico/actualizar/fondo.log" > "$SAL/viejas_fondo.log" 2>/dev/null
            [ "$V" = "$PUBLICADA" ] && ok "la Mac de antes se actualizo SOLA de $V0 a $V con su servicio de root (en $(( $(date +%s) - INI )) s, sin contrasena)" \
                || falla "la Mac de antes no se actualizo (sigue en $V, publicada $PUBLICADA): $(tail -1 "$SAL/viejas_fondo.log" 2>/dev/null | cut -c1-150)"
            [ "$(stat -f%Su "$APP")" = "root" ] && ok "la app sigue siendo del sistema (root)" || falla "la app quedo de $(stat -f%Su "$APP")"
            sudo launchctl print "system/$ETQ" >/dev/null 2>&1 && ok "su servicio de root sigue cargado" || falla "se perdio el servicio de root"
            [ -f "$AGENTE" ] && falla "se creo ademas un servicio del usuario (no debia)" || ok "no se creo un segundo servicio"
        fi
        M1="$(montar "$DMG" -nobrowse)"
        # lo mismo que hace su servicio de root: el primer *.pkg del disco, con installer
        sudo touch /Users/Shared/TrailerAutomatico/.sin_abrir
        sudo installer -pkg "$M1/$OCULTO" -target / > "$SAL/oculto_installer.txt" 2>&1 \
            && ok "el paquete oculto se instalo con installer (como lo hace el servicio de root)" \
            || falla "el paquete oculto fallo: $(tail -3 "$SAL/oculto_installer.txt" | tr '\n' ' ')"
        V1="$(VER_TXT "$APP")"; VN="$(ver_disco "$M1")"
        [ "$V1" = "$VN" ] && ok "la Mac ya instalada quedo en la version del disco nuevo ($V0 -> $V1)" || falla "sigue en $V1 (el disco trae $VN)"
        [ "$(stat -f%Su "$APP")" = "root" ] && ok "la app sigue siendo del sistema (root): su servicio la seguira actualizando" \
            || falla "la app quedo de $(stat -f%Su "$APP")"
        "$BIN" --tarea verificar "$SAL/viejas_autoprueba.txt" >/dev/null 2>&1
        case "$(tail -1 "$SAL/viejas_autoprueba.txt" 2>/dev/null)" in OK*) ok "la app actualizada arranca (autoprueba completa)" ;; *) falla "la app actualizada no pasa la autoprueba" ;; esac
        hdiutil detach "$M1" -quiet 2>/dev/null
        # se deja la Mac limpia para la prueba de arrastrar
        pkill -f "$BIN" 2>/dev/null
        sudo launchctl bootout "system/$ETQ" >/dev/null 2>&1
        sudo rm -f "/Library/LaunchDaemons/$ETQ.plist"
        sudo rm -rf "$APP" "/Library/Application Support/TrailerAutomatico" /Users/Shared/TrailerAutomatico "$DATOS"
        sudo pkgutil --forget com.cinemaproductions.trailerautomatico >/dev/null 2>&1
    else
        hdiutil detach "$M0" -quiet 2>/dev/null
        nota "la version publicada ya es de arrastrar: no hay Mac «de antes» que probar"
    fi
fi

# ---- 1. el disco
MONTAJE="$(montar "$DMG")"
tiene_app "$MONTAJE" || { falla "el disco no trae la app"; ls -la "$MONTAJE"; exit 1; }
ok "disco montado en $MONTAJE con la app"
[ -f "$MONTAJE/$OCULTO" ] && ok "trae el paquete oculto para las Mac ya instaladas" || falla "falta el paquete oculto"
VISIBLES="$(ls "$MONTAJE" | tr '\n' '|')"
if [ -d "$MONTAJE/$INSTALADOR" ]; then
    MODO=instalador
    [ "$VISIBLES" = "$INSTALADOR|" ] && ok "a la vista solo esta «Instalar Trailer automatico» (doble clic para instalar)" || falla "a la vista hay: $VISIBLES"
    FIRMA="$(codesign -v --deep "$MONTAJE/$INSTALADOR" 2>&1)" && ok "el instalador esta firmado" \
        || falla "la firma del instalador no se verifica: $(echo "$FIRMA" | tail -1 | cut -c1-160)"
else
    MODO=arrastrar
    [ "$(readlink "$MONTAJE/Aplicaciones" 2>/dev/null)" = "/Applications" ] && ok "trae el enlace a Aplicaciones" || falla "falta el enlace a Aplicaciones"
    [ "$VISIBLES" = "Aplicaciones|TrailerAutomatico.app|" ] && ok "a la vista solo estan el programa y Aplicaciones" || falla "a la vista hay: $VISIBLES"
fi
[ -n "$(find "$MONTAJE" -maxdepth 2 -name '*.tiff' 2>/dev/null | head -1)" ] && ok "trae el fondo de la ventana" || nota "no veo el fondo (disco sencillo, sin fondo)"
open "$MONTAJE"; sleep 6
foto "1_disco_$MODO"
VN="$(ver_disco "$MONTAJE")"

VIGIA=""
if swiftc -O "$(dirname "$0")/vigia_cuadros.swift" -o "$SAL/vigia" 2> "$SAL/vigia.txt"; then
    "$SAL/vigia" 900 "$SAL/cuadros" & VIGIA=$!
else nota "sin swiftc no se vigila si macOS pregunta algo al abrir: $(tail -1 "$SAL/vigia.txt" | cut -c1-120)"; fi

if [ "$MODO" = instalador ]; then
    # ---- 2. doble clic en «Instalar Trailer automatico», como la persona: la ventana copia, fija en el Dock, prepara y abre
    INI=$(date +%s)
    open "$MONTAJE/$INSTALADOR" --args --donde-siempre            # (30-dic: sin eso, en una Mac limpia pregunta la carpeta: probar_casa_mac.sh)
    for s in 2 5 9 15; do                                  # capturas de la ventana mientras instala
        while [ $(( $(date +%s) - INI )) -lt $s ]; do sleep 0.5; done
        foto "2_instalador_${s}s"
    done
    for i in $(seq 1 240); do pgrep -f "$INSTALADOR/Contents/MacOS/instalar" >/dev/null || break; sleep 1; done
    SEG=$(( $(date +%s) - INI ))
    sleep 3
    foto 3_instalador_termino
    cp "$DATOS/registro/instalador_mac.log" "$SAL/instalador_mac.log" 2>/dev/null
    informe_fallo "$INI"
    pgrep -f "$INSTALADOR/Contents/MacOS/instalar" >/dev/null && falla "el instalador sigue abierto despues de 4 minutos" \
        || ok "el instalador termino y se cerro solo (en $SEG s, sin contrasena)"
    grep -q "listo:" "$SAL/instalador_mac.log" 2>/dev/null && ok "registro del instalador: $(grep -m1 'tarea instalar' "$SAL/instalador_mac.log" | cut -c22-160)" \
        || falla "el instalador no termino bien: $(grep -m1 -E 'ERROR|AVISO' "$SAL/instalador_mac.log" 2>/dev/null | cut -c22-180)"
    grep -q "AVISO" "$SAL/instalador_mac.log" 2>/dev/null && nota "avisos: $(grep 'AVISO' "$SAL/instalador_mac.log" | cut -c22-160 | tr '\n' ' ')"
    [ -x "$BIN" ] && ok "la app quedo en Aplicaciones ($(VER_TXT "$APP"))" || falla "no esta $APP"
    [ "$(stat -f%Su "$APP")" = "$(id -un)" ] && ok "la app es del usuario (se podra actualizar sin contrasena)" || falla "la app es de $(stat -f%Su "$APP")"
    xattr -p com.apple.quarantine "$APP" >/dev/null 2>&1 && falla "la app quedo en cuarentena" || ok "la app no quedo en cuarentena"
    FIRMA_APP="$(codesign -v --deep "$APP" 2>&1)" && ok "la firma de la app instalada verifica (descomprimida del .zip)" \
        || falla "la firma de la app instalada no verifica: $(echo "$FIRMA_APP" | tail -1 | cut -c1-160)"
    defaults read com.apple.dock persistent-apps 2>/dev/null | grep -q "TrailerAutomatico.app" && ok "fijada en el Dock" || falla "no quedo en el Dock"
    for i in $(seq 1 30); do pgrep -f "$BIN" >/dev/null && break; sleep 1; done
    pgrep -f "$BIN" >/dev/null && ok "el instalador abrio el programa" || falla "el programa no se abrio al terminar"
    for i in $(seq 1 15); do [ -d "$MONTAJE" ] || break; sleep 1; done
    [ -d "$MONTAJE" ] && falla "el disco no se expulso solo" || ok "el disco se expulso solo"
    [ -d "$MONTAJE" ] && { hdiutil detach "$MONTAJE" -quiet 2>/dev/null || hdiutil detach "$MONTAJE" -force -quiet 2>/dev/null; }
    # segunda vez: con la misma version ya instalada no copia nada: mira si falta alguna IA (la ventana, un momento), abre el programa y se cierra
    pkill -f "$BIN" 2>/dev/null; sleep 3
    M2="$(montar "$DMG")"
    INI=$(date +%s)
    COPIAS=$(grep -c 'copia:' "$DATOS/registro/instalador_mac.log" 2>/dev/null)
    open "$M2/$INSTALADOR"
    for i in $(seq 1 60); do pgrep -f "$BIN\$" >/dev/null && break; sleep 1; done          # («$BIN --tarea …» no cuenta: es el instalador preguntandole)
    pgrep -f "$BIN\$" >/dev/null && ok "segunda vez: abre el programa ya instalado (en $(( $(date +%s) - INI )) s)" || falla "segunda vez: no abrio el programa"
    for i in $(seq 1 15); do pgrep -f "$INSTALADOR/Contents/MacOS/instalar" >/dev/null || break; sleep 1; done
    foto 4_segunda_vez
    pgrep -f "$INSTALADOR/Contents/MacOS/instalar" >/dev/null && falla "segunda vez: el instalador quedo abierto" || ok "segunda vez: el instalador se cierra solo"
    [ "$(grep -c 'copia:' "$DATOS/registro/instalador_mac.log" 2>/dev/null)" = "$COPIAS" ] && ok "segunda vez: no copia el programa otra vez" || falla "segunda vez: copio el programa otra vez"
    hdiutil detach "$M2" -quiet 2>/dev/null || hdiutil detach "$M2" -force -quiet 2>/dev/null
else
# ---- 2. «arrastrar» a Aplicaciones como la persona: sin sudo
INI=$(date +%s)
if ditto "$MONTAJE/TrailerAutomatico.app" "$APP" 2> "$SAL/arrastrar.txt"; then
    ok "la app se copio a Aplicaciones sin contrasena (en $(( $(date +%s) - INI )) s)"
else
    falla "no se pudo copiar a Aplicaciones sin contrasena: $(tail -1 "$SAL/arrastrar.txt")"
fi
[ "$(stat -f%Su "$APP")" = "$(id -un)" ] && ok "la app es del usuario (se podra actualizar sin contrasena)" || falla "la app es de $(stat -f%Su "$APP")"
osascript -e 'tell application "Finder" to close every window' >/dev/null 2>&1
hdiutil detach "$MONTAJE" -quiet 2>/dev/null || hdiutil detach "$MONTAJE" -force -quiet 2>/dev/null
open "$APP"
for i in $(seq 1 60); do pgrep -f "$BIN" >/dev/null && break; sleep 1; done
pgrep -f "$BIN" >/dev/null && ok "el programa abre desde Aplicaciones" || falla "el programa no abrio"
fi

# (25-dic) desde que macOS dice que sirve y desde cual sirve de verdad (minimo_macos.py): si dice menos, en un macOS viejo se cierra sin explicar nada
MINI="$(python3 "$(dirname "$0")/minimo_macos.py" "$APP" 2>&1)"
REAL="$(echo "$MINI" | sed -n 's/^macOS \([0-9.]*\) o mas nuevo.*/\1/p')"
DICE="$(/usr/libexec/PlistBuddy -c 'Print :LSMinimumSystemVersion' "$APP/Contents/Info.plist" 2>/dev/null)"
nota "$(echo "$MINI" | head -1)"
[ -n "$REAL" ] && [ "$DICE" = "$REAL" ] && ok "dice que sirve desde macOS $DICE, y es verdad" \
    || falla "dice que sirve desde macOS $DICE y pide el $REAL:$(echo "$MINI" | sed -n '2,4p' | tr -s ' \n' ' ')"

PIEZAS="$(python3 "$(dirname "$0")/piezas_mac.py" "$APP" 2>&1)" && ok "sus $(echo "$PIEZAS" | head -1 | cut -c1-90)" \
    || falla "le faltan librerias: $(echo "$PIEZAS" | sed -n '2,5p' | tr -s ' \n' ' ' | cut -c1-260)"

# ---- 3. primer arranque: lo que hacia el instalador lo hace el programa
for i in $(seq 1 120); do [ "$(cat "$DATOS/instalado.txt" 2>/dev/null)" = "$VN" ] && break; sleep 2; done
sleep 4
foto 2_programa_abierto
[ "$(cat "$DATOS/instalado.txt" 2>/dev/null)" = "$VN" ] && ok "primer arranque hecho para la $VN: $(tail -1 "$DATOS/instalacion.txt" 2>/dev/null | cut -c1-150)" \
    || falla "el primer arranque no termino ($(tail -1 "$DATOS/instalacion.txt" 2>/dev/null | cut -c1-120))"
# (25-dic) al abrir por primera vez no puede salir ningun cuadro de macOS («quiere controlar System Events», «quiere acceder a tu Escritorio»…):
# el vigia (vigia_cuadros.swift) mira la pantalla desde antes de abrirlo. 25 s mas: el programa mira sus permisos despues de armar la ventana
if [ -n "$VIGIA" ]; then
    sleep 25
    kill "$VIGIA" 2>/dev/null
    if grep -qiE 'tr.{1,4}iler' "$SAL/cuadros/ventanas.txt" 2>/dev/null; then              # (la «á» son 2 o 3 bytes)
        [ -s "$SAL/cuadros/cuadros.txt" ] && falla "al abrir por primera vez sale un cuadro de macOS: $(tr '\n' ' ' < "$SAL/cuadros/cuadros.txt" | cut -c1-120) (cuadros/cuadro.png)" \
            || ok "al abrir por primera vez, macOS no pregunta nada"
    else falla "el vigia de los cuadros no llego a ver la ventana del programa: no se sabe si macOS pregunto algo"; fi
fi
N_AUD=$(ls /Users/Shared/TrailerAutomatico/audio 2>/dev/null | wc -l | tr -d ' ')
if [ $COMPLETO = 1 ]; then
    [ "$N_AUD" -ge 15 ] && ok "musica y efectos guardados aparte ($N_AUD archivos)" || falla "la musica no se guardo aparte ($N_AUD)"
else
    nota "instalador publico (sin musica): $N_AUD archivos de musica"
fi
N_F=$(ls "$HOME/Library/Fonts" 2>/dev/null | grep -ci -E '\.(ttf|otf)$')
[ "$N_F" -ge 5 ] && ok "fuentes de los titulos instaladas ($N_F)" || falla "faltan fuentes en Library/Fonts ($N_F)"
[ -f "$AGENTE" ] && ok "servicio de actualizaciones del usuario creado (LaunchAgent)" || falla "no se creo el servicio del usuario"
launchctl print "gui/$(id -u)/$ETQ" >/dev/null 2>&1 && ok "servicio del usuario cargado" || falla "el servicio del usuario no esta cargado"
grep -q "$BIN" "$AGENTE" 2>/dev/null && ok "el servicio apunta a la app de Aplicaciones" || falla "el servicio apunta a otro lado"
[ -f "/Library/LaunchDaemons/$ETQ.plist" ] && falla "se creo un servicio de root (no debia)" || ok "sin servicio de root: nada pidio contrasena"
REG="$DATOS/registro/registro.log"
cp "$REG" "$SAL/registro.log" 2>/dev/null
if grep -qE "Traceback|ERROR " "$REG" 2>/dev/null; then falla "errores en el registro: $(grep -m1 -E 'Traceback|ERROR ' "$REG" | cut -c1-160)"
else ok "registro sin errores"; fi
# (25-dic) y tampoco pide permisos el programa. En una Mac de verdad puede faltar «Acceso total al disco»; en las de GitHub no se puede saber
case "$(grep -m1 -oE 'Permisos: (faltan .*|no falta ninguno)' "$REG" 2>/dev/null)" in
    "Permisos: no falta ninguno") ok "al abrir por primera vez, el programa no pide ningun permiso" ;;
    "") nota "esta version no apunta que permisos pide al abrir" ;;
    *) falla "al abrir por primera vez, el programa pide: $(grep -m1 -oE 'Permisos: faltan .*' "$REG" | cut -c19-160)" ;;
esac

# ---- 4. actualizacion sin contrasena (con una version vieja, no: ese pedido la actualiza DE VERDAD y, a la vez, esta prueba reemplazaba la
#      misma app; 25-dic, VISTO en macOS 15: las dos copias se pisaban y el servicio no volvia a intentar en 6 h. Con la vieja, el paso 5)
pkill -f "$BIN" 2>/dev/null; sleep 4
mkdir -p "$DATOS/actualizacion/pedidos"
if [ "${PROBAR_ACTUALIZACION:-0}" != 1 ]; then
echo '{"dmg": "", "reabrir": false, "pid": 0}' > "$DATOS/actualizacion/pedidos/pedido_prueba.json"
for i in $(seq 1 45); do [ -z "$(ls -A "$DATOS/actualizacion/pedidos" 2>/dev/null)" ] && break; sleep 2; done
cp "$DATOS/actualizacion/fondo.log" "$SAL/fondo_usuario.log" 2>/dev/null
[ -z "$(ls -A "$DATOS/actualizacion/pedidos" 2>/dev/null)" ] && ok "el servicio del usuario atiende los pedidos del programa: $(tail -1 "$SAL/fondo_usuario.log" 2>/dev/null | cut -c21-110)" \
    || falla "el servicio no atendio el pedido"
I0="$(stat -f%i "$APP")"
INI=$(date +%s)
"$BIN" --tarea instalar_dmg "$DMG" > "$SAL/instalar_dmg.txt" 2>&1
COD=$?
I1="$(stat -f%i "$APP" 2>/dev/null)"
if [ $COD = 0 ] && [ -n "$I1" ] && [ "$I1" != "$I0" ] && [ "$(VER_TXT "$APP")" = "$VN" ]; then
    ok "la app se reemplazo con la del disco sin contrasena (en $(( $(date +%s) - INI )) s)"
else
    falla "no se reemplazo la app (codigo $COD): $(tail -2 "$SAL/instalar_dmg.txt" | tr '\n' ' ' | cut -c1-200)"
fi
[ ! -e "$APP.nuevo" ] && [ ! -e "$APP.viejo" ] && ok "no quedaron copias a medias" || falla "quedaron restos (.nuevo / .viejo)"
SIN_M=0; [ $COMPLETO = 1 ] || SIN_M=1      # (7-dic) el publico no trae musica: como en probar_instalacion.sh
TRAILER_SIN_MUSICA=$SIN_M "$BIN" --tarea verificar "$SAL/autoprueba_reemplazada.txt" >/dev/null 2>&1
case "$(tail -1 "$SAL/autoprueba_reemplazada.txt" 2>/dev/null)" in OK*) ok "la app reemplazada arranca (autoprueba completa)" ;; *) falla "la app reemplazada no pasa la autoprueba" ;; esac
[ $COMPLETO = 1 ] && { N2=$(ls /Users/Shared/TrailerAutomatico/audio 2>/dev/null | wc -l | tr -d ' '); [ "$N2" -ge 15 ] && ok "la musica sigue despues de reemplazar ($N2)" || falla "se perdio la musica ($N2)"; }
fi

# ---- 5. con una version vieja, el servicio la actualiza solo a la publicada
if [ "${PROBAR_ACTUALIZACION:-0}" = 1 ]; then
    V0="$(VER_TXT "$APP")"
    PUBLICADA="$(curl -sL "$PUBLICADA_JSON" | python3 -c 'import json,sys; print(json.load(sys.stdin)["estable"]["version"])' 2>/dev/null)"
    echo "instalada $V0 · publicada $PUBLICADA"
    # (25-dic) lo de la persona: un evento suyo y un archivo, que la version nueva no puede tocar
    EST="$DATOS/analisis/estado_programa.json"
    mkdir -p "$DATOS/analisis" "$DATOS/trabajo"
    python3 -c 'import json, os, sys
p = sys.argv[1]
d = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
d["nombre_xv"] = "Ana y Jose (cliente)"
json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False)' "$EST"
    echo "no se toca" > "$DATOS/trabajo/de la persona.txt"
    if [ "$PUBLICADA_JSON" != "$DE_SIEMPRE" ]; then
        python3 -c 'import json, os, sys
p, url = sys.argv[1:3]
d = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
d["url_actualizaciones"] = url
json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False)' "$DATOS/config.json" "$PUBLICADA_JSON"
        nota "la $PUBLICADA se sirve desde este equipo: no esta publicada"
    fi
    # su cancion, dentro de la app vieja (asi venia en el instalador completo): al abrirla, el programa la guarda aparte
    AUD="$(dirname "$(find "$APP" -name version.txt 2>/dev/null | head -1)")/recursos/audio"
    CAN="/Users/Shared/TrailerAutomatico/audio/cancion del cliente.mp3"
    mkdir -p "$AUD" && echo "no se borra" > "$AUD/cancion del cliente.mp3"
    TRAILER_SIN_MUSICA=1 "$BIN" --tarea instalar "$SAL/guarda_cancion.txt" >/dev/null 2>&1
    [ -f "$CAN" ] && ok "la $V0 guardo aparte la cancion de la persona" || falla "la $V0 no guardo la cancion: $(tail -1 "$SAL/guarda_cancion.txt" 2>/dev/null | cut -c1-120)"
    LINEAS=$(wc -l < "$REG" 2>/dev/null | tr -d ' ')          # el registro sigue: despues se miran solo las lineas nuevas
    launchctl kickstart -k "gui/$(id -u)/$ETQ"
    INI=$(date +%s); V="$V0"
    for i in $(seq 1 240); do V="$(VER_TXT "$APP")"; [ -n "$V" ] && [ "$V" != "$V0" ] && [ ! -e "$APP.nuevo" ] && [ ! -e "$APP.viejo" ] && break; sleep 2; done
    sleep 5
    cp "$DATOS/actualizacion/fondo.log" "$SAL/fondo_usuario.log" 2>/dev/null
    if [ "$V" = "$PUBLICADA" ]; then
        ok "el servicio del usuario actualizo solo de $V0 a $V (en $(( $(date +%s) - INI )) s, sin contrasena)"
    elif grep -q "instalador .pkg" "$SAL/fondo_usuario.log" 2>/dev/null; then
        nota "la publicada ($PUBLICADA) todavia es un disco con .pkg: el servicio del usuario no puede instalarla (se sabra al publicar la primera de arrastrar)"
    else
        falla "no se actualizo (sigue en $V, publicada $PUBLICADA): $(tail -1 "$SAL/fondo_usuario.log" 2>/dev/null | cut -c1-140)"
    fi
    codesign -v --deep "$APP" 2>/dev/null && ok "la firma de la app actualizada verifica" || falla "la firma de la app actualizada no verifica"
    open "$APP"; sleep 25                                     # y la abre, como la persona
    foto 3_despues_de_actualizar
    pgrep -f "$BIN" >/dev/null && ok "la $V abre" || falla "la $V no abre"
    if grep -q "Ana y Jose (cliente)" "$EST" 2>/dev/null && [ -f "$DATOS/trabajo/de la persona.txt" ]; then ok "su evento y sus archivos siguen"
    else falla "se perdio algo de la persona al actualizar"; fi
    grep -q "no se borra" "$CAN" 2>/dev/null && ok "y su cancion ($CAN)" || falla "se perdio la cancion de la persona"
    tail -n "+$(( ${LINEAS:-0} + 1 ))" "$REG" > "$SAL/registro_actualizada.log" 2>/dev/null
    if grep -qE "Traceback|ERROR " "$SAL/registro_actualizada.log"; then falla "errores en el registro de la $V: $(grep -m1 -E 'Traceback|ERROR ' "$SAL/registro_actualizada.log" | cut -c1-160)"
    elif grep -q "automatico $V " "$SAL/registro_actualizada.log"; then ok "registro de la $V sin errores"
    else falla "la $V no dejo nada en el registro"; fi
    pkill -f "$BIN" 2>/dev/null; sleep 4

    # ---- 5b. y el boton «Actualizar» de la PUBLICADA, que la proxima vez es la que manda. La misma app que acaba de quedar puesta, con su
    #      numero rebajado: para su propio codigo, la publicada vuelve a ser una version nueva, de verdad y con su firma. Un guion dentro de
    #      ella (guion_actualizar.py) contesta «Actualizar» al aviso; lo demas lo hace el programa: la baja, se cierra, el servicio la
    #      instala y lo vuelve a abrir. (25-dic: en la 1.9.132 y en la 1.9.145 se cerraba y no instalaba nada)
    BAJA="$(python3 -c 'import sys
p = [int(x) for x in sys.argv[1].split(".")]
print("%d.%d.%d" % ((p[0], p[1], p[2] - 1) if p[2] else (p[0], p[1] - 1, 999)))' "$PUBLICADA")"
    printf '%s' "$BAJA" > "$(find "$APP" -name version.txt 2>/dev/null | head -1)"
    /usr/libexec/PlistBuddy -c "Set :CFBundleShortVersionString $BAJA" "$APP/Contents/Info.plist"
    [ "$(VER_TXT "$APP")" = "$BAJA" ] && ok "la $PUBLICADA, con el numero rebajado a la $BAJA" || falla "no pude rebajarle el numero"
    con_el_boton "el boton de la $PUBLICADA"

    # ---- 5b2. y el de la version que tiene el cliente, si ya sirve (hasta la 1.9.145 se cerraba y no instalaba nada)
    if [ "$(printf '%s\n1.9.146\n' "$V0" | sort -V | head -1)" = 1.9.146 ]; then
        "$BIN" --tarea instalar_dmg "$DMG" > "$SAL/volver_a_la_vieja.txt" 2>&1
        [ "$(VER_TXT "$APP")" = "$V0" ] && con_el_boton "el boton de la $V0" || falla "no volvi a la $V0: $(tail -1 "$SAL/volver_a_la_vieja.txt" | cut -c1-160)"
    else nota "el boton de la $V0 no instala (se arreglo en la 1.9.146): ese cliente se actualiza solo, con el programa cerrado"; fi
fi

# ---- 5c. los dos estilos de la ventana con el programa instalado: abrirlo tal cual y, sobre una copia con el guion dentro, con el raton
if [ "${PROBAR_EXTRA:-0}" = 1 ] && [ "${PROBAR_ACTUALIZACION:-0}" != 1 ]; then
    pkill -f "$BIN" 2>/dev/null; sleep 3
    python3 "$(dirname "$0")/probar_estilos.py" --programa "$APP" --solo primera,isla,clasico --salida "$SAL/estilos" > "$SAL/estilos.txt" 2>&1
    [ -s "$SAL/estilos/resultado.txt" ] || falla "los dos estilos: la prueba no llego a empezar: $(tail -1 "$SAL/estilos.txt" | cut -c1-160)"
    while read -r QUE RESTO; do
        case "$QUE" in OK) ok "estilos · $RESTO" ;; FALLA) falla "estilos · $RESTO" ;; NOTA) nota "estilos · $RESTO" ;; esac
    done < "$SAL/estilos/resultado.txt"
fi

# ---- 6. autoprueba, el servicio lee la version publicada y desinstalar sin dejar nada
if [ "${PROBAR_EXTRA:-0}" = 1 ]; then
    TRAILER_SIN_MUSICA=1 "$BIN" --tarea verificar "$SAL/autoprueba.txt" >/dev/null 2>&1
    FIN="$(grep -v '^PROGRESO' "$SAL/autoprueba.txt" 2>/dev/null | tail -1)"
    case "$FIN" in OK*) ok "autoprueba: $FIN" ;; *) falla "autoprueba: $FIN" ;; esac
    pkill -f "$BIN" 2>/dev/null; sleep 3
    launchctl kickstart -k "gui/$(id -u)/$ETQ"; sleep 25
    cp "$DATOS/actualizacion/fondo.log" "$SAL/fondo_usuario.log" 2>/dev/null
    tail -1 "$SAL/fondo_usuario.log" 2>/dev/null | grep -q "al_dia" && ok "el servicio lee la version publicada (al dia)" \
        || nota "servicio: $(tail -1 "$SAL/fondo_usuario.log" 2>/dev/null | cut -c1-140)"
    # lo que hace Desinstalar.command con una app arrastrada (sin los cuadros de dialogo): sin sudo
    launchctl bootout "gui/$(id -u)/$ETQ" >/dev/null 2>&1
    rm -f "$AGENTE"
    rm -rf "$APP"
    QUEDA=""
    [ -d "$APP" ] && QUEDA="$QUEDA app"
    launchctl print "gui/$(id -u)/$ETQ" >/dev/null 2>&1 && QUEDA="$QUEDA servicio"
    [ -z "$QUEDA" ] && ok "desinstalado sin contrasena y sin dejar nada" || falla "al desinstalar quedo:$QUEDA"
fi
echo
cat "$SAL/resultado.txt"
exit $MAL
