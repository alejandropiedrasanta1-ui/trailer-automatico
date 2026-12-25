// (25-dic, estilo «Isla») UNA PLANTILLA en la fila: lo que dura; las que subió la persona llevan además su cara. Blanca, se usa.
import QtQuick

Item {
    id: past
    property string texto: ""
    property string cara: ""
    property bool encendido: false
    property real k: 1
    property string familia: "Segoe UI"
    signal clic()
    height: 68 * k
    width: cara === "" ? Math.max(height, letra.width + 54 * k) : letra.width + 92 * k
    scale: toca.pressed ? 0.955 : 1; Behavior on scale { NumberAnimation { duration: 130; easing.type: Easing.OutCubic } }
    Accessible.role: Accessible.Button; Accessible.name: texto; Accessible.onPressAction: past.clic()
    Rectangle { anchors.fill: parent; radius: height / 2; antialiasing: true; color: "#1E1E21"
        Rectangle { anchors.fill: parent; radius: parent.radius; antialiasing: true; color: "white"; opacity: past.encendido ? 1 : toca.containsMouse ? 0.09 : 0; Behavior on opacity { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } } } }
    IslaFoto { visible: past.cara !== ""; x: 9 * past.k; anchors.verticalCenter: parent.verticalCenter; width: 50 * past.k; height: width; radio: width / 2; fuente: past.cara; lado: 200; viva: false; funde: 0; base: "#2C2C31" }
    Text { id: letra; x: past.cara === "" ? (past.width - width) / 2 : 70 * past.k; anchors.verticalCenter: parent.verticalCenter; text: past.texto; color: past.encendido ? "black" : "#8E8E95"; Behavior on color { ColorAnimation { duration: 180 } }
        font { family: past.familia; pixelSize: Math.max(1, 27 * past.k); weight: Font.DemiBold; letterSpacing: -0.5 * past.k } }
    MouseArea { id: toca; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: past.clic() }
}
