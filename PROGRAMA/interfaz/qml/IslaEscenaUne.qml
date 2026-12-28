// (27-dic, mejora 3170, estilo «Isla») LAS TOMAS SE UNEN: sueltas por la pantalla, entran una tras otra a su fila; la fila se cierra en un hilo y el hilo
// se abre en el video. (datosArmado.haciendo: «ordenando sus pistas y capítulos», «dejándolo listo para renderizar»; la clásica, en ArmadoMomento.qml)
import QtQuick

IslaEscena {
    id: e
    readonly property var l: p ? p.tomas : []
    readonly property real dura: 5400
    property int n: p ? p.vuelta : 0
    property real t: quieta ? 1 : 0              // 0-1 en 5,4 s
    readonly property int cuantas: Math.min(12, l.length)
    readonly property bool dePie: !!p && !!p.lineaDato && !!p.lineaDato.vertical
    readonly property real cierra: suave(t, 0.44, 0.54)
    readonly property real abre: sale(t, 0.55, 0.74)
    function posa(x) { x = lim(x) - 1; return 1 + 2.2 * x * x * x + 1.2 * x * x }                                    // se pasa un poco y vuelve
    SequentialAnimation {
        running: e.vivo && !e.quieta && e.l.length > 0; loops: Animation.Infinite
        NumberAnimation { target: e; property: "t"; from: 0; to: 1; duration: 5400 }
        ScriptAction { script: e.n++ }
    }
    // el video, abriéndose desde el hilo: la imagen no se estira, se descubre
    IslaEscenaFoto {
        readonly property real an: e.dePie ? e.height * 9 / 16 : e.width
        width: an; height: Math.max(1, e.height * e.abre); x: (e.width - an) / 2; y: (e.height - height) / 2
        radio: Math.min((e.dePie ? 46 : 74) * e.k, height / 2); marco: Qt.size(an, e.height); corte: Qt.rect(0, 0.5 - e.abre / 2, 1, e.abre)
        fuente: e.l.length ? String(e.l[(e.n * 5) % e.l.length]) : ""; funde: 0; zoom: 1.06; visible: e.abre > 0.004; opacity: e.lim(e.abre * 6)
    }
    Rectangle {
        readonly property real sube: e.height * e.abre / 2
        width: e.mez(690, e.dePie ? 250 : 640, e.cierra) * e.k; height: Math.max(1.6, 3 * e.k); radius: height / 2; x: (e.width - width) / 2; y: (e.height - height) / 2
        color: "white"; antialiasing: true; opacity: e.cierra * (1 - e.tr(e.t, 0.55, 0.60)); visible: opacity > 0.01
    }
    Repeater {
        model: e.cuantas
        IslaEscenaMini {
            required property int index
            readonly property real v: e.posa((e.t - 0.10 - index * 0.0165) / 0.125)
            readonly property real an0: (e.dePie ? 66 : 108) * e.k
            readonly property real al0: (e.dePie ? 112 : 68) * e.k
            readonly property real an1: 690 * e.k / Math.max(1, e.cuantas)
            readonly property real x0: e.width / 2 + ((index % 6 - 2.5) * 122 + (index > 5 ? 16 : -10)) * e.k
            readonly property real y0: e.height / 2 + ((index > 5 ? 118 : -118) + (index * 37) % 34 - 17) * e.k
            readonly property real x1: e.width / 2 + (index - (e.cuantas - 1) / 2) * an1
            fuente: e.carga > index ? String(e.l[Math.floor((index + 0.5) * e.l.length / e.cuantas)] || "") : ""
            width: e.mez(an0, an1 - 4 * e.k, v); height: Math.max(2, e.mez(al0, 50 * e.k, v) * (1 - e.cierra))
            x: e.mez(x0, x1, v) - width / 2; y: e.mez(y0, e.height / 2, v) - height / 2
            radio: Math.min(11 * e.k, height / 2)
            opacity: e.sale(e.t, index * 0.006, 0.07 + index * 0.006) * (1 - e.tr(e.cierra, 0.75, 1)); visible: opacity > 0.01
        }
    }
}
