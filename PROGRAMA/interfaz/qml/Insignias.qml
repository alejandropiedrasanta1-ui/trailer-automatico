// (24-dic, la persona, por tercera vez: «menos texto es mejor, en vez de texto motion graphics») LO QUE VA ENCONTRANDO: eran seis frases
// en fila («Oí aplausos en 10 tomas, vítores en 11 y risas en 2»); ahora cada hecho es su icono y su número. Llega volando desde la
// escena, cuenta hasta su cifra y brilla un momento, con su palabra debajo; a los pocos segundos la palabra se va y se queda tenue en su
// casilla. Si el mismo hecho trae otra cifra, cuenta en su sitio y vuelve a encenderse. Las reglas, en trailer_xv.INSIGNIAS.
//   Insignias { width: raiz.u(240); lista: raiz.insignias; filas: 3; tam: raiz.u(28); letra: raiz.familia; vivo: raiz.vivo }
import QtQuick
import QtQuick.Effects

Item {
    id: ins
    property var lista: []              // [{k, icono, n, texto, id}], en el orden en que llegaron
    property int columnas: 2
    property int filas: 5               // las que caben; si hay más, se van las que llevan más tiempo sin cambiar
    property real tam: 22
    property string letra: "Segoe UI"
    property bool vivo: true
    property point viene: Qt.point(-180, -50)      // de dónde llegan: hacia la escena
    readonly property bool _anima: vivo && !(typeof quieto !== "undefined" && quieto)
    readonly property real paso: tam * 1.98
    readonly property int cuantas: Math.min(modelo.count, columnas * Math.max(0, filas))
    implicitHeight: Math.ceil(cuantas / columnas) * paso
    height: implicitHeight
    ListModel { id: modelo }            // {k, icono, n, texto, serie, lugar, turno}
    onListaChanged: _pone()
    onFilasChanged: _coloca()
    onColumnasChanged: _coloca()
    function _pone() {
        var l = lista || [], i, j, van = {}, nuevas = 0
        for (i = 0; i < l.length; i++) van[l[i].k] = true
        for (j = modelo.count - 1; j >= 0; j--) if (!van[modelo.get(j).k]) modelo.remove(j)       // otro trabajo
        for (i = 0; i < l.length; i++) {
            for (j = 0; j < modelo.count && modelo.get(j).k !== l[i].k; j++);
            if (j === modelo.count)
                modelo.append({ "k": l[i].k, "icono": l[i].icono, "n": l[i].n, "texto": l[i].texto, "serie": l[i].id, "lugar": -1, "turno": nuevas++ })
            else if (modelo.get(j).serie !== l[i].id || modelo.get(j).n !== l[i].n)
                modelo.set(j, { "n": l[i].n, "texto": l[i].texto, "serie": l[i].id })
        }
        _coloca()
    }
    function _coloca() {                // las que caben, las más recientes, cada una en su orden de llegada
        var ids = [], j, caben = columnas * Math.max(0, filas)
        for (j = 0; j < modelo.count; j++) ids.push(modelo.get(j).serie)
        ids.sort(function (a, b) { return b - a })
        var desde = ids.length > caben ? (caben > 0 ? ids[caben - 1] : Infinity) : -1, sitio = 0
        for (j = 0; j < modelo.count; j++) modelo.setProperty(j, "lugar", modelo.get(j).serie >= desde ? sitio++ : -1)
    }
    Repeater {
        model: modelo
        Item {
            id: una
            readonly property int serie: model.serie
            readonly property int lugar: model.lugar
            property int sitio: Math.max(0, lugar)      // la que ya no cabe se apaga donde estaba
            onLugarChanged: if (lugar >= 0) sitio = lugar
            x: (sitio % ins.columnas) * ins.width / ins.columnas; y: Math.floor(sitio / ins.columnas) * ins.paso
            width: ins.width / ins.columnas; height: ins.paso
            z: brillo > 0 ? 2 : 1
            Behavior on x { enabled: ins._anima && una.llega === 1; NumberAnimation { duration: 340; easing.type: Easing.OutCubic } }
            Behavior on y { enabled: ins._anima && una.llega === 1; NumberAnimation { duration: 340; easing.type: Easing.OutCubic } }
            property real llega: 1                       // de la escena (0) a su casilla (1)
            property real brillo: 0
            property bool fresca: true                   // acaba de llegar o de cambiar
            property bool cuenta: true                   // la cifra echa a contar al llegarle el turno
            opacity: lugar < 0 ? 0 : Math.min(1, 2.2 * llega) * (fresca ? 1 : 0.66)
            visible: opacity > 0.01
            Behavior on opacity { enabled: ins._anima && una.llega === 1; NumberAnimation { duration: 700; easing.type: Easing.InOutQuad } }
            transform: Translate { x: ins.viene.x * (1 - una.llega); y: ins.viene.y * Math.sin(Math.PI * Math.min(1, una.llega + 0.12)) * (una.llega < 1 ? 1 : 0) }
            Component.onCompleted: if (ins._anima) { llega = 0; cuenta = false; entra.start() } else pasa.restart()
            onSerieChanged: { fresca = true; if (llega === 1) { if (ins._anima) enciende.restart(); pasa.restart() } }
            Timer { id: pasa; interval: 6500; onTriggered: una.fresca = false }
            SequentialAnimation {
                id: entra
                PauseAnimation { duration: 170 * Math.max(0, model.turno) }       // tres a la vez: una detrás de otra
                ScriptAction { script: una.cuenta = true }
                NumberAnimation { target: una; property: "llega"; from: 0; to: 1; duration: 620; easing.type: Easing.OutQuint }
                ScriptAction { script: { enciende.restart(); pasa.restart() } }
            }
            SequentialAnimation {
                id: enciende
                ScriptAction { script: { chispaI.da(); if (chispaI.puede) giraI.restart() } }      // (29-dic, 3260) estalla y la medalla da una vuelta
                NumberAnimation { target: una; property: "brillo"; to: 1; duration: 120; easing.type: Easing.OutQuad }
                NumberAnimation { target: una; property: "brillo"; to: 0; duration: 1500; easing.type: Easing.OutCubic }
            }
            readonly property bool roja: model.k === "fuera"
            property real dice: fresca && llega > 0.6 ? 1 : 0        // la palabra: solo recién llegada
            Behavior on dice { enabled: ins._anima; NumberAnimation { duration: 420; easing.type: Easing.InOutCubic } }
            Item {                                       // la medalla con su icono y, al lado, la cifra
                width: medalla.width + ins.tam * 0.42 + cifra.implicitWidth; height: medalla.height; anchors.verticalCenter: parent.verticalCenter
                scale: 1 + 0.5 * (1 - una.llega); transformOrigin: Item.Left
                Estallido { id: chispaI; anchors.centerIn: medalla; width: ins.tam * 5.4; height: width; n: 12; dura: 800; vivo: ins._anima
                    uno: una.roja ? "#E5534B" : "#E2B04F"; dos: una.roja ? "#FFB4AE" : "#FFF1CF" }
                RectangularShadow {                      // la luz del que acaba de llegar
                    anchors.fill: medalla; radius: width / 2; blur: ins.tam * 0.9; spread: ins.tam * 0.1
                    color: una.roja ? "#E5534B" : "#E2B04F"; opacity: 0.7 * una.brillo; visible: una.brillo > 0.01
                }
                Rectangle {
                    id: medalla
                    transform: Rotation { id: giroI; origin.x: medalla.width / 2; origin.y: medalla.height / 2; axis { x: 0; y: 1; z: 0 } }
                    NumberAnimation { id: giraI; target: giroI; property: "angle"; from: 0; to: 360; duration: 820; easing.type: Easing.OutCubic }
                    width: Math.round(ins.tam * 1.46); height: width; radius: width / 2; color: "#CC0E1214"
                    border.width: Math.max(1, ins.tam * 0.055); border.color: una.fresca ? (una.roja ? "#E5534B" : "#E2B04F") : "#3A4449"
                    Behavior on border.color { enabled: ins._anima; ColorAnimation { duration: 500 } }
                    Image {
                        anchors.centerIn: parent; width: Math.round(ins.tam * 0.84); height: width; smooth: true
                        source: "image://icono/" + model.icono + "/" + (una.roja ? "E5534B" : "E2B04F") + "/" + Math.max(8, width); sourceSize: Qt.size(width * 2, height * 2)
                        scale: 1 + 0.26 * una.brillo
                    }
                }
                ArmadoNumero {
                    id: cifra
                    x: medalla.width + ins.tam * 0.42; anchors.verticalCenter: parent.verticalCenter; anchors.verticalCenterOffset: -ins.tam * 0.26 * una.dice
                    valor: una.cuenta ? model.n : 0; vivo: ins._anima
                    font.family: ins.letra; font.pixelSize: ins.tam; font.weight: Font.Bold
                }
                Text {
                    x: cifra.x; y: medalla.height * 0.62; visible: una.dice > 0.01; opacity: una.dice
                    text: qsTr(model.k); color: "#B4BEC2"; font.family: ins.letra; font.pixelSize: Math.max(11, ins.tam * 0.54)
                }
                Pista { texto: model.texto }
            }
        }
    }
}
