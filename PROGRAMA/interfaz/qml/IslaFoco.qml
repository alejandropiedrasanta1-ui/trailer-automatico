// (25-dic, estilo «Isla») CON EL TECLADO: el aro que dice dónde se está. Lo pone y lo mueve isla.py (Teclado); con el ratón no sale nunca.
// Blanco por dentro y negro por fuera: se ve igual sobre la pieza que sobre el fondo claro.
import QtQuick

Item {
    id: a
    property Item cosa: null             // la que lo lleva (si QML la quita, null: el aro se va solo)
    property bool ver: false
    property real k: 1
    property real radio: 20
    readonly property bool va: ver && cosa !== null
    readonly property bool calma: typeof quieto !== "undefined" && quieto
    z: 900
    opacity: va ? 1 : 0; visible: opacity > 0.01
    Behavior on opacity { NumberAnimation { duration: 120 } }
    function pega() {                    // en su sitio, aunque la pieza se esté moviendo o encogiendo
        if (!cosa || !parent) return
        var q = cosa.mapToItem(parent, 0, 0, cosa.width, cosa.height)
        x = q.x; y = q.y; width = q.width; height = q.height
    }
    component Va: NumberAnimation { duration: 170; easing.type: Easing.OutQuint }
    readonly property bool viaja: va && opacity > 0.5 && !calma
    Behavior on x { enabled: a.viaja; Va {} }
    Behavior on y { enabled: a.viaja; Va {} }
    Behavior on width { enabled: a.viaja; Va {} }
    Behavior on height { enabled: a.viaja; Va {} }
    FrameAnimation { running: a.va; onTriggered: a.pega() }
    Rectangle { anchors { fill: parent; margins: -8 * a.k } radius: Math.min(height / 2, a.radio + 8 * a.k); antialiasing: true; color: "transparent"; border { width: Math.max(1.5, 3 * a.k); color: "black" } }
    Rectangle { anchors { fill: parent; margins: -5.5 * a.k } radius: Math.min(height / 2, a.radio + 5.5 * a.k); antialiasing: true; color: "transparent"; border { width: Math.max(1.5, 3 * a.k); color: "white" } }
}
