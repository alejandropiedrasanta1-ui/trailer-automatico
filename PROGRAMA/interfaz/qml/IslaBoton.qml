// (25-dic, estilo «Isla») UN BOTÓN: pastilla blanca (lo principal o lo encendido) o gris muy oscura (lo demás), con texto, icono o los dos.
import QtQuick

Item {
    id: b
    property string texto: ""
    property string icono: ""
    property bool encendido: false               // blanco
    property bool apagado: false                 // no se puede pulsar
    property bool filo: false                    // elegido para mirar (un aro fino)
    property real tam: 27                        // letra
    property real k: 1
    property string familia: "Segoe UI"
    property color oscuro: "#1E1E21"
    property color gris: "#8E8E95"
    property real aire: 26
    property int peso: Font.DemiBold
    property real nIcono: 1.06
    property alias pulsado: m.pressed
    signal clic()
    height: 66 * k
    width: Math.max(height, texto === "" ? height : fila.width + 2 * aire * k)
    opacity: apagado ? 0.45 : 1
    scale: m.pressed ? 0.955 : 1
    Behavior on scale { NumberAnimation { duration: 130; easing.type: Easing.OutCubic } }
    Behavior on opacity { NumberAnimation { duration: 160 } }
    Accessible.role: Accessible.Button; Accessible.name: texto || icono
    Accessible.onPressAction: if (!apagado) b.clic()
    Rectangle { anchors.fill: parent; radius: height / 2; antialiasing: true; color: b.oscuro
        Rectangle { anchors.fill: parent; radius: parent.radius; antialiasing: true; color: "white"; opacity: m.containsMouse && !b.encendido && !b.apagado ? 0.09 : 0; Behavior on opacity { NumberAnimation { duration: 140 } } }
        Rectangle { id: luz; anchors.fill: parent; radius: parent.radius; antialiasing: true; color: "white"; opacity: b.encendido ? 1 : 0; Behavior on opacity { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } } }
        Rectangle { anchors.fill: parent; radius: parent.radius; antialiasing: true; color: "black"; opacity: m.containsMouse && b.encendido && !b.apagado ? 0.08 : 0; Behavior on opacity { NumberAnimation { duration: 140 } } } }
    Rectangle { anchors { fill: parent; margins: -4 * b.k } radius: height / 2; antialiasing: true; color: "transparent"; border.width: 2 * b.k; border.color: "white"; opacity: b.filo ? 1 : 0; Behavior on opacity { NumberAnimation { duration: 180 } } }
    Row {
        id: fila; anchors.centerIn: parent; spacing: 12 * b.k
        IslaIcono { visible: b.icono !== ""; anchors.verticalCenter: parent.verticalCenter; nombre: b.icono; tam: b.tam * b.nIcono * b.k; color: b.encendido ? "black" : b.gris; Behavior on color { ColorAnimation { duration: 180 } } }
        Text { visible: b.texto !== ""; anchors.verticalCenter: parent.verticalCenter; text: b.texto; font { family: b.familia; pixelSize: b.tam * b.k; weight: b.peso; letterSpacing: -0.02 * b.tam * b.k } color: b.encendido ? "black" : b.gris; Behavior on color { ColorAnimation { duration: 180 } } }
    }
    MouseArea { id: m; anchors.fill: parent; hoverEnabled: true; enabled: !b.apagado; cursorShape: Qt.PointingHandCursor; onClicked: b.clic() }
}
