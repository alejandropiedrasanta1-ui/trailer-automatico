// (24-dic, la persona: «menos texto, motion graphics») QUÉ ES UNA PLANTILLA, sin explicarlo: llega un video, la línea lo recorre y
// se marcan sus cortes, y en esos mismos huecos caen TUS fotos. Se mueve UNA vez al llegar a ella (y con el ratón encima, otra);
// quieta enseña el final, que es el que lo cuenta: arriba el video, abajo lo tuyo con los mismos cortes. Las fotos, las del Inicio
// (libres). Es la tarjeta de subir de Horizontal y, de pie (`vertical`), la de Vertical sin plantillas.
//   GestoPlantilla { width: 780; height: 439; vivo: raiz.activa }      juega() para que empiece
import QtQuick

Item {
    id: gp
    property bool vertical: false
    property bool vivo: true
    property real luz: 1                    // a un lado del carrusel, a oscuras
    property real t: 1                      // 0 = nada todavía · 1 = el final
    readonly property bool _calma: typeof quieto !== "undefined" && quieto
    readonly property bool jugando: corre.running
    property real _vela: 1                  // lo de antes se apaga y LUEGO empieza (de golpe, la vecina se vaciaba al echar a andar)
    // deCero: la página está entrando y aún no se ve: vacía YA (24-dic, VISTO cuadro a cuadro: se veía un instante el final antes de empezar)
    function juega(espera, deCero) { if (_calma || !vivo) { para(); return } if (deCero) t = 0
        apaga.duration = t > 0.02 ? 170 : 0; aguarda.duration = Math.max(0, (espera || 0) - apaga.duration); corre.restart() }
    function para() { corre.stop(); t = 1; _vela = 1 }
    onVivoChanged: if (!vivo && corre.running) para()
    SequentialAnimation { id: corre
        NumberAnimation { id: apaga; target: gp; property: "_vela"; to: 0; easing.type: Easing.OutQuad }
        ScriptAction { script: { gp.t = 0; gp._vela = 1 } }
        PauseAnimation { id: aguarda; duration: 0 }
        NumberAnimation { target: gp; property: "t"; from: 0; to: 1; duration: 3000 } }

    function seg(a, b) { return Math.max(0, Math.min(1, (t - a) / (b - a))) }
    function sale(a, b) { var x = 1 - seg(a, b); return 1 - x * x * x * x }
    function pareja(a, b) { var x = seg(a, b); return x < 0.5 ? 2 * x * x : 1 - Math.pow(-2 * x + 2, 2) / 2 }
    // el ritmo del ejemplo (dónde empieza y dónde acaba cada plano), lo que trae el video y lo que se pone en su sitio
    readonly property var planos: [[0, 0.15], [0.15, 0.225], [0.225, 0.295], [0.295, 0.44], [0.44, 0.50], [0.50, 0.565], [0.565, 0.70], [0.70, 0.78], [0.78, 0.85], [0.85, 1]]
    readonly property var deFondo: ["boda_02", "boda_12", "boda_05", "boda_09", "boda_16", "boda_04", "boda_18", "boda_01", "boda_08", "boda_07"]
    readonly property var tuyas: vertical ? ["xv_28", "xv_26", "xv_23", "xv_20", "xv_27", "xv_25", "xv_31", "xv_30", "xv_33", "xv_29"]
                                          : ["xv_21", "xv_26", "boda_13", "boda_11", "xv_23", "boda_15", "boda_10", "xv_20", "xv_32", "boda_14"]

    Item {      // una hoja de 1000 x 562 que se escala a su hueco
        id: hoja
        anchors.centerIn: parent; width: 1000; height: 562; scale: Math.min(gp.width / 1000, gp.height / 562); opacity: gp.luz * gp._vela
        readonly property real x0: 108
        readonly property real an: 812
        readonly property real linea: gp.pareja(0.2, 0.54)          // por dónde va el corte
        readonly property real yv: 78
        readonly property real hv: 132
        readonly property real yt: gp.vertical ? 290 : 312
        readonly property real ht: gp.vertical ? 196 : 164
        // el video que llega: entra de la izquierda, entero, y se abre por sus cortes al pasar la línea
        Item {
            id: video
            x: hoja.x0 - (hoja.an + 200) * (1 - gp.sale(0, 0.17)); y: hoja.yv; width: hoja.an; height: hoja.hv; opacity: gp.seg(0, 0.05)
            Repeater { model: gp.planos
                Item {
                    readonly property real abierto: Math.max(0, Math.min(1, (hoja.linea - modelData[0]) * 26))
                    readonly property real cierra: Math.max(0, Math.min(1, (hoja.linea - modelData[1]) * 26))
                    x: hoja.an * modelData[0] + (index ? 4 * abierto : 0); width: hoja.an * modelData[1] - x - (index < 9 ? 4 * cierra : 0); height: parent.height
                    Rectangle { anchors.fill: parent; color: "#20292C"; radius: 4 }
                    FotoDemo { x: 0; y: 17; width: parent.width; height: parent.height - 34; radio: 0; grande: 300; foto: gp.deFondo[index]; gris: 1; luz: 0.78; filo: "transparent" }
                    Repeater { model: Math.max(1, Math.floor(parent.width / 21))
                        Rectangle { readonly property real paso: parent.width / Math.max(1, Math.floor(parent.width / 21))
                            x: paso * (index + 0.5) - 5; y: 5; width: 10; height: 7; radius: 2; color: "#5B676B"
                            Rectangle { y: 115; width: 10; height: 7; radius: 2; color: "#5B676B" } } }
                } }
        }
        Rectangle {     // su ▶: se aprieta y empieza a correr; luego, a la izquierda, dice qué es esta fila
            id: boton
            readonly property real k: gp.pareja(0.17, 0.27)
            width: 76 - 24 * k; height: width; radius: width / 2; antialiasing: true; color: Qt.rgba(244 / 255, 245 / 255, 245 / 255, 1 - 0.86 * k); border.width: 2; border.color: "#F4F5F5"
            x: (video.x + hoja.an / 2) * (1 - k) + 54 * k - width / 2; y: hoja.yv + hoja.hv / 2 - height / 2; opacity: gp.seg(0.03, 0.09)
            scale: 1 - 0.16 * Math.sin(Math.PI * gp.seg(0.13, 0.2))
            Image { anchors.centerIn: parent; anchors.horizontalCenterOffset: parent.width * 0.04; width: Math.round(parent.width * 0.42); height: width; mipmap: true; sourceSize: Qt.size(128, 128)
                source: "image://icono/play/" + (boton.k > 0.5 ? "F4F5F5" : "14181A") + "/32" }
        }
        // los cortes: bajan del video hasta los huecos cuando la línea los toca
        Repeater { model: gp.planos
            Rectangle {
                visible: index > 0
                readonly property real k: Math.max(0, Math.min(1, (hoja.linea - modelData[0]) * 14))
                x: hoja.x0 + hoja.an * modelData[0] - 1.5; y: hoja.yv + hoja.hv + 8; width: 3; height: (hoja.yt - y - 8) * (1 - Math.pow(1 - k, 3)); radius: 1.5; antialiasing: true; color: "#E2B04F"
                Rectangle { visible: parent.k > 0; x: -3.5; y: parent.height - 5; width: 10; height: 10; radius: 5; color: "#E2B04F"; antialiasing: true; scale: 1 + 0.9 * Math.sin(Math.PI * parent.k) }
            } }
        // los huecos, y lo tuyo que cae en ellos en el mismo orden
        Repeater { model: gp.planos
            Item {
                readonly property real nace: Math.max(0, Math.min(1, (hoja.linea - modelData[0]) * 9))
                readonly property real d: 0.5 + 0.034 * index
                readonly property real k: gp.sale(d, d + 0.17)
                x: hoja.x0 + hoja.an * modelData[0] + (index ? 4 : 0); y: hoja.yt; width: hoja.an * (modelData[1] - modelData[0]) - (index ? 4 : 0) - (index < 9 ? 4 : 0); height: hoja.ht
                Rectangle { anchors.fill: parent; radius: 7; color: Qt.rgba(1, 1, 1, 0.05); border.width: 1.6; border.color: Qt.rgba(1, 1, 1, 0.3); opacity: parent.nace; antialiasing: true }
                FotoDemo { width: parent.width; height: parent.height; y: 82 * (1 - parent.k); radio: 7; grande: 340; foto: gp.tuyas[index]; sy: 0.34; opacity: gp.seg(parent.d, parent.d + 0.05); visible: opacity > 0.01
                    rotation: (index % 2 ? 9 : -9) * (1 - parent.k); scale: 1 + 0.12 * (1 - parent.k); filo: Qt.rgba(1, 1, 1, 0.34) }
            } }
        Rectangle {     // y esta fila son tus fotos
            width: 52; height: 52; radius: 26; x: 54 - 26; y: hoja.yt + hoja.ht / 2 - 26; antialiasing: true; color: "#E2B04F"; opacity: gp.seg(0.52, 0.6); scale: 0.6 + 0.4 * gp.sale(0.52, 0.66)
            Image { anchors.centerIn: parent; width: 26; height: 26; mipmap: true; source: "image://icono/foto/1A1407/26"; sourceSize: Qt.size(104, 104) } }
        // la línea que lo recorre
        Rectangle { x: hoja.x0 + hoja.an * hoja.linea - 2; y: hoja.yv - 14; width: 4; height: hoja.hv + 28; radius: 2; color: "#E2B04F"; antialiasing: true; opacity: Math.min(gp.seg(0.18, 0.21), 1 - gp.seg(0.54, 0.6)); visible: opacity > 0.01 }
    }
}
