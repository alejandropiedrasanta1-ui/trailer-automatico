// (25-dic, estilo «Isla») LA INTRO, hecha con las fotos: las del evento caen una sobre otra a compás, como quien reparte, se abren en abanico y se recogen.
// (datosArmado.haciendo: «haciendo la intro con las fotos»; son las primeras de la línea)
import QtQuick

IslaEscena {
    id: e
    readonly property var l: { var f = p ? p.tomas : [], c = p ? p.lineaClips : [], r = [], j; for (j = 0; j < f.length && r.length < 7; j++) if (!c[j] || c[j].f) r.push(f[j]); return r.length > 3 ? r : f.slice(0, 7) }
    readonly property real dura: 9000
    readonly property int m: l.length
    property real t: 0
    Component.onCompleted: if (quieta) t = 0.7
    NumberAnimation on t { running: e.vivo && !e.quieta && e.m > 0; from: 0; to: 1; duration: 8600 }
    readonly property real abre: suave(t, 0.46, 0.62) * (1 - suave(t, 0.86, 0.97))
    Repeater {
        model: e.m
        IslaEscenaMini {
            required property int index
            readonly property real f: e.sale(e.t, 0.02 + index * 0.055, 0.12 + index * 0.055)
            readonly property real q: index - (e.m - 1) / 2
            fuente: index < e.carga ? String(e.l[index] || "") : ""; lado: 480; radio: 34 * e.k; width: 226 * e.k; height: 290 * e.k; transformOrigin: Item.Bottom
            x: e.width / 2 - width / 2 + (q * 60 * e.abre + [-6, 7, -3, 5, -8, 3, 0][index % 7] * (1 - e.abre)) * e.k; y: e.height / 2 - height / 2 + (9 * q * q * e.abre - 210 * (1 - f)) * e.k
            rotation: e.mez([-4, 3, -2, 4, -3, 2, 0][index % 7], q * 6.2, e.abre) + 16 * (1 - f); opacity: Math.min(1, f * 2.2); visible: f > 0; scale: 1.12 - 0.12 * f; oscuro: e.abre > 0.02 ? 0 : 0.42 * e.tr(e.t, 0.10 + (index + 1) * 0.055, 0.16 + (index + 1) * 0.055) * (index < e.m - 1 ? 1 : 0); Behavior on oscuro { NumberAnimation { duration: 260 } }
        }
    }
}
