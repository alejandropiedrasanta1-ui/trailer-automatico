// (1.7) El interruptor verde: la perilla se desliza y la pista se tiñe. (1.7.8, Liquid Glass) La pista es de VIDRIO
// (verde con resplandor encendido, cristal claro apagado) y la perilla una perla con luz arriba y sombra suave.
import QtQuick
import QtQuick.Effects

Item {
    id: i
    property real escala: 0.6
    property bool si: false
    property bool v: si             // lo que se ve: cambia al instante con el clic; si (de Python) lo pone al dia
    onSiChanged: v = si
    signal cambiado(bool si)
    function px(v) { return Math.round(v * escala) }
    readonly property bool _resorte: typeof pulido !== "undefined" && !!pulido.m1102 && !(typeof quieto !== "undefined" && quieto)
    width: px(96); height: px(52)
    // (23-dic, mejora 2832) con el teclado: Tab llega aquí, Espacio o Enter lo cambian, y un aro dice dónde se está
    activeFocusOnTab: typeof pulido !== "undefined" && !!pulido.m2832
    function cambia() { i.v = !i.v; if (i.v) chispaE.da(130); i.cambiado(i.v) }      // (29-dic, 3260) al encender, una chispa
    Keys.onSpacePressed: cambia()
    Keys.onReturnPressed: cambia()
    Keys.onEnterPressed: cambia()
    Anillo { de: i; aire: i.px(7); grosor: i.px(4) }

    Vidrio {
        anchors.fill: parent
        radio: height / 2
        tinte: i.v ? "#FFFFFF" : "white"
        tinteA: i.v ? 0.92 : 0.10
        brillo: "#FFFFFF"; brilloA: i.v ? 0.35 : 0
        filo: i.v ? 1.0 : 0.7
        encima: zona.containsMouse
        apretado: zona.pressed
    }
    Rectangle {
        id: perilla
        width: parent.height - px(10); height: width; radius: width / 2
        y: px(5)
        x: i.v ? i.width - width - px(5) : px(5)
        // (15-dic, mejora 1102) la perilla llega con un resorte corto (OutBack 1,2 en 240 ms); con «quieto», sin rebote
        Behavior on x { NumberAnimation { duration: i._resorte ? 240 : 170
                                          easing.type: i._resorte ? Easing.OutBack : Easing.OutCubic; easing.overshoot: 1.2 } }
        // (1.9.32, «elegante como el instalador») encendido: pista blanca y perilla casi negra
        // (mejora 1102) y la perla cambia de color mientras va (antes saltaba de blanca a negra al primer cuadro)
        gradient: Gradient {
            GradientStop { position: 0.0; color: i.v ? "#2A3033" : "#FFFFFF"
                Behavior on color { enabled: i._resorte; ColorAnimation { duration: 200; easing.type: Easing.OutCubic } } }
            GradientStop { position: 1.0; color: i.v ? "#101415" : "#DCE4E7"
                Behavior on color { enabled: i._resorte; ColorAnimation { duration: 200; easing.type: Easing.OutCubic } } }
        }
        scale: zona.pressed ? 0.9 : 1
        Behavior on scale { NumberAnimation { duration: zona.pressed ? 90 : 300; easing.type: zona.pressed || (typeof quieto !== "undefined" && quieto) ? Easing.OutQuad : Easing.OutBack; easing.overshoot: 2.2 } }
        layer.enabled: true
        layer.effect: MultiEffect { shadowEnabled: true; shadowBlur: 0.5; shadowOpacity: 0.4; shadowVerticalOffset: 2 }
    }
    MouseArea { id: zona; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
        onClicked: i.cambia() }
    Estallido { id: chispaE; anchors.centerIn: perilla; width: i.px(250); height: width; n: 14; dura: 650 }
}
