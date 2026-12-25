// (25-dic, estilo «Isla») EL MATERIAL ENTRA A DAVINCI: las tomas van cayendo en su montón —el maquillaje, la ceremonia, la fiesta—, cada uno con su dibujo
// y su cuenta. (datosArmado.prepara.carpetas: [{n: carpeta, k: cuántas, u: [imagen]}])
import QtQuick

IslaEscena {
    id: c
    property var l: []                           // (las de cuando llegó)
    readonly property real dura: 7600
    readonly property real paso: Math.min(256, 790 / Math.max(1, l.length))
    property real t: 0
    Component.onCompleted: { if (p && p.da.prepara) l = (p.da.prepara.carpetas || []).filter(function (q) { return (q.u || []).length > 0 }).slice(0, 4); if (quieta) t = 1; else cae.start() }
    NumberAnimation { id: cae; target: c; property: "t"; from: 0; to: 1; duration: 4200; paused: running && !c.vivo }
    function icono(n) { n = String(n).toUpperCase(); return /MAQUILL|PREPARA/.test(n) ? "pincel" : /IGLES|CEREMON/.test(n) ? "iglesia" : /FIESTA|RECEP/.test(n) ? "fiesta" : /DRON/.test(n) ? "dron" : /INTRO|FOTO/.test(n) ? "foto" : /M[UÚ]SICA|SON/.test(n) ? "nota" : "carpeta" }
    Repeater {
        model: c.l
        Item {
            id: m
            required property var modelData
            required property int index
            readonly property var u: (modelData.u || []).slice(0, 4)
            x: (c.w / 2 + (index - (c.l.length - 1) / 2) * c.paso) * c.k; y: 196 * c.k
            Repeater { model: m.u
                IslaEscenaMini {
                    required property string modelData
                    required property int index
                    readonly property real en: (index * c.l.length + m.index) / Math.max(1, 4 * c.l.length)      // de montón en montón
                    readonly property real f: c.sale(c.t, 0.02 + 0.6 * en, 0.30 + 0.6 * en)
                    width: Math.min(218, c.paso - 26) * c.k; height: 146 * c.k; radio: 28 * c.k; fuente: index * c.l.length + m.index < c.carga ? modelData : ""; lado: 300; antialiasing: true; filo: 0.0
                    x: -width / 2 + (c.w / 2 * c.k - m.x) * (1 - f) + [-7, 6, -3, 2][index] * c.k; y: -height / 2 + (-260 * (1 - f) + [6, -4, 3, 0][index]) * c.k; rotation: c.mez([14, -12, 9, -8][index], [-7, 5, -3, 1][index], f); opacity: Math.min(1, f * 3); visible: f > 0; oscuro: (m.u.length - 1 - index) * 0.16
                } }
            IslaEscenaIcono { id: ic; nombre: c.icono(m.modelData.n); tam: 42 * c.k; x: -width / 2; y: 118 * c.k; opacity: c.sale(c.t, 0.1 + 0.1 * m.index, 0.3 + 0.1 * m.index); Component.onCompleted: haz(500 + 420 * m.index) }
            Text { x: -width / 2; y: 172 * c.k; text: Math.round((m.modelData.k || 0) * c.sale(c.t, 0.06, 0.96)); color: "#9A9AA1"; opacity: ic.opacity; font { family: c.letra; pixelSize: Math.max(1, 32 * c.k); weight: Font.DemiBold } }
        }
    }
}
