// (25-dic, estilo «Isla») LO DE DENTRO de la pieza en una página: entra por partes (g(n)) cuando la pieza ya se está abriendo, y se va de golpe corto.
import QtQuick

Item {
    id: pg
    property var i: null                 // Isla.qml: medidas (k, ex, ey), letra y pide()
    property bool activa: false
    property real entra: 0
    property int espera: 160             // ms: lo que tarda la pieza en hacer sitio
    anchors.fill: parent
    opacity: activa ? 1 : 0
    visible: opacity > 0.004
    enabled: activa
    Behavior on opacity { NumberAnimation { duration: pg.activa ? 200 : 110; easing.type: Easing.OutQuad } }
    onActivaChanged: if (activa) { if (i && i.quieto_) entra = 1; else llega.restart() }
    Component.onCompleted: if (activa) entra = 1
    readonly property int _nacidas: i ? i.nacidas : 0
    on_NacidasChanged: if (activa && !i.quieto_) llega.restart()       // recién puesto el estilo
    NumberAnimation { id: llega; target: pg; property: "entra"; from: 0; to: 1; duration: 1500 }
    function g(n) { var f = Math.max(0, Math.min(1, (entra * 1500 - espera - n * 55) / 640)); return 1 - Math.pow(1 - f, 4) }
}
