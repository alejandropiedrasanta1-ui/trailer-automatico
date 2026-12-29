// (25-dic, estilo «Isla») El interruptor: blanco encendido, gris apagado. Al apretar (`aprieta`), la bola se estira hacia donde va a ir.
import QtQuick

Item {
    id: s
    property bool si: false
    property bool aprieta: false
    property real k: 1
    width: 62 * k; height: 36 * k
    property bool _ya: false
    Component.onCompleted: _ya = true
    onSiChanged: if (_ya && si) chispaE.da(150)                 // (29-dic, 3260) al encender
    Estallido { id: chispaE; x: s.width - 18 * s.k - width / 2; anchors.verticalCenter: parent.verticalCenter; width: 170 * s.k; height: width; n: 14; dura: 650; uno: "white"; dos: "#A9A9B0" }
    Rectangle { anchors.fill: parent; radius: height / 2; antialiasing: true; color: "#2C2C31"
        Rectangle { anchors.fill: parent; radius: height / 2; antialiasing: true; color: "white"; opacity: s.si ? 1 : 0; Behavior on opacity { NumberAnimation { duration: 240 } } }
        Rectangle { width: (s.aprieta ? 35 : 28) * s.k; height: 28 * s.k; radius: height / 2; antialiasing: true; y: (parent.height - height) / 2; x: s.si ? parent.width - width - 4 * s.k : 4 * s.k; color: s.si ? "black" : "#8A8A92"
            Behavior on x { NumberAnimation { duration: 320; easing.type: Easing.OutQuint } } Behavior on width { NumberAnimation { duration: 200; easing.type: Easing.OutCubic } } Behavior on color { ColorAnimation { duration: 240 } } } }
}
