// (25-dic, estilo «Isla») UNA OPCIÓN de la columna derecha (Horizontal y Vertical), con su interruptor o, si `abre`, con lo elegido (`valor`) y una punta de
// flecha: lleva a escoger. «fija»: la plantilla ya lo trae, no se toca. «apagada»: no la admite.
import QtQuick
import QtQuick.Shapes

Item {
    id: llave
    property string texto: ""
    property string icono: ""
    property bool si: false
    property bool fija: false
    property bool apagada: false
    property bool abre: false
    property string valor: ""
    readonly property bool sirve: !fija && !apagada
    readonly property bool claro: si || abre
    property real k: 1
    property string familia: "Segoe UI"
    signal clic()
    width: 312 * k; height: 66 * k
    opacity: apagada ? 0.34 : fija ? 0.6 : 1; Behavior on opacity { NumberAnimation { duration: 240 } }
    Accessible.role: abre ? Accessible.Button : Accessible.CheckBox; Accessible.name: abre ? texto + ": " + valor : texto; Accessible.checked: si; Accessible.onPressAction: if (sirve) llave.clic()
    Rectangle { anchors.fill: parent; radius: 26 * llave.k; antialiasing: true; color: toca.pressed ? "#222226" : "#19191C"; opacity: toca.containsMouse ? 1 : 0; Behavior on opacity { NumberAnimation { duration: 140 } } }
    IslaIcono { x: 18 * llave.k; anchors.verticalCenter: parent.verticalCenter; nombre: llave.icono; tam: 27 * llave.k; color: llave.claro ? "white" : "#7A7A82"; Behavior on color { ColorAnimation { duration: 240 } } }
    Text { x: 60 * llave.k; width: (llave.abre ? elegido.x : inter.x) - x - 10 * llave.k; height: parent.height; verticalAlignment: Text.AlignVCenter; text: llave.texto; elide: Text.ElideRight; fontSizeMode: Text.HorizontalFit; minimumPixelSize: Math.max(1, 17 * llave.k)
        color: llave.claro ? "white" : "#9A9AA1"; Behavior on color { ColorAnimation { duration: 240 } } font { family: llave.familia; pixelSize: Math.max(1, 26 * llave.k); weight: Font.Medium } }
    IslaInterruptor { id: inter; visible: !llave.abre; aprieta: toca.pressed; anchors { right: parent.right; rightMargin: 14 * llave.k; verticalCenter: parent.verticalCenter } k: llave.k; si: llave.si }
    Text { id: elegido; visible: llave.abre; anchors { right: parent.right; rightMargin: 40 * llave.k; verticalCenter: parent.verticalCenter } width: Math.min(implicitWidth, llave.width - 190 * llave.k); elide: Text.ElideRight; text: llave.valor; color: "#9A9AA1"; font { family: llave.familia; pixelSize: Math.max(1, 22 * llave.k); weight: Font.Medium } }
    Shape { visible: llave.abre; width: 8; height: 14; scale: llave.k; transformOrigin: Item.Right; anchors { right: parent.right; rightMargin: 18 * llave.k + (toca.containsMouse ? -3 * llave.k : 0); verticalCenter: parent.verticalCenter } preferredRendererType: Shape.CurveRenderer
        Behavior on anchors.rightMargin { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }
        ShapePath { strokeColor: "#9A9AA1"; strokeWidth: 2.2; fillColor: "transparent"; capStyle: ShapePath.RoundCap; joinStyle: ShapePath.RoundJoin; PathSvg { path: "M1 1 L7 7 L1 13" } } }
    MouseArea { id: toca; anchors.fill: parent; hoverEnabled: true; enabled: llave.sirve; cursorShape: Qt.PointingHandCursor; onClicked: llave.clic() }
}
