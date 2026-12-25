// (25-dic, estilo «Isla») El interruptor: blanco encendido, gris apagado.
import QtQuick

Item {
    id: s
    property bool si: false
    property real k: 1
    width: 62 * k; height: 36 * k
    Rectangle { anchors.fill: parent; radius: height / 2; antialiasing: true; color: "#2C2C31"
        Rectangle { anchors.fill: parent; radius: height / 2; antialiasing: true; color: "white"; opacity: s.si ? 1 : 0; Behavior on opacity { NumberAnimation { duration: 200 } } }
        Rectangle { width: 28 * s.k; height: width; radius: width / 2; antialiasing: true; y: (parent.height - height) / 2; x: s.si ? parent.width - width - 4 * s.k : 4 * s.k; color: s.si ? "black" : "#8A8A92"
            Behavior on x { NumberAnimation { duration: 260; easing.type: Easing.OutQuint } } Behavior on color { ColorAnimation { duration: 180 } } } }
}
