// (24-dic, la persona: «menos texto es mejor, en vez de texto motion graphics») EL NOMBRE, DONDE VA: el cuadro de «¿De quién es?»
// explicaba con una frase que el nombre sale en los títulos; ahora se ve salir, en vivo, en una portada chica mientras se escribe
// (Popup.qml, forma «nombre»). Es un ejemplo del título: el diseño de verdad lo pone cada plantilla.
import QtQuick
import QtQuick.Effects

Item {
    id: pn
    property string nombre: ""
    property string sin: ""              // lo que sale si no se pone nombre
    property string tipo: "boda"
    property string iso: ""              // AAAA-MM-DD
    property string fondo: ""            // url de la foto
    property string letraNombre: ""      // url de la fuente del nombre
    property string familia: "Segoe UI"
    property bool vivo: true
    property bool isla: false            // (25-dic) el estilo «Isla»: sin filo ni letra dorados
    readonly property bool _calma: typeof quieto !== "undefined" && quieto
    readonly property var arriba: ({ "xv": "MIS XV AÑOS", "boda": "NUESTRA BODA", "bautizo": "MI BAUTIZO", "graduacion": "MI GRADUACIÓN", "cumple": "MI CUMPLEAÑOS" })
    readonly property var meses: ["ENE", "FEB", "MAR", "ABR", "MAY", "JUN", "JUL", "AGO", "SEP", "OCT", "NOV", "DIC"]
    readonly property string pone: nombre.trim() !== "" ? nombre.trim().replace(/\s+y\s+/i, " & ") : sin
    implicitHeight: width * 9 / 16; height: implicitHeight
    onPoneChanged: if (vivo && !_calma) late.restart()
    onTipoChanged: if (vivo && !_calma) cruza.restart()
    // (26-dic, VISTO en el registro) sin letra no se pide ninguna: al cambiar de aviso quedaba vacía y Qt la buscaba («Cannot load font: ""»)
    FontLoader { id: letra }
    function _letra() { if (letraNombre !== "") letra.source = letraNombre }
    onLetraNombreChanged: _letra()
    Component.onCompleted: _letra()

    Rectangle { id: mascara; anchors.fill: parent; radius: marco.radius; color: "white"; visible: false; layer.enabled: true }
    MultiEffect { anchors.fill: parent; source: marco; maskEnabled: true; maskSource: mascara; maskThresholdMin: 0.5; maskSpreadAtMin: 1.0 }   // esquinas redondas de verdad
    Rectangle { id: marco; anchors.fill: parent; radius: pn.height * 0.075; color: "#0B0D0E"; clip: true; visible: false; layer.enabled: true
        Image {
            id: foto
            anchors.fill: parent; source: pn.fondo; fillMode: Image.PreserveAspectCrop; asynchronous: true; smooth: true
            sourceSize.width: 900; opacity: status === Image.Ready ? 0.62 : 0
            Behavior on opacity { NumberAnimation { duration: 260 } }
            transformOrigin: Item.Center; scale: 1.04
            SequentialAnimation on scale { running: pn.vivo && !pn._calma; loops: Animation.Infinite
                NumberAnimation { to: 1.12; duration: 7000; easing.type: Easing.InOutSine }
                NumberAnimation { to: 1.04; duration: 7000; easing.type: Easing.InOutSine } }
        }
        Rectangle { anchors.fill: parent; gradient: Gradient {
            GradientStop { position: 0; color: Qt.rgba(0, 0, 0, 0.42) } GradientStop { position: 0.5; color: Qt.rgba(0, 0, 0, 0.24) }
            GradientStop { position: 1; color: Qt.rgba(0, 0, 0, 0.62) } } }
    }
    Rectangle { anchors.fill: parent; radius: marco.radius; color: "transparent"; visible: !pn.isla; border.width: Math.max(1, pn.height * 0.006); border.color: Qt.rgba(226 / 255, 176 / 255, 79 / 255, 0.55) }

    Column {
        id: titulo
        anchors.centerIn: parent; width: parent.width * 0.86; spacing: pn.height * 0.015
        Text {
            anchors.horizontalCenter: parent.horizontalCenter; visible: text !== ""
            text: pn.arriba[pn.tipo] || ""
            color: pn.isla ? "#F4F5F5" : "#F1D9A6"; font.family: pn.familia; font.pixelSize: Math.max(8, pn.height * 0.062); font.weight: Font.DemiBold; font.letterSpacing: pn.height * 0.022
        }
        Text {
            id: nom
            width: parent.width; height: pn.height * 0.36
            horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
            text: pn.pone; color: "white"; opacity: pn.nombre.trim() !== "" ? 1 : 0.5
            font.family: letra.status === FontLoader.Ready ? letra.name : pn.familia
            font.pixelSize: pn.height * 0.30; fontSizeMode: Text.Fit; minimumPixelSize: Math.max(9, pn.height * 0.11); maximumLineCount: 1
            Behavior on opacity { NumberAnimation { duration: 200 } }
        }
        Row {
            anchors.horizontalCenter: parent.horizontalCenter; spacing: pn.height * 0.05
            opacity: pn.iso !== "" ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: 220 } }
            Rectangle { width: pn.width * 0.09; height: Math.max(1, pn.height * 0.004); color: pn.isla ? Qt.rgba(1, 1, 1, 0.6) : "#E2B04F"; anchors.verticalCenter: parent.verticalCenter }
            Text {
                readonly property var p: pn.iso.split("-")
                text: p.length === 3 ? p[2] + "  " + (pn.meses[parseInt(p[1], 10) - 1] || "") + "  " + p[0] : " "
                color: "#F4F5F5"; font.family: pn.familia; font.pixelSize: Math.max(8, pn.height * 0.066); font.letterSpacing: pn.height * 0.01
                font.features: ({ "tnum": 1 })
            }
            Rectangle { width: pn.width * 0.09; height: Math.max(1, pn.height * 0.004); color: pn.isla ? Qt.rgba(1, 1, 1, 0.6) : "#E2B04F"; anchors.verticalCenter: parent.verticalCenter }
        }
    }
    // al escribir, la letra nueva entra con un golpe corto; al cambiar de tipo, el título entero vuelve a entrar
    SequentialAnimation { id: late
        NumberAnimation { target: nom; property: "scale"; from: 1.035; to: 1; duration: 200; easing.type: Easing.OutCubic } }
    ParallelAnimation { id: cruza
        NumberAnimation { target: titulo; property: "opacity"; from: 0; to: 1; duration: 320; easing.type: Easing.OutCubic }
        NumberAnimation { target: titulo; property: "scale"; from: 0.94; to: 1; duration: 420; easing.type: Easing.OutQuint } }
}
