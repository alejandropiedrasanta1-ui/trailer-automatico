// (25-dic) La muestra de cada estilo de la ventana, dibujada: «clasico» (oscuro, el astrolabio y su barra) o «isla» (claro, la pieza negra).
// La usan Ajustes de los dos estilos.
import QtQuick

Item {
    id: e
    property string cual: "isla"
    property real k: 1
    property real radio: 24
    Rectangle {
        anchors.fill: parent; radius: e.radio * e.k; antialiasing: true; clip: true
        gradient: Gradient { GradientStop { position: 0; color: e.cual === "isla" ? "#F6F6F8" : "#0B2A29" } GradientStop { position: 1; color: e.cual === "isla" ? "#DEDEE3" : "#050709" } }
        // Isla
        Rectangle { visible: e.cual === "isla"; anchors.centerIn: parent; anchors.verticalCenterOffset: -parent.height * 0.05; width: parent.width * 0.66; height: parent.height * 0.46; radius: height * 0.34; color: "black"; antialiasing: true
            Rectangle { x: parent.height * 0.12; y: x; width: parent.height - 2 * x; height: width; radius: width * 0.3; antialiasing: true; gradient: Gradient { GradientStop { position: 0; color: "#E9C6A6" } GradientStop { position: 1; color: "#A4684A" } } }
            Rectangle { x: parent.height * 1.08; y: parent.height * 0.24; width: parent.width - x - parent.height * 0.22; height: parent.height * 0.13; radius: height / 2; color: "white" }
            Rectangle { x: parent.height * 1.08; y: parent.height * 0.62; width: parent.width - x - parent.height * 0.22; height: parent.height * 0.2; radius: height / 2; color: "white" } }
        Rectangle { visible: e.cual === "isla"; anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: parent.height * 0.08 } width: parent.width * 0.24; height: parent.height * 0.08; radius: height / 2; color: "black"; antialiasing: true }
        // el de siempre
        Rectangle { visible: e.cual !== "isla"; anchors.horizontalCenter: parent.horizontalCenter; y: parent.height * 0.17; width: parent.height * 0.44; height: width; radius: width / 2; antialiasing: true; color: "#0F6B52"; border { width: Math.max(1.5, 3.4 * e.k); color: "#D9A94A" }
            Rectangle { anchors.centerIn: parent; width: parent.width * 0.5; height: width; radius: width / 2; antialiasing: true; color: "#2FD39B"; opacity: 0.85 } }
        Rectangle { visible: e.cual !== "isla"; anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: parent.height * 0.12 } width: parent.width * 0.7; height: parent.height * 0.14; radius: height / 2; antialiasing: true; color: "#1B2426"; border { width: 1; color: "#5A6B6C" } }
    }
}
