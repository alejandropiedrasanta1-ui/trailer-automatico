// (25-dic, estilo «Isla») LA MUESTRA VIVA de cada estilo de la ventana, en Ajustes: «isla», claro, con la pieza negra que se abre; «clasico», oscuro,
// con su aro que se traza y su barra que sale. t: de 0 (recién llegada) a 1 (quieta).
import QtQuick
import "isla_iconos.js" as I

Rectangle {
    id: e
    property string cual: "isla"
    property real k: 1
    property real t: 1
    readonly property bool isla: cual === "isla"
    function su(a, b) { return I.suave(t, a, b) }
    radius: 15 * k; antialiasing: true
    gradient: Gradient { GradientStop { position: 0; color: e.isla ? "#F6F6F8" : "#0B2A29" } GradientStop { position: 1; color: e.isla ? "#DADADF" : "#050709" } }
    Item {
        anchors.fill: parent; visible: e.isla
        Rectangle { id: pz; readonly property real f: e.su(0.1, 0.8); anchors.horizontalCenter: parent.horizontalCenter; y: e.height * 0.44 - height / 2; width: e.width * (0.24 + 0.44 * f); height: e.height * (0.13 + 0.37 * f); radius: Math.min(height / 2, 11 * e.k); color: "black"; antialiasing: true
            readonly property real m: 4.5 * e.k
            Rectangle { x: pz.m; y: pz.m; height: pz.height - 2 * pz.m; width: height; radius: 7 * e.k; antialiasing: true; opacity: e.su(0.5, 0.9); gradient: Gradient { GradientStop { position: 0; color: "#E9C6A6" } GradientStop { position: 1; color: "#A4684A" } } }
            Repeater { model: [[0.27, 0.12, 0.62], [0.55, 0.2, 1]]
                Rectangle { required property var modelData; required property int index; x: pz.height + 2 * e.k; y: pz.height * modelData[0]; height: pz.height * modelData[1]; width: Math.max(0, (pz.width - x - pz.m * 2)) * modelData[2] * e.su(0.55 + 0.12 * index, 0.88 + 0.12 * index); radius: height / 2; color: "white"; antialiasing: true } } }
        Rectangle { anchors.horizontalCenter: parent.horizontalCenter; y: e.height * 0.82; width: e.width * 0.22; height: e.height * 0.075; radius: height / 2; color: "black"; antialiasing: true }
    }
    Item {
        anchors.fill: parent; visible: !e.isla
        Rectangle { id: orbe; width: e.height * 0.46; height: width; radius: width / 2; anchors.horizontalCenter: parent.horizontalCenter; y: e.height * 0.13; color: "#0F6B52"; antialiasing: true
            Rectangle { anchors.centerIn: parent; width: parent.width * 0.5 * (0.6 + 0.4 * e.su(0.2, 0.9)); height: width; radius: width / 2; color: "#2FD39B"; opacity: 0.85; antialiasing: true }
            Arco { anchors.fill: parent; grosor: Math.max(1.5, 3 * e.k); color: "#D9A94A"; inicio: -90; barrido: 360 * e.su(0.05, 0.85) } }
        Rectangle { anchors.horizontalCenter: parent.horizontalCenter; y: e.height * 0.74; width: e.width * (0.3 + 0.4 * e.su(0.3, 1)); height: e.height * 0.13; radius: height / 2; color: "#1B2426"; antialiasing: true; border { width: 1; color: "#5A6B6C" } }
    }
}
