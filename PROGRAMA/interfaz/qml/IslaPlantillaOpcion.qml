// (25-dic, estilo «Isla») UNA OPCIÓN de la plantilla: siempre del mismo ancho (el texto se ajusta). Blanca, puesta. «abre», lleva a elegir algo.
import QtQuick

Item {
    id: op
    property string texto: ""
    property string icono: ""
    property bool encendido: false
    property bool apagado: false                 // no la admite
    property bool fija: false                    // ya la trae: puesta y sin tocar
    property bool abre: false
    property real k: 1
    property string familia: "Segoe UI"
    signal clic()
    height: 64 * k
    readonly property bool sirve: !apagado && !fija
    opacity: fija ? 0.6 : apagado ? 0.32 : 1
    scale: toca.pressed ? 0.965 : 1
    Behavior on scale { NumberAnimation { duration: 130; easing.type: Easing.OutCubic } }
    Behavior on opacity { NumberAnimation { duration: 260 } }
    Accessible.role: abre ? Accessible.Button : Accessible.CheckBox; Accessible.name: texto; Accessible.checked: encendido || fija; Accessible.onPressAction: if (sirve) op.clic()
    Rectangle { anchors.fill: parent; radius: height / 2; antialiasing: true; color: "#1E1E21"
        Rectangle { anchors.fill: parent; radius: parent.radius; antialiasing: true; color: "white"; opacity: op.encendido ? 1 : toca.containsMouse ? 0.09 : 0; Behavior on opacity { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } } } }
    IslaIcono { x: 18 * op.k; anchors.verticalCenter: parent.verticalCenter; nombre: op.fija ? "ok" : op.icono; tam: 24 * op.k; color: letra.color }
    Text { id: letra; x: 51 * op.k; width: parent.width - x - 13 * op.k; height: parent.height; verticalAlignment: Text.AlignVCenter; text: op.texto; elide: Text.ElideRight; fontSizeMode: Text.HorizontalFit; minimumPixelSize: Math.max(1, 17 * op.k)
        color: op.encendido ? "black" : op.abre || op.fija ? "white" : "#8E8E95"; Behavior on color { ColorAnimation { duration: 180 } }
        font { family: op.familia; pixelSize: Math.max(1, 23 * op.k); weight: Font.DemiBold; letterSpacing: -0.4 * op.k } }
    MouseArea { id: toca; anchors.fill: parent; hoverEnabled: true; enabled: op.sirve; cursorShape: Qt.PointingHandCursor; onClicked: op.clic() }
}
