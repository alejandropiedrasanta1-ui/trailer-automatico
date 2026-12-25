// (23-dic, mejora 2832) El aro que dice dónde está el teclado: rodea a la pieza `de` cuando el foco llega a ella con Tab (un
// clic no lo enciende: las piezas no toman el foco al pulsarlas). Va dentro de la pieza, por fuera de su borde (`aire`; con
// aire negativo, por dentro: el Inicio, donde no hay sitio alrededor).
import QtQuick

Rectangle {
    id: aro
    property Item de: null
    property real aire: 5
    property real grosor: 2
    property color color2: "#FFFFFF"
    readonly property bool _calma: typeof quieto !== "undefined" && quieto
    z: 50
    anchors.fill: parent; anchors.margins: -aire
    radius: de && de.radius !== undefined && de.radius > 0 ? Math.max(0, de.radius + aire) : height / 2
    color: "transparent"
    border.width: Math.max(1, grosor); border.color: color2
    opacity: de && de.activeFocus ? 0.9 : 0
    visible: opacity > 0.01
    Behavior on opacity { NumberAnimation { duration: aro._calma ? 0 : 140; easing.type: Easing.OutCubic } }
}
