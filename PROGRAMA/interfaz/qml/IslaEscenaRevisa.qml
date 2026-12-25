// (25-dic, estilo «Isla») LA REVISIÓN antes de sacar el video: los planos pasan de uno en uno por el centro y cada uno se lleva su marca.
// (datosArmado.vistos: los cuadros que DaVinci entregó, con su veredicto; sin ellos, las tomas de la línea, sin marca hasta que el video sale bien)
import QtQuick

IslaEscena {
    id: r
    property var l: []                           // [{u: imagen, s: "ok" | "x" | ""}]
    readonly property var llegan: p ? p.planos : []
    onLleganChanged: if (llegan.length > 2) l = llegan        // (entre un video y el siguiente no hay ninguno: se quedan los de antes)
    Component.onCompleted: if (p) l = p.planos
    readonly property real dura: 9000
    property int va: 0
    property real pos: 0
    Behavior on pos { enabled: !r.quieta; NumberAnimation { duration: 760; easing.type: Easing.OutQuint } }
    onVaChanged: pos = va
    Timer { interval: 1500; repeat: true; running: r.vivo && r.l.length > 1; onTriggered: r.va++ }
    // (a los lados se pierden en lo negro)
    Repeater { model: 2
        Rectangle { required property int index; z: 20; width: 150 * r.k; height: 324 * r.k; y: (r.height - height) / 2; x: index ? r.width - width + 28 * r.k : -28 * r.k; gradient: Gradient { orientation: Gradient.Horizontal; GradientStop { position: index ? 1 : 0; color: "black" } GradientStop { position: index ? 0 : 1; color: "transparent" } } } }
    Repeater {
        model: r.l.length ? 5 : 0
        Item {
            id: u
            required property int index
            readonly property int j: index + 5 * Math.round((r.pos - index) / 5)      // los de los lados dan la vuelta donde no se ven
            readonly property real d: j - r.pos
            readonly property real c: Math.min(1, Math.abs(d))
            readonly property var q: j >= 0 && r.l.length ? r.l[j % r.l.length] : null
            width: r.mez(500, 316, c) * r.k; height: r.mez(316, 200, c) * r.k; z: 10 - Math.round(4 * c); visible: q !== null && Math.abs(d) < 1.9
            x: (r.w / 2 + (d < 0 ? -1 : 1) * (c * 356 + Math.max(0, Math.abs(d) - 1) * 330)) * r.k - width / 2; y: (r.height - height) / 2
            IslaEscenaFoto { anchors.fill: parent; radio: r.mez(52, 36, u.c) * r.k; fuente: u.q && u.index < r.carga ? String(u.q.u || "") : ""; funde: 0; lado: 700; oscuro: 0.62 * u.c }
            Rectangle {                          // su marca: se traza cuando ya está en el centro
                readonly property bool toca: !!u.q && u.q.s !== "" && u.j <= r.va
                property real f: toca && (u.j < r.va || r.quieta) ? 1 : 0
                onTocaChanged: if (toca) { if (r.quieta) f = 1; else if (f < 1) marca.restart() } else { marca.stop(); f = 0 }
                Component.onCompleted: if (toca && f < 1) marca.restart()
                SequentialAnimation { id: marca; PauseAnimation { duration: 620 } NumberAnimation { target: mr; property: "f"; to: 1; duration: 460; easing.type: Easing.OutCubic } }
                id: mr; x: 20 * r.k; y: parent.height - height - 20 * r.k; width: r.mez(72, 46, u.c) * r.k; height: width; radius: width / 2; antialiasing: true; visible: f > 0.01; opacity: Math.min(1, f * 2.4); scale: 0.8 + 0.2 * f; color: u.q && u.q.s === "x" ? "#E6101012" : "white"
                IslaIcono { anchors.centerIn: parent; nombre: u.q && u.q.s === "x" ? "x" : "ok"; tam: parent.width * 0.5; grosor: 2.1; dibuja: mr.f; color: u.q && u.q.s === "x" ? "white" : "black" }
            }
        }
    }
}
