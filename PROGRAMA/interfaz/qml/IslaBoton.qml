// (25-dic, estilo «Isla») UN BOTÓN: pastilla blanca (lo principal o lo encendido) o gris muy oscura (lo demás), con texto, icono o los dos.
import QtQuick

Item {
    id: b
    property string texto: ""
    property string icono: ""
    property string nombre: ""                   // lo que dice el lector de pantalla (sin él, su texto)
    property bool alterna: false                 // se pone y se quita: el lector dice si está puesto
    property string unidad: ""                   // detrás del texto, más suave: 30 «min»
    property real giro: 0                        // el icono, girado
    property bool encendido: false               // blanco
    property bool apagado: false                 // no se puede pulsar
    property bool filo: false                    // elegido para mirar (un aro fino)
    property real tam: 26                        // letra
    property real k: 1
    property string familia: "Segoe UI"
    property color oscuro: "#1E1E21"
    property color gris: "#9A9AA1"
    property real aire: 26
    property int peso: Font.DemiBold
    property real nIcono: 1.06
    property alias pulsado: m.pressed
    signal clic()
    height: 66 * k
    width: Math.max(height, texto === "" ? height : fila.width + 2 * aire * k)
    opacity: apagado ? 0.45 : 1
    scale: m.pressed ? 0.965 : 1
    Behavior on scale { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }
    Behavior on opacity { NumberAnimation { duration: 240 } }
    Accessible.role: alterna ? Accessible.CheckBox : Accessible.Button; Accessible.checked: alterna && encendido; Accessible.name: nombre || texto || ({ "mas": qsTr("Agregar"), "pie": qsTr("Vertical") })[icono] || icono
    Accessible.onPressAction: if (!apagado) b.clic()
    Estallido { id: chispaB; anchors.centerIn: parent; width: Math.max(b.width * 1.45, b.height * 3.2); height: width; n: 20; dura: 650; uno: "white"; dos: "#A9A9B0" }      // (29-dic, 3260) al pulsarlo, por detrás
    Rectangle { anchors.fill: parent; radius: height / 2; antialiasing: true; color: b.oscuro
        Rectangle { anchors.fill: parent; radius: parent.radius; antialiasing: true; color: "white"; opacity: m.containsMouse && !b.encendido && !b.apagado ? 0.09 : 0; Behavior on opacity { NumberAnimation { duration: 140 } } }
        Rectangle { id: luz; anchors.fill: parent; radius: parent.radius; antialiasing: true; color: "white"; opacity: b.encendido ? 1 : 0; Behavior on opacity { NumberAnimation { duration: 240; easing.type: Easing.OutCubic } } }
        Rectangle { anchors.fill: parent; radius: parent.radius; antialiasing: true; color: "black"; opacity: m.containsMouse && b.encendido && !b.apagado ? 0.08 : 0; Behavior on opacity { NumberAnimation { duration: 140 } } } }
    Rectangle { anchors { fill: parent; margins: -4 * b.k } radius: height / 2; antialiasing: true; color: "transparent"; border.width: 2 * b.k; border.color: "white"; opacity: b.filo ? 1 : 0; Behavior on opacity { NumberAnimation { duration: 240 } } }
    Row {
        id: fila; anchors.centerIn: parent; spacing: 12 * b.k
        IslaIcono { visible: b.icono !== ""; anchors.verticalCenter: parent.verticalCenter; nombre: b.icono; tam: b.tam * b.nIcono * b.k; rotation: b.giro; color: b.encendido ? "black" : b.gris; Behavior on color { ColorAnimation { duration: 240 } } }
        Row { visible: b.texto !== ""; anchors.verticalCenter: parent.verticalCenter; spacing: 5 * b.k
            Text { id: letra; text: b.texto; font { family: b.familia; pixelSize: Math.max(1, b.tam * b.k); weight: b.peso; letterSpacing: -0.02 * b.tam * b.k } color: b.encendido ? "black" : b.gris; Behavior on color { ColorAnimation { duration: 240 } } }
            Text { visible: b.unidad !== ""; anchors.baseline: letra.baseline; text: b.unidad; color: letra.color; opacity: 0.78; font { family: b.familia; pixelSize: Math.max(1, 22 * b.k); weight: Font.Medium } } }
    }
    MouseArea { id: m; anchors.fill: parent; hoverEnabled: true; enabled: !b.apagado; cursorShape: Qt.PointingHandCursor; onClicked: { chispaB.da(); b.clic() } }
}
