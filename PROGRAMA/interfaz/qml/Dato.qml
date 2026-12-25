// (24-dic, la persona: «menos texto es mejor, en vez de texto motion graphics») UN DATO SIN PALABRAS: su icono y el número, que cuenta
// hasta su valor. Al cambiar, el icono da un salto corto. `pista` = lo que significa, solo para el lector de pantalla (Pista.qml).
//   Dato { icono: "persona"; valor: 148; tam: raiz.u(34); letra: raiz.familia; vivo: raiz.vivo; pista: "personas distintas" }
// `texto` en vez del número para lo que no se cuenta (una hora, «3 min»). `tinte` = el color del icono, sin «#».
import QtQuick

Item {
    id: dato
    property string icono: ""
    property real valor: 0
    property string antes: ""
    property string detras: ""
    property int decimales: 0
    property string texto: ""
    property string pista: ""
    property real tam: 40
    property color tono: "#F4F5F5"
    property string tinte: "E2B04F"
    property string letra: "Segoe UI"
    property int peso: Font.Bold
    property bool vivo: true
    readonly property bool _calma: typeof quieto !== "undefined" && quieto
    implicitWidth: fila.implicitWidth; implicitHeight: Math.max(dibujo.height, tam * 1.3)
    width: implicitWidth; height: implicitHeight
    function salta() { if (vivo && !_calma && visible && !salto.running) salto.restart() }
    onValorChanged: salta()
    onTextoChanged: salta()
    Row {
        id: fila
        anchors.verticalCenter: parent.verticalCenter
        spacing: dato.tam * 0.3
        Image {
            id: dibujo
            visible: dato.icono !== ""
            anchors.verticalCenter: parent.verticalCenter
            width: Math.round(dato.tam * 0.74); height: width
            source: dato.icono === "" ? "" : "image://icono/" + dato.icono + "/" + dato.tinte + "/" + Math.max(8, width)
            sourceSize: Qt.size(width * 2, height * 2); smooth: true
            SequentialAnimation { id: salto
                NumberAnimation { target: dibujo; property: "scale"; to: 1.24; duration: 90; easing.type: Easing.OutQuad }
                NumberAnimation { target: dibujo; property: "scale"; to: 1; duration: 300; easing.type: Easing.OutBack; easing.overshoot: 2.2 } }
        }
        ArmadoNumero {
            visible: dato.texto === ""
            anchors.verticalCenter: parent.verticalCenter
            valor: dato.valor; vivo: dato.vivo && !dato._calma; antes: dato.antes; detras: dato.detras; decimales: dato.decimales
            color: dato.tono; font.family: dato.letra; font.pixelSize: dato.tam; font.weight: dato.peso
        }
        Text {
            visible: dato.texto !== ""
            anchors.verticalCenter: parent.verticalCenter
            text: dato.texto; color: dato.tono; font.family: dato.letra; font.pixelSize: dato.tam; font.weight: dato.peso
            font.features: ({ "tnum": 1 })
        }
    }
    Pista { texto: dato.pista; letra: dato.letra; tam: Math.max(12, Math.min(17, dato.tam * 0.5)) }
}
