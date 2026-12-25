// (25-dic, estilo «Isla») BODA O XV: dos mitades iguales y una luz blanca que pasa de una a otra. Las palabras largas («Quinceañera») se ajustan.
import QtQuick

Rectangle {
    id: tipo
    property var opciones: []                    // [{clave, texto}]
    property string puesta: ""
    property real k: 1
    property string familia: "Segoe UI"
    signal elige(string cual)
    readonly property int cual: { for (var j = 0; j < opciones.length; j++) if (opciones[j].clave === puesta) return j; return 0 }
    readonly property real cada: (width - 10 * k) / Math.max(1, opciones.length)
    radius: height / 2; antialiasing: true; color: "#1E1E21"; visible: opciones.length > 1
    Rectangle { x: 5 * tipo.k + tipo.cual * tipo.cada; y: 5 * tipo.k; width: tipo.cada; height: parent.height - 10 * tipo.k; radius: height / 2; antialiasing: true; color: "white"; Behavior on x { NumberAnimation { duration: 520; easing.type: Easing.OutQuint } } }
    Repeater { model: tipo.opciones.length
        Text {
            id: rotulo; required property int index
            readonly property var o: tipo.opciones[index] || ({})
            readonly property bool es: index === tipo.cual
            x: 5 * tipo.k + index * tipo.cada + 12 * tipo.k; width: tipo.cada - 24 * tipo.k; height: tipo.height; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
            text: qsTr(o.texto || ""); elide: Text.ElideRight; fontSizeMode: Text.HorizontalFit; minimumPixelSize: Math.max(1, 15 * tipo.k); color: es ? "black" : "#9A9AA1"; Behavior on color { ColorAnimation { duration: 240 } }
            font { family: tipo.familia; pixelSize: Math.max(1, 26 * tipo.k); weight: Font.DemiBold; letterSpacing: -0.4 * tipo.k }
            Accessible.role: Accessible.RadioButton; Accessible.name: text; Accessible.checked: es; Accessible.onPressAction: tipo.elige(o.clave)
            MouseArea { x: -12 * tipo.k; width: tipo.cada; height: tipo.height; cursorShape: Qt.PointingHandCursor; onClicked: tipo.elige(rotulo.o.clave) }
        } }
}
