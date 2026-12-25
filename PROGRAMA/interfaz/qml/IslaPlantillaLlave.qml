// (25-dic, estilo «Isla») UNA OPCIÓN con su interruptor (la columna de Vertical). «fija»: la plantilla ya lo trae, no se toca.
import QtQuick

Item {
    id: llave
    property string texto: ""
    property string icono: ""
    property bool si: false
    property bool fija: false
    property real k: 1
    property string familia: "Segoe UI"
    signal clic()
    width: 312 * k; height: 66 * k
    opacity: fija ? 0.5 : 1; Behavior on opacity { NumberAnimation { duration: 260 } }
    Accessible.role: Accessible.CheckBox; Accessible.name: texto; Accessible.checked: si; Accessible.onPressAction: if (!fija) llave.clic()
    Rectangle { anchors.fill: parent; radius: 26 * llave.k; antialiasing: true; color: "#19191C"; opacity: toca.containsMouse ? 1 : 0; Behavior on opacity { NumberAnimation { duration: 140 } } }
    IslaIcono { x: 18 * llave.k; anchors.verticalCenter: parent.verticalCenter; nombre: llave.icono; tam: 27 * llave.k; color: llave.si ? "white" : "#6E6E76"; Behavior on color { ColorAnimation { duration: 200 } } }
    Text { x: 60 * llave.k; width: inter.x - x - 10 * llave.k; height: parent.height; verticalAlignment: Text.AlignVCenter; text: llave.texto; elide: Text.ElideRight; fontSizeMode: Text.HorizontalFit; minimumPixelSize: Math.max(1, 17 * llave.k)
        color: llave.si ? "white" : "#8E8E95"; Behavior on color { ColorAnimation { duration: 200 } } font { family: llave.familia; pixelSize: Math.max(1, 25 * llave.k); weight: Font.Medium } }
    IslaInterruptor { id: inter; anchors { right: parent.right; rightMargin: 14 * llave.k; verticalCenter: parent.verticalCenter } k: llave.k; si: llave.si }
    MouseArea { id: toca; anchors.fill: parent; hoverEnabled: true; enabled: !llave.fija; cursorShape: Qt.PointingHandCursor; onClicked: llave.clic() }
}
