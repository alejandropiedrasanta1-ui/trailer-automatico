// (22-dic, mejora 2615) LOS NOMBRES: al terminar de verlo todo, cada archivo cambia su nombre de cámara por el que se ganó: qué
// es, si es toma principal o de apoyo, su momento, lo que se ve y qué trozo sirve; se escribe letra a letra sobre el de
// antes. Los nombres son los de verdad (la línea «@dia» del análisis, ya renombrado): datos_analisis._Obra._manda_nombres.
import QtQuick

Item {
    id: no
    property var pagina: null
    property var nombres: null         // {id, n, meta, f: [[cuadro, nombre de antes, [[trozo, color]], toma]]}
    property bool vivo: false
    property bool quieta: false
    property string familia: "Segoe UI"
    readonly property color oro: "#E2B04F"
    readonly property color gris: "#A4AEB2"
    readonly property var f: nombres && nombres.f ? nombres.f : []
    readonly property real paso: 62
    // se escriben de arriba abajo hasta llenar la página (a partir del sexto suben, y el que se escribe queda siempre en el mismo sitio)
    readonly property real arriba: 70
    readonly property real fondo: 442
    property real pos: 0               // cuántos van
    readonly property int van: Math.max(0, Math.min(f.length - 1, Math.floor(pos)))
    readonly property int tomaDe: f.length ? f[van][3] : -1
    readonly property string luz: ""
    property int idVisto: -1
    function seg(t, a, b) { return Math.max(0, Math.min(1, (t - a) / (b - a))) }
    function io(g) { return g < 0.5 ? 4 * g * g * g : 1 - Math.pow(-2 * g + 2, 3) / 2 }
    // cada uno: primero sube la lista y entra el siguiente, después se escribe
    function lugar(p) { return Math.floor(p) + io(seg(p - Math.floor(p), 0, 0.42)) }
    onNombresChanged: empieza()
    Component.onCompleted: empieza()
    onVivoChanged: if (vivo && f.length && pos === 0) empieza()
    function empieza() {
        var n = nombres && nombres.f ? nombres.f.length : 0      // (de «nombres»: al cambiar, «f» es aún la lista de antes)
        if (!n) return
        if (idVisto >= 0 && pos > 0) return           // los metadatos llegan después: solo cambia su cuenta
        idVisto = nombres.id
        if (quieta || !vivo) { pos = quieta ? n : 0; return }
        corre.to = n; corre.duration = 760 * n
        corre.restart()
    }
    NumberAnimation { id: corre; target: no; property: "pos"; from: 0 }

    Text { id: cuantos; y: 0; text: no.nombres ? Math.min(no.nombres.n, Math.round(no.nombres.n * Math.min(1, no.pos / Math.max(1, no.f.length)))) : ""
        color: "#F4F5F5"; font.family: no.familia; font.pixelSize: 44; font.weight: Font.Bold; font.features: { "tnum": 1 } }
    Text { anchors.left: cuantos.right; anchors.leftMargin: 12; anchors.baseline: cuantos.baseline; text: cuantos.text === "1" ? "archivo con su nombre nuevo" : "archivos con su nombre nuevo"; color: no.gris; font.family: no.familia; font.pixelSize: 17 }
    Text { anchors.right: parent.right; anchors.rightMargin: 8; anchors.baseline: cuantos.baseline; visible: no.nombres !== null && no.nombres.meta > 0; text: no.nombres ? no.nombres.meta + " con sus metadatos dentro" : ""
        color: no.oro; font.family: no.familia; font.pixelSize: 17; font.weight: Font.DemiBold; font.features: { "tnum": 1 } }

    Repeater {
        model: no.f.length
        Item {
            id: fila
            required property int index
            readonly property var q: no.f[index] || ["", "", [], -1]
            readonly property real d: index + 1 - no.lugar(Math.min(no.pos, no.f.length - 0.001))      // 1 = aún abajo · 0 = se escribe · -1… = ya subió
            readonly property real g: no.seg(no.pos - index, 0.30, 0.92)              // cuánto va escrito
            readonly property string todo: q[2].map(function (p) { return p[0] }).join("   ")
            function escrito(g) {
                var n = Math.ceil(g * todo.length), s = "", i, t
                for (i = 0; i < q[2].length && n > 0; i++) {
                    t = q[2][i][0].slice(0, n)
                    s += (i ? "&nbsp;&nbsp; " : "") + "<font color=\"" + q[2][i][1] + "\">" + t.replace(/&/g, "&amp;").replace(/</g, "&lt;") + "</font>"
                    n -= q[2][i][0].length + 3
                }
                return s
            }
            y: Math.min(no.fondo, no.arriba + (index + 1 - d) * no.paso) + (d - 1) * no.paso + no.paso * 0.5 * Math.max(0, d); width: no.width; height: 54
            visible: d < 1.02 && y > 40
            opacity: Math.min(no.seg(1.02 - d, 0, 0.5), no.seg(y, 40, 66))
            ArmadoMini { width: 92; height: 52; radio: 8; pide: 0; url: fila.visible || fila.d < 2.5 && fila.d > 0 ? fila.q[0] : "" }
            Text {                      // el de antes: grande mientras espera, chico arriba cuando ya tiene el nuevo
                x: 110; y: 14 - 13 * no.io(no.seg(fila.g, 0, 0.25)); text: fila.q[1]; color: no.gris; transformOrigin: Item.TopLeft
                scale: 1 - 0.28 * no.io(no.seg(fila.g, 0, 0.25)); font.family: no.familia; font.pixelSize: 19
            }
            Text {
                x: 110; y: 21; width: parent.width - x - 10; elide: Text.ElideRight; maximumLineCount: 1; textFormat: Text.StyledText
                text: fila.visible ? fila.escrito(fila.g) : ""; font.family: no.familia; font.pixelSize: 19; font.weight: Font.DemiBold
            }
        }
    }
}
