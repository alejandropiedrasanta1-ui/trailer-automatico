// (25-dic, estilo «Isla») ELEGIR: dos tomas frente a frente. La que gana crece hasta llenarlo todo; la otra se apaga y se aparta. De verdad: lo que el juez
// cambió por otra (datosArmado.cambios) o la toma recién medida frente a la más bonita hasta ahora (datosAnalisis.gusto).
import QtQuick

IslaEscena {
    id: e
    readonly property var d: p ? p.duelo : ({})  // {id, a: imagen, b: imagen, gana: 0 | 1, na, nb: su nota (o nada), icono: por qué no}
    readonly property real dura: 6200
    property real t: 0
    property string _de: ""
    function _pon() { if (_de === String(d.id) || !d.a) return; _de = String(d.id); if (quieta) { t = 1; return } mira.restart() }
    onDChanged: _pon()
    Component.onCompleted: _pon()
    NumberAnimation { id: mira; target: e; property: "t"; from: 0; to: 1; duration: 4800; paused: running && !e.vivo }
    readonly property real sep: suave(t, 0, 0.16)
    readonly property real fin: suave(t, 0.50, 0.74)
    Repeater {
        model: 2
        Item {
            id: u
            required property int index
            readonly property bool gana: index === e.d.gana
            readonly property real lado: index ? 1 : -1
            readonly property real nota: (index ? e.d.nb : e.d.na) || 0
            // [centro x, ancho, alto]: a medias, y al decidir, la buena entera y la otra fuera
            readonly property real cx: e.mez(e.w / 2 + lado * 196, gana ? e.w / 2 : e.w / 2 + lado * 430, e.fin) + lado * 70 * (1 - e.sale(e.t, 0, 0.22))
            readonly property real an: e.mez(372, gana ? e.w : 330, e.fin)
            readonly property real al: e.mez(300, gana ? e.h : 250, e.fin)
            z: gana ? 2 : 1; width: an * e.k; height: al * e.k; x: cx * e.k - width / 2; y: (e.height - height) / 2; opacity: Math.min(e.tr(e.t, 0, 0.1), gana ? 1 : 1 - e.tr(e.fin, 0.35, 1)); visible: opacity > 0.004
            IslaEscenaFoto { anchors.fill: parent; radio: e.mez(48, u.gana ? 74 : 40, e.fin) * e.k; fuente: u.index < e.carga ? String((u.index ? e.d.b : e.d.a) || "") : ""; funde: 0; lado: 900; pie: u.gana ? e.fin : 0; gris: u.gana ? 0 : e.suave(e.t, 0.42, 0.52); oscuro: u.gana ? 0 : 0.5 * e.suave(e.t, 0.42, 0.52) }
            // su nota, si se sabe
            IslaArco { visible: u.nota > 0; x: 20 * e.k; y: parent.height - height - 20 * e.k; width: 62 * e.k; height: width; grosor: Math.max(1.6, 4 * e.k); riel: "#55FFFFFF"; f: u.nota / 10 * e.sale(e.t, 0.16, 0.42); opacity: 1 - e.tr(e.fin, 0, 0.3)
                Rectangle { z: -1; anchors.fill: parent; radius: width / 2; color: "#A6101012"; antialiasing: true }
                Text { anchors.centerIn: parent; text: (u.nota * e.sale(e.t, 0.16, 0.42)).toFixed(1).replace(".", ","); color: "white"; font { family: e.letra; pixelSize: Math.max(1, 22 * e.k); weight: Font.DemiBold } } }
            // la que no: por qué
            Rectangle { visible: !u.gana && !!e.d.icono; anchors.centerIn: parent; width: 78 * e.k; height: width; radius: width / 2; antialiasing: true; color: "#D9101012"; opacity: e.sale(e.t, 0.40, 0.5); scale: 0.8 + 0.2 * opacity
                IslaEscenaIcono { anchors.centerIn: parent; nombre: e.p ? e.p.dibujo(e.d.icono) : ""; tam: 38 * e.k; dibuja: e.tr(e.t, 0.42, 0.56) } }
        }
    }
    IslaEscenaSello { z: 5; k: e.k; lado: 92; quieta: e.quieta; x: 28 * e.k; y: e.height - height - 28 * e.k; icono: e.t > 0.74 ? "ok" : "" }
}
