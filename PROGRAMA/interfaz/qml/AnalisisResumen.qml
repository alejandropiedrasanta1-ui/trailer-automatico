// (22-dic, mejora 2611) EL DÍA A PÁGINA ENTERA: arriba las cifras de todo lo que encontró; en medio, el día (AnalisisDia, que
// crece hasta aquí); debajo de cada momento, sus mejores cuadros (donde la IA vio algo clave, uno por toma). Todo contado de
// lo que ya mandó el análisis (datos_analisis._Obra._resumen): una cifra que no existe no sale. Si llega otra mientras se ven
// (al rearmar, lo de la IA y el oído viene un segundo después), las de antes se corren para hacerle lugar y ella sube contando.
// (24-dic, la persona: «menos texto es mejor, en vez de texto motion graphics») cada cifra con su dibujo y sin letrero (cinco como
// mucho), los momentos con el suyo y su nombre en una palabra, y las fotos más grandes, sin su hora encima.
import QtQuick

Item {
    id: re
    property var pagina: null
    property var resumen: null         // {id, cifras: [[cuántos, dibujo, su sitio, lo que son]], fotos: {M: [[foto, puesto]…], I: […], F: […]}, suelta: [foto]}
    property var dia: null
    property real baja: 0              // sin fotos debajo, las cifras bajan con el día
    property bool vivo: false
    property bool quieta: false
    property string familia: "Segoe UI"
    readonly property var cifras: resumen && resumen.cifras ? resumen.cifras : []
    readonly property int tomaDe: -1
    readonly property string luz: ""
    property real va: 0
    function seg(t, a, b) { return Math.max(0, Math.min(1, (t - a) / (b - a))) }
    function oc(g) { return 1 - Math.pow(1 - g, 3) }
    function empieza() { if (!resumen) return; if (quieta || !vivo) { va = quieta ? 1 : va; return } if (va === 0) corre.restart() }
    onResumenChanged: empieza()
    onVivoChanged: empieza()
    Component.onCompleted: empieza()
    NumberAnimation { id: corre; target: re; property: "va"; from: 0; to: 1; duration: 3200 }
    readonly property real suelo: 640          // hasta dónde llegan las fotos

    // ---- (23-dic, mejora 2823) aún sin clasificar: un cuadro de cada una de quince tomas, a su hora
    readonly property var sueltas: resumen && resumen.suelta ? resumen.suelta : []
    Repeater {
        model: re.dia && !re.dia.moms.length ? re.sueltas.length : 0
        Item {
            id: suelto
            required property int index
            property real sale: 0
            readonly property real arriba: re.dia.y + re.dia.fin + 26
            readonly property real alta: (re.suelo - arriba - 2 * 12) / 3      // tres filas de cinco, hasta abajo
            width: (re.dia.ancho - 4 * 12) / 5; height: Math.min(width * 9 / 16, alta)
            x: re.dia.eje + (index % 5) * (width + 12); y: arriba + Math.floor(index / 5) * (height + 12) + 18 * (1 - sale); opacity: sale
            SequentialAnimation { id: llega; PauseAnimation { duration: 420 + 60 * suelto.index } NumberAnimation { target: suelto; property: "sale"; to: 1; duration: 460; easing.type: Easing.OutCubic } }
            AnalisisMini { anchors.fill: parent; radio: 11; url: re.sueltas[suelto.index] || ""
                onRazonAChanged: if (razonA > 0 && suelto.sale === 0) { if (re.quieta) suelto.sale = 1; else if (re.vivo) llega.start(); else suelto.sale = 1 } }
        }
    }
    // ---- las cifras
    Repeater {
        model: 6                       // una por clase (videos, fotos, personas…): cada cifra es siempre el mismo elemento
        Item {
            id: cifra
            required property int index
            readonly property int puesto: { for (var i = 0; i < re.cifras.length; i++) if (re.cifras[i][2] === index) return i; return -1 }
            readonly property bool hay: puesto >= 0
            property var q: [0, "", 0, ""]      // la suya (si deja de estar, se apaga con la última)
            property real sale: 0
            property int espera: 0     // (fija al empezar: atada a `va` se volvía a calcular en cada cuadro)
            property bool cuenta: false
            readonly property real g: re.oc(sale)
            property real medio: 0     // su centro
            Behavior on medio { enabled: re.vivo && !re.quieta && cifra.sale > 0; NumberAnimation { duration: 620; easing.type: Easing.InOutCubic } }
            function pone() {
                if (!hay) { if (sale > 0) { sube.stop(); sale = 0; cuenta = false } return }
                q = re.cifras[puesto]
                medio = 8 + (puesto + 0.5) * (re.width - 16) / re.cifras.length
                if (re.quieta) { sale = 1; cuenta = true }
                else if (re.vivo && sale === 0 && !sube.running) {     // (si llega tarde, cuando las de antes ya le hicieron sitio)
                    espera = Math.max(re.va > 0.03 ? 460 : 0, puesto * 200 - re.va * 3200); sube.start()
                }
            }
            Connections { target: re; function onCifrasChanged() { cifra.pone() } function onVivoChanged() { cifra.pone() } function onWidthChanged() { cifra.pone() } }
            Component.onCompleted: pone()
            SequentialAnimation {
                id: sube               // las primeras, una tras otra; la que llega después, ya
                PauseAnimation { duration: cifra.espera }
                ScriptAction { script: cifra.cuenta = true }
                NumberAnimation { target: cifra; property: "sale"; from: 0; to: 1; duration: 700 }
            }
            width: dato.width; height: 60; x: medio - width / 2; y: re.baja + 14 * (1 - g); opacity: re.seg(g, 0, 0.6); visible: sale > 0
            Dato { id: dato; icono: cifra.q[1]; valor: cifra.cuenta ? cifra.q[0] : 0; pista: cifra.q[3]; tam: 48; letra: re.familia; vivo: re.vivo && !re.quieta }
        }
    }
    // ---- los cuadros de cada momento, debajo de su raya: tres filas iguales hasta abajo y, a lo ancho, los que llenen su sitio
    Repeater {
        model: re.dia && re.resumen ? re.dia.moms.length : 0
        Item {
            id: mom
            required property int index
            readonly property var q: re.dia.moms[index] || [0, 0, ""]
            readonly property var hay: re.resumen && re.resumen.fotos && re.resumen.fotos[q[2]] ? re.resumen.fotos[q[2]] : []      // [[foto, su puesto]…], por hora
            readonly property var fs: hay.filter(function (f) { return f[1] < van })
            readonly property real ancho: (q[6] || q[1]) * re.dia.ancho + 12
            readonly property int caben: Math.max(1, Math.round(ancho / 178))
            readonly property real paso: Math.min(214, ancho / caben)
            readonly property real alta: Math.min(122, (re.suelo - y - 22) / 3)
            // hasta tres filas, siempre enteras
            readonly property int van: hay.length <= caben ? hay.length : Math.min(3, Math.floor(hay.length / caben)) * caben
            readonly property real cada: 0.35 / Math.max(5, van - 1)       // lo que se lleva cada una con la siguiente al entrar
            x: re.dia.eje + (q[5] === undefined ? q[0] : q[5]) * re.dia.ancho; y: re.dia.y + re.dia.fin + 68
            Repeater {
                model: mom.van
                AnalisisMini {
                    id: foto
                    required property int index
                    readonly property real g: Math.min(sale, re.oc(re.seg(re.va, 0.30 + mom.cada * index + 0.03 * mom.index, 0.56 + mom.cada * index + 0.03 * mom.index)))
                    property real sale: 0      // (a veces llegan con las cifras ya puestas: entran una tras otra al cargar)
                    onRazonAChanged: if (razonA > 0 && sale === 0) { if (re.vivo && !re.quieta && re.va > 0.3) asoma.start(); else sale = 1 }
                    SequentialAnimation { id: asoma; PauseAnimation { duration: 70 * foto.index + 50 * mom.index }
                        NumberAnimation { target: foto; property: "sale"; to: 1; duration: 460; easing.type: Easing.OutCubic } }
                    x: (index % mom.caben) * mom.paso; y: Math.floor(index / mom.caben) * (height + 11) + 18 * (1 - g); width: mom.paso - 12; height: mom.alta
                    url: mom.fs[index] ? mom.fs[index][0] : ""; radio: 10; opacity: g; scale: 0.9 + 0.1 * g
                }
            }
        }
    }
}