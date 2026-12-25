// (25-dic, estilo «Isla») LOS TÍTULOS: el nombre del evento se escribe letra a letra y un hilo lo subraya. (el nombre de verdad; si el armado ya dibujó el
// rótulo en letra de invitación, ese: datosArmado.rotulo)
import QtQuick

IslaEscena {
    id: e
    readonly property string nombre: p ? p.evento : ""
    readonly property real dura: 7000
    property real t: 0
    Component.onCompleted: if (quieta) t = 1
    NumberAnimation on t { running: e.vivo && !e.quieta; from: 0; to: 1; duration: 5200 }
    FontMetrics { id: m; font { family: e.letra; pixelSize: Math.max(1, 132 * e.k); weight: Font.DemiBold; letterSpacing: -4 * e.k } }
    readonly property real ancho: m.height > 0 ? m.advanceWidth(nombre) : 1      // (m.height: que se vuelva a medir cuando la letra cambia)
    readonly property real cabe: Math.min(1, 700 * k / Math.max(1, ancho))
    readonly property var letras: { var r = [], j; if (m.height > 0) for (j = 0; j < nombre.length; j++) r.push([nombre[j], m.advanceWidth(nombre.slice(0, j))]); return r }
    Item {
        width: e.ancho; height: m.height; anchors.centerIn: parent; scale: e.cabe
        Repeater { model: e.letras
            Text { required property var modelData; required property int index; readonly property real f: e.sale(e.t, 0.08 + 0.42 * index / Math.max(1, e.letras.length), 0.24 + 0.42 * index / Math.max(1, e.letras.length))
                text: modelData[0]; x: modelData[1]; y: 40 * e.k * (1 - f); font: m.font; color: "white"; opacity: f; visible: f > 0 } }
        Rectangle { height: Math.max(1.6, 4 * e.k / e.cabe); y: m.height + 8 * e.k; width: parent.width * e.suave(e.t, 0.36, 0.72); x: (parent.width - width) / 2; radius: height / 2; antialiasing: true; color: "white"; opacity: 0.85 }
    }
}
