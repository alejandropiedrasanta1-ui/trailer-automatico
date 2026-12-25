// (24-dic, la persona: «3 días de prueba gratis» y «menos texto, motion graphics») EL ANILLO DE LA LICENCIA, en su aviso (Popup.qml,
// forma «licencia»), sin explicar nada con palabras. `modo`:
//   ofrecer    tres arcos, uno por día: se encienden uno a uno y el número los cuenta        prueba  los tres, y se gastan hasta lo que queda
//   terminada  los tres se vacían y queda la llave                                          reloj   las agujas dan dos vueltas hacia atrás
//   clave      cuatro arcos, uno por grupo de la clave que se escribe; completos, la llave gira y se pone verde; mala, prueba a girar y no puede
// (25-dic) cada uno, una vez y quieto.
// Al pulsar «Empezar», el anillo vuela a la barra de arriba (Popup.vuelo) y ahí se queda (piezas.AroPrueba).
import QtQuick

Item {
    id: la
    property string modo: "ofrecer"
    property real parte: 1               // prueba: cuánto queda (0-1)
    property int n: 3
    property string que: "días"
    property int grupos: 0               // clave: los grupos completos (0-4)
    property bool mal: false             // clave: el servidor no la quiso (rojo hasta que se cambie)
    property real chico: 0               // 0-1: del tamaño del aviso al de la barra de arriba (sin «días», el trazo más grueso)
    property string letra: "Segoe UI"
    property bool vivo: true
    readonly property bool _calma: typeof quieto !== "undefined" && quieto
    readonly property int partes: modo === "clave" ? 4 : 3
    readonly property real paso: 360 / partes
    readonly property real hueco: 15 + 5 * chico
    readonly property real grosor: Math.max(1.6, width * (0.052 + 0.023 * chico))
    property real dibuja: 1              // hasta dónde se han encendido (al entrar)
    property real lleno: 1               // lo que queda encendido
    property real llave: 0               // 0-1: la llave a la vista
    readonly property bool completa: modo === "clave" && grupos >= 4 && !mal
    property color tono: "#E2B04F"        // (25-dic) en el estilo Isla, blanco
    property bool isla: false             // Isla: sin verde, sin la luz que da vueltas y sin rebotes
    readonly property color oro: mal ? (isla ? "#FF7A7F" : "#E5534B") : completa ? (isla ? "#FFFFFF" : "#5CD69A") : modo === "reloj" ? (isla ? "#6E6E75" : "#8E9A9E") : tono
    readonly property int bota_: isla ? Easing.OutQuint : Easing.OutBack

    function entra() {
        entrada.stop(); vacia.stop(); suelta.stop(); corre.stop(); recula.stop()
        lleno = modo === "prueba" && !_calma ? 1 : modo === "prueba" || modo === "reloj" ? parte : modo === "clave" ? grupos / 4 : 1
        llave = modo === "clave" ? 1 : 0
        if (_calma) { dibuja = 1; if (modo === "terminada") { lleno = 0; llave = 1 } return }
        dibuja = modo === "terminada" || modo === "clave" || modo === "reloj" ? 1 : 0
        if (modo === "terminada") vacia.restart()
        else if (modo === "clave") { dibujoLlave.scale = 0.4; suelta.restart() }
        else if (modo === "reloj") recula.restart()
        else entrada.restart()
    }
    onModoChanged: entra()
    onGruposChanged: if (modo === "clave") { corre.to = grupos / 4; corre.restart() }
    NumberAnimation { id: corre; target: la; property: "lleno"; duration: la._calma ? 0 : 320; easing.type: Easing.OutCubic }
    // un arco, un respiro, el siguiente: 1, 2, 3
    SequentialAnimation {
        id: entrada
        PauseAnimation { duration: 170 }
        NumberAnimation { target: la; property: "dibuja"; to: 1 / 3; duration: 330; easing.type: Easing.InOutCubic }
        PauseAnimation { duration: 60 }
        NumberAnimation { target: la; property: "dibuja"; to: 2 / 3; duration: 330; easing.type: Easing.InOutCubic }
        PauseAnimation { duration: 60 }
        NumberAnimation { target: la; property: "dibuja"; to: 1; duration: 380; easing.type: Easing.InOutCubic }
        PauseAnimation { duration: la.modo === "prueba" && la.parte < 1 ? 160 : 0 }
        NumberAnimation { target: la; property: "lleno"; to: la.modo === "prueba" ? la.parte : 1; duration: la.modo === "prueba" && la.parte < 1 ? 760 : 0; easing.type: Easing.InOutCubic }
    }
    SequentialAnimation {
        id: vacia
        PauseAnimation { duration: 320 }
        NumberAnimation { target: la; property: "lleno"; to: 0; duration: 1250; easing.type: Easing.InOutCubic }
        ScriptAction { script: dibujoLlave.scale = 0.4 }
        NumberAnimation { target: la; property: "llave"; to: 1; duration: 160 }
        NumberAnimation { target: dibujoLlave; property: "scale"; to: 1; duration: 380; easing.type: la.bota_; easing.overshoot: 2 }
    }
    NumberAnimation { id: suelta; target: dibujoLlave; property: "scale"; to: 1; duration: 380; easing.type: la.bota_; easing.overshoot: 2 }

    // (en Isla, un disco negro algo mayor: dentro del aviso no se nota y, al volar sobre el fondo claro, es una isla chica)
    Rectangle { anchors.fill: parent; anchors.margins: la.isla ? -la.grosor * 1.1 : la.grosor * 0.5; radius: width / 2; antialiasing: true; color: la.isla ? "#000000" : Qt.rgba(0, 0, 0, 0.28) }
    Repeater {
        model: la.partes
        Item {
            anchors.fill: parent
            readonly property real a: Math.max(index, (la.modo === "clave" ? 0 : 1 - la.lleno) * la.partes) - index
            readonly property real b: Math.min(index + 1, (la.modo === "clave" ? la.lleno : la.dibuja) * la.partes) - index
            readonly property real ini: -90 + la.hueco / 2 + index * la.paso
            Arco { anchors.fill: parent; grosor: la.grosor; color: "white"; opacity: 0.11; inicio: parent.ini; barrido: la.paso - la.hueco }
            Arco { anchors.fill: parent; grosor: la.grosor; color: la.oro; visible: parent.b - parent.a > 0.004
                inicio: parent.ini + parent.a * (la.paso - la.hueco); barrido: Math.max(0, parent.b - parent.a) * (la.paso - la.hueco) }
        }
    }
    // el número: cuenta los días que se encienden (o los que se van)
    Column {
        anchors.centerIn: parent
        spacing: -la.width * 0.035
        opacity: la.modo === "reloj" ? 0 : 1 - la.llave
        visible: opacity > 0.01
        Text {
            id: cifra
            anchors.horizontalCenter: parent.horizontalCenter
            readonly property int va: la.modo === "ofrecer" ? Math.max(1, Math.ceil(la.dibuja * 3 - 0.03))
                                    : la.modo === "terminada" ? Math.ceil(la.lleno * 3 - 0.03) : la.modo === "prueba" && /^d/.test(la.que) ? Math.max(la.n, Math.ceil(la.lleno * 3 - 0.03)) : la.n
            text: va
            onVaChanged: if (la.visible && !la._calma) bota.restart()
            color: "white"; font.family: la.letra; font.pixelSize: Math.round(la.width * 0.40); font.weight: la.isla ? Font.DemiBold : Font.ExtraBold
            font.features: ({ "tnum": 1 })
            SequentialAnimation { id: bota
                NumberAnimation { target: cifra; property: "scale"; from: la.isla ? 0.9 : 0.78; to: 1; duration: 300; easing.type: la.bota_; easing.overshoot: 2.4 } }
        }
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: qsTr(la.modo === "ofrecer" || la.modo === "terminada" ? (cifra.va === 1 ? "día" : "días") : la.que)
            color: la.isla ? "#A9A9B0" : la.oro; font.family: la.letra; font.pixelSize: Math.max(1, Math.round(la.width * 0.125)); font.weight: la.isla ? Font.Medium : Font.DemiBold
            opacity: 1 - la.chico * 2; visible: opacity > 0.01; height: implicitHeight * (1 - la.chico)
        }
    }
    Image {
        id: dibujoLlave
        anchors.centerIn: parent
        width: Math.round(la.width * 0.40); height: width
        opacity: la.llave; visible: opacity > 0.01
        source: "image://icono/llave/" + (la.mal ? (la.isla ? "FF7A7F" : "E5534B") : la.completa && !la.isla ? "5CD69A" : "FFFFFF") + "/" + Math.max(8, width); sourceSize: Qt.size(width * 2, height * 2); smooth: true
        rotation: la.completa ? 90 : 0                   // (la llave gira en la cerradura)
        Behavior on rotation { NumberAnimation { duration: la._calma ? 0 : 420; easing.type: la.bota_; easing.overshoot: 1.6 } }
        transform: Rotation { id: terca; origin.x: dibujoLlave.width / 2; origin.y: dibujoLlave.height / 2 }
    }
    onMalChanged: if (mal && !_calma) noGira.restart()
    SequentialAnimation { id: noGira                          // la quiere girar y no puede
        PauseAnimation { duration: 260 }
        NumberAnimation { target: terca; property: "angle"; to: 17; duration: 200; easing.type: Easing.OutCubic }
        NumberAnimation { target: terca; property: "angle"; to: 0; duration: 420; easing.type: Easing.InOutCubic } }
    // la fecha mal puesta: las agujas corren hacia atrás
    Item {
        anchors.fill: parent; visible: la.modo === "reloj"
        component Aguja: Rectangle {
            property real largo: 0.28
            width: la.grosor * 0.8; height: la.width * largo; radius: width / 2; color: "white"; antialiasing: true
            x: la.width / 2 - width / 2; y: la.height / 2 - height + width / 2; transformOrigin: Item.Bottom
        }
        Aguja { largo: 0.19; color: la.tono; rotation: 120 - 60 * la.atras }
        Aguja { rotation: -720 * la.atras }
    }
    property real atras: 1
    NumberAnimation { id: recula; target: la; property: "atras"; from: 0; to: 1; duration: 2300; easing.type: Easing.InOutCubic }
    // una luz que recorre el anillo mientras el aviso está vivo
    Item {
        id: luz; anchors.fill: parent; visible: la.vivo && !la._calma && la.dibuja >= 1 && la.modo !== "terminada" && !la.isla
        RotationAnimation on rotation { running: luz.visible; loops: Animation.Infinite; from: 0; to: 360; duration: 5200 }
        Rectangle { width: la.grosor * 0.62; height: width; radius: width / 2; color: "white"; opacity: 0.9
            x: la.width / 2 - width / 2; y: la.grosor / 2 - height / 2 }
    }
}
