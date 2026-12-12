// (1.7, la persona: «QML / Qt Quick por partes») La barra del Inicio: el nombre | Vertical | Horizontal.
// Python (barra_qml.py) pone nombre, tam y radio, y escucha las señales nombreClic / plantillasClic / trailerClic /
// empezarClic.
// (1.9.32, 1-dic, la persona eligio la propuesta 3 de 10 de la sala de espera, «Fichas con su cuenta»: «elegantes y
// modernas, no tan IA») Una pastilla oscura y plana: a la izquierda el nombre; a la derecha Vertical y Horizontal como
// pastillas de contorno (encendidas: contorno blanco y lo que llevan; apagadas: tenues) y, en la sala de espera,
// «Empezar» blanco mate (conEmpezar). Sin vidrio, sin destellos y sin el foco que seguia al raton.
import QtQuick

Item {
    id: raiz
    property string nombre: "Pon el nombre"
    property string ayudaNombre: ""
    property string familia: "Segoe UI"
    property int tam: 18            // letra (px de piezas.px(36))
    property int radio: 20          // (ya no se usa: la barra es una pastilla entera)
    property int icono: 23
    // (1.8.5, la persona: «puedo seleccionar los dos, plantillas y tráiler») cada uno se ENCIENDE cuando esta elegido
    // y dice que lleva
    property bool plantillasOn: false
    property string plantillasDetalle: ""
    property bool trailerOn: true
    property string trailerDetalle: ""
    property bool conEmpezar: false // (1.9.32) en la sala de espera: «Empezar» dentro de la barra
    property bool activa: true      // (1.9.12) barra_qml la pone: ventana en uso
    signal nombreClic()
    signal plantillasClic()
    signal trailerClic()
    signal empezarClic()

    readonly property bool _quieto: typeof quieto !== "undefined" && quieto
    readonly property int alto: Math.round(height * 0.74)       // las pastillas de dentro

    // entra subiendo y aclarandose
    opacity: 0
    transform: Translate { id: subir; y: 14 }
    Component.onCompleted: entrada.start()
    ParallelAnimation {
        id: entrada
        NumberAnimation { target: raiz; property: "opacity"; to: 1; duration: 240; easing.type: Easing.OutCubic }
        NumberAnimation { target: subir; property: "y"; to: 0; duration: 320; easing.type: Easing.OutQuint }
    }

    Rectangle {
        id: fondo
        anchors.fill: parent
        radius: height / 2
        color: Qt.rgba(16 / 255, 17 / 255, 18 / 255, 0.62)
        border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.09)
    }

    // ---------------------------------------------------------------- el nombre
    Item {
        id: zonaNombre
        anchors.left: parent.left; anchors.right: botones.left; anchors.rightMargin: raiz.tam
        height: parent.height
        readonly property bool invita: raiz.nombre.indexOf("Pon ") === 0
        Rectangle {
            anchors.fill: parent; anchors.margins: Math.round(raiz.height * 0.13); radius: height / 2
            color: "white"; opacity: zN.containsMouse ? 0.05 : 0
            Behavior on opacity { NumberAnimation { duration: 200; easing.type: Easing.OutCubic } }
        }
        Row {
            x: raiz.tam * 1.6; anchors.verticalCenter: parent.verticalCenter
            spacing: raiz.tam * 0.7
            scale: zN.pressed ? 0.97 : 1
            Behavior on scale { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }
            Image { anchors.verticalCenter: parent.verticalCenter; width: raiz.icono * 0.8; height: width
                source: "image://icono/lapiz/E2B04F/" + Math.round(width); sourceSize: Qt.size(width * 4, height * 4); smooth: true }
            Text {
                anchors.verticalCenter: parent.verticalCenter
                text: qsTr(raiz.nombre)
                color: zonaNombre.invita ? "#8E9A9E" : "#F1F5F6"
                font.family: raiz.familia; font.pixelSize: raiz.tam
                font.weight: zonaNombre.invita ? Font.Normal : Font.DemiBold
                elide: Text.ElideRight
                width: Math.min(implicitWidth, zonaNombre.width - raiz.tam * 4)
            }
        }
        MouseArea { id: zN; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: raiz.nombreClic() }
    }

    // ---------------------------------------------------------------- Vertical, Horizontal y Empezar
    Row {
        id: botones
        anchors.right: parent.right; anchors.rightMargin: Math.round((raiz.height - raiz.alto) / 2)
        anchors.verticalCenter: parent.verticalCenter
        spacing: Math.round(raiz.tam * 0.45)
        Pastilla {
            texto: "Vertical"; iconoNombre: "claqueta"
            encendida: raiz.plantillasOn; detalle: raiz.plantillasDetalle
            onClic: raiz.plantillasClic()
        }
        Pastilla {
            texto: "Horizontal"; iconoNombre: "play"
            encendida: raiz.trailerOn; detalle: raiz.trailerDetalle
            onClic: raiz.trailerClic()
        }
        // «Empezar»: entra abriendose a lo ancho (y se va cerrandose) cuando hay sala de espera
        Item {
            id: hueco
            height: raiz.alto
            width: raiz.conEmpezar ? empezar.implicitWidth : 0
            visible: width > 1
            clip: true
            Behavior on width { NumberAnimation { duration: raiz._quieto ? 0 : 320; easing.type: Easing.OutCubic } }
            Rectangle {
                id: empezar
                implicitWidth: filaE.implicitWidth + raiz.tam * 2.6
                width: implicitWidth; height: parent.height; radius: height / 2
                color: zE.containsMouse ? "#FFFFFF" : "#F4F5F5"
                opacity: raiz.conEmpezar ? 1 : 0
                Behavior on opacity { NumberAnimation { duration: 240; easing.type: Easing.OutCubic } }
                scale: zE.pressed ? 0.96 : 1
                Behavior on scale { NumberAnimation { duration: zE.pressed ? 90 : 260; easing.type: Easing.OutBack; easing.overshoot: 2.0 } }
                Row {
                    id: filaE
                    anchors.centerIn: parent; spacing: raiz.tam * 0.55
                    Image { anchors.verticalCenter: parent.verticalCenter; width: raiz.icono * 0.62; height: width
                        source: "image://icono/play/0B0D0E/" + Math.round(width); sourceSize: Qt.size(width * 4, height * 4); smooth: true }
                    Text { anchors.verticalCenter: parent.verticalCenter; text: qsTr("Empezar"); color: "#0B0D0E"
                        font.family: raiz.familia; font.pixelSize: Math.round(raiz.tam * 1.02); font.weight: Font.DemiBold }
                }
                MouseArea { id: zE; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: raiz.empezarClic() }
            }
        }
    }

    // ------------------------------------------------------------------ una pastilla de formato (encendida o no)
    component Pastilla: Rectangle {
        id: p
        property string texto: ""
        property string iconoNombre: ""
        property string detalle: ""
        property bool encendida: false
        signal clic()
        height: raiz.alto
        width: fila.implicitWidth + raiz.tam * 2.2
        radius: height / 2
        color: zona.containsMouse ? Qt.rgba(1, 1, 1, 0.07) : (p.encendida ? Qt.rgba(1, 1, 1, 0.04) : "transparent")
        Behavior on color { ColorAnimation { duration: 200 } }
        border.width: 1
        border.color: p.encendida ? Qt.rgba(1, 1, 1, 0.62) : Qt.rgba(1, 1, 1, zona.containsMouse ? 0.22 : 0.10)
        Behavior on border.color { ColorAnimation { duration: 220 } }
        scale: zona.pressed ? 0.96 : 1
        Behavior on scale { NumberAnimation { duration: zona.pressed ? 90 : 260; easing.type: Easing.OutBack; easing.overshoot: 2.0 } }
        Row {
            id: fila
            anchors.centerIn: parent; spacing: raiz.tam * 0.55
            Image { anchors.verticalCenter: parent.verticalCenter; width: raiz.icono * 0.62; height: width
                opacity: p.encendida ? 1 : 0.55
                source: "image://icono/" + p.iconoNombre + "/F1F5F6/" + Math.round(width); sourceSize: Qt.size(width * 4, height * 4); smooth: true }
            Text { anchors.verticalCenter: parent.verticalCenter; text: p.texto
                color: p.encendida ? "#FFFFFF" : "#8E9A9E"
                Behavior on color { ColorAnimation { duration: 200 } }
                font.family: raiz.familia; font.pixelSize: Math.round(raiz.tam * 0.92); font.weight: p.encendida ? Font.DemiBold : Font.Normal }
            Text { anchors.verticalCenter: parent.verticalCenter; visible: p.encendida && p.detalle !== ""; text: qsTr(p.detalle)
                color: "#9DA9AD"; font.family: raiz.familia; font.pixelSize: Math.round(raiz.tam * 0.66) }
        }
        MouseArea { id: zona; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: p.clic() }
    }
}
