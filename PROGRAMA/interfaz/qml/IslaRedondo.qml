// (25-dic, estilo «Isla») Un botón redondo y oscuro, para encima de una foto.
import QtQuick

Item {
    id: r
    property string icono: ""
    property string nombre: ""                   // lo que dice el lector de pantalla
    property real k: 1
    property real lado: 52
    property bool blanco: false
    property color fondo: "#A6101012"
    signal clic()
    width: lado * k; height: width
    scale: m.pressed ? 0.94 : m.containsMouse ? 1.05 : 1; Behavior on scale { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }
    Accessible.role: Accessible.Button; Accessible.name: nombre || ({ "x": qsTr("Quitar"), "mas": qsTr("Agregar"), "play": qsTr("Ver"), "corte": qsTr("Editar") })[icono] || icono; Accessible.onPressAction: r.clic()
    Rectangle { anchors.fill: parent; radius: width / 2; antialiasing: true; color: r.blanco ? "white" : r.fondo }
    IslaIcono { anchors.centerIn: parent; anchors.horizontalCenterOffset: r.icono === "play" ? r.width * 0.02 : 0; nombre: r.icono; tam: r.lado * 0.46 * r.k; color: r.blanco ? "black" : "white" }
    MouseArea { id: m; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: r.clic() }
}
