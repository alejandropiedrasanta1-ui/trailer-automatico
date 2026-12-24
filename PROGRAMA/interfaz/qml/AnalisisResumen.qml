// (22-dic, mejora 2611) EL DÍA A PÁGINA ENTERA: arriba las cifras de todo lo que encontró; en medio, el día (AnalisisDia, que
// crece hasta aquí); debajo de cada momento, sus mejores cuadros (donde la IA vio algo clave, uno por toma). Todo contado de
// lo que ya mandó el análisis (datos_analisis._Obra._resumen): una cifra que no existe no sale. Si llega otra mientras se ven
// (al rearmar, lo de la IA y el oído viene un segundo después), las de antes se corren para hacerle lugar y ella sube contando.
import QtQuick

Item {
    id: re
    property var pagina: null
    property var resumen: null         // {id, cifras: [[número, qué, su clase]], fotos: {M: [[foto, puesto]…], I: […], F: […]}, suelta}
    property var dia: null
    property bool vivo: false
    property bool quieta: false
    property string familia: "Segoe UI"
    readonly property var cifras: resumen && resumen.cifras ? resumen.cifras : []
    readonly property int tomaDe: -1
    readonly property string luz: ""
    property real va: 0
    function seg(t, a, b) { return Math.max(0, Math.min(1, (t - a) / (b - a))) }
    function oc(g) { return 1 - Math.pow(1 - g, 3) }
    function miles(v) { var s = String(Math.round(v)); return s.length > 3 ? s.slice(0, -3) + "." + s.slice(-3) : s }
    function empieza() { if (!resumen) return; if (quieta || !vivo) { va = quieta ? 1 : va; return } if (va === 0) corre.restart() }
    onResumenChanged: empieza()
    onVivoChanged: empieza()
    Component.onCompleted: empieza()
    NumberAnimation { id: corre; target: re; property: "va"; from: 0; to: 1; duration: 3200 }

    // ---- (23-dic, mejora 2823) aún sin clasificar: un cuadro de cada una de dieciocho tomas, a su hora
    Repeater {
        model: re.dia && !re.dia.moms.length && re.resumen && re.resumen.suelta ? re.resumen.suelta.length : 0
        Item {
            id: suelto
            required property int index
            readonly property var q: re.resumen && re.resumen.suelta && re.resumen.suelta[index] ? re.resumen.suelta[index] : ["", ""]
            property real sale: 0
            width: (re.dia.ancho - 5 * 12) / 6; height: width * 9 / 16
            x: re.dia.eje + (index % 6) * (width + 12); y: re.dia.y + re.dia.fin + 34 + Math.floor(index / 6) * (height + 12) + 18 * (1 - sale); opacity: sale
            SequentialAnimation { id: llega; PauseAnimation { duration: 420 + 60 * suelto.index } NumberAnimation { target: suelto; property: "sale"; to: 1; duration: 460; easing.type: Easing.OutCubic } }
            ArmadoMini { anchors.fill: parent; radio: 9; url: suelto.q[0]; pide: 360
                onRazonAChanged: if (razonA > 0 && suelto.sale === 0) { if (re.quieta) suelto.sale = 1; else if (re.vivo) llega.start(); else suelto.sale = 1 } }
            Rectangle { visible: suelto.q[1] !== ""; x: 8; y: parent.height - 28; width: cuando.implicitWidth + 14; height: 20; radius: 10; color: "#C0060B0D"
                Text { id: cuando; anchors.centerIn: parent; text: suelto.q[1]; color: "#F4F5F5"; font.family: re.familia; font.pixelSize: 13; font.weight: Font.DemiBold; font.features: { "tnum": 1 } } }
        }
    }
    Repeater {
        model: 8                       // una por clase (tomas, fotos, minutos, personas…): cada cifra es siempre el mismo elemento
        Item {
            id: cifra
            required property int index
            readonly property int puesto: { for (var i = 0; i < re.cifras.length; i++) if (re.cifras[i][2] === index) return i; return -1 }
            readonly property bool hay: puesto >= 0
            property var q: [0, ""]    // la suya (si deja de estar, se apaga con la última)
            property real sale: 0
            property int espera: 0     // (fija al empezar: atada a `va` se volvía a calcular en cada cuadro)
            readonly property real g: re.oc(sale)
            property real valor: q[0]
            property real medio: 0     // su centro
            Behavior on valor { enabled: re.vivo && !re.quieta && cifra.sale >= 1; NumberAnimation { duration: 900; easing.type: Easing.OutCubic } }
            Behavior on medio { enabled: re.vivo && !re.quieta && cifra.sale > 0; NumberAnimation { duration: 620; easing.type: Easing.InOutCubic } }
            function pone() {
                if (!hay) { if (sale > 0) { sube.stop(); sale = 0 } return }
                q = re.cifras[puesto]
                medio = 8 + (puesto + 0.5) * (re.width - 16) / re.cifras.length
                if (re.quieta) sale = 1
                else if (re.vivo && sale === 0 && !sube.running) {     // (si llega tarde, cuando las de antes ya le hicieron sitio)
                    espera = Math.max(re.va > 0.03 ? 460 : 0, puesto * 224 - re.va * 3200); sube.start()
                }
            }
            Connections { target: re; function onCifrasChanged() { cifra.pone() } function onVivoChanged() { cifra.pone() } function onWidthChanged() { cifra.pone() } }
            Component.onCompleted: pone()
            SequentialAnimation {
                id: sube               // las primeras, una tras otra; la que llega después, ya
                PauseAnimation { duration: cifra.espera }
                NumberAnimation { target: cifra; property: "sale"; from: 0; to: 1; duration: 1340 }
            }
            width: 190; x: medio - 95; y: 6 + 14 * (1 - g); opacity: re.seg(g, 0, 0.6); visible: sale > 0
            Text { anchors.horizontalCenter: parent.horizontalCenter; text: re.miles(cifra.valor * cifra.g); color: "#F4F5F5"
                font.family: re.familia; font.pixelSize: 50; font.weight: Font.Bold; font.features: { "tnum": 1 } }
            Text { anchors.horizontalCenter: parent.horizontalCenter; y: 62; text: cifra.q[1]; color: "#A4AEB2"; font.family: re.familia; font.pixelSize: 16 }
        }
    }
    // ---- los cuadros de cada momento, debajo de su raya: todos del mismo tamaño, el mayor con el que cada uno llena su sitio
    readonly property real paso: {
        var p = 180, i, w, ms = dia ? dia.moms : []
        for (i = 0; i < ms.length; i++) { w = (ms[i][6] || ms[i][1]) * dia.ancho + 12; p = Math.min(p, w / Math.max(1, Math.floor(w / 146))) }
        return Math.max(120, p)
    }
    Repeater {
        model: re.dia && re.resumen ? re.dia.moms.length : 0
        Item {
            id: mom
            required property int index
            readonly property var q: re.dia.moms[index] || [0, 0, ""]
            readonly property var hay: re.resumen && re.resumen.fotos && re.resumen.fotos[q[2]] ? re.resumen.fotos[q[2]] : []      // [[foto, su puesto]…], por hora
            readonly property var fs: hay.filter(function (f) { return f[1] < van })
            readonly property real paso: re.paso
            readonly property int caben: Math.max(1, Math.floor(((q[6] || q[1]) * re.dia.ancho + 12.5) / paso))
            // hasta tres filas, siempre enteras
            readonly property int van: hay.length <= caben ? hay.length : Math.min(3, Math.floor(hay.length / caben)) * caben
            readonly property real cada: 0.35 / Math.max(5, van - 1)       // lo que se lleva cada una con la siguiente al entrar
            x: re.dia.eje + (q[5] === undefined ? q[0] : q[5]) * re.dia.ancho; y: re.dia.y + re.dia.fin + 76
            Repeater {
                model: mom.van
                ArmadoMini {
                    id: foto
                    required property int index
                    readonly property real g: Math.min(sale, re.oc(re.seg(re.va, 0.30 + mom.cada * index + 0.03 * mom.index, 0.56 + mom.cada * index + 0.03 * mom.index)))
                    property real sale: 0      // (a veces llegan con las cifras ya puestas: entran una tras otra al cargar)
                    onRazonAChanged: if (razonA > 0 && sale === 0) { if (re.vivo && !re.quieta && re.va > 0.3) asoma.start(); else sale = 1 }
                    SequentialAnimation { id: asoma; PauseAnimation { duration: 70 * foto.index + 50 * mom.index }
                        NumberAnimation { target: foto; property: "sale"; to: 1; duration: 460; easing.type: Easing.OutCubic } }
                    x: (index % mom.caben) * mom.paso; y: Math.floor(index / mom.caben) * (height + 9.5) + 18 * (1 - g); width: mom.paso - 12; height: width * 9 / 16
                    url: mom.fs[index] ? mom.fs[index][0] : ""; radio: 9; pide: 360; opacity: g; scale: 0.9 + 0.1 * g
                }
            }
        }
    }
}
