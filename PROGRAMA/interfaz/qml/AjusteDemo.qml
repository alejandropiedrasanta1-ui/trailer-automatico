// (24-dic, la persona: «menos texto es mejor, en vez de texto motion graphics») LO QUE HACE UN AJUSTE, sin escribirlo: una escena
// pequeña por interruptor. Apagado, se ve lo que pasa SIN él (la foto con ruido, la bola a saltos) y en gris; encendido, lo que
// deja, a color. Va de lo uno a lo otro UNA vez al encenderlo y, con el ratón encima, lo repite; quieta no pinta nada.
//   AjusteDemo { clave: "ruido"; si: true; encima: zona.containsMouse; conTeclado: interruptor.activeFocus; vivo: raiz.activa }
// Todo sale de `t` (0 = sin el ajuste, 1 = con él), por tiempo. Las medidas, en una hoja de 240 x 150 que se escala a su hueco.
import QtQuick
import QtQuick.Shapes

Item {
    id: de
    property string clave: ""
    property bool si: false
    property bool encima: false
    property bool vivo: true
    readonly property bool _calma: typeof quieto !== "undefined" && quieto
    property real t: 0
    property int _veces: 0
    property bool _callada: false          // recién apagada: hasta que el ratón se vaya y vuelva, quieta
    // solo se mueve si la cambió la persona (con el ratón encima o con el teclado en su interruptor): al abrir la página llegan los
    // datos y las quince se movían a la vez
    property bool conTeclado: false
    readonly property bool conMano: encima || conTeclado
    readonly property bool jugando: va.running
    property real vida: si || jugando ? 1 : 0          // cuánto color tiene
    Behavior on vida { enabled: (de.conMano || vuelve.running) && !de._calma; NumberAnimation { duration: 280; easing.type: Easing.OutCubic } }
    readonly property int dura: ({ "ruido": 1700, "nitidez": 1500, "igualar": 1700, "vert": 1300, "datos": 1700, "rescate": 1100,
        "flujo": 2400, "super": 1900, "proxies": 1400, "cache": 1600, "api": 1900, "celular": 1500, "quieto": 1900, "ingles": 900,
        "liberar": 1600, "4k": 1200, "editor": 1800 })[clave] || 1200

    Component.onCompleted: t = si ? 1 : 0
    onSiChanged: { if (!conMano) { va.stop(); vuelve.stop(); t = si ? 1 : 0; return }
        espera.stop(); if (si) { _callada = false; _veces = 0; juega() } else { _callada = true; descansa() } }
    on_CalmaChanged: if (_calma) { va.stop(); vuelve.stop(); t = si ? 1 : 0 }
    onEncimaChanged: { if (encima) { if (!_callada) espera.restart() } else { espera.stop(); _callada = false; if (va.running) descansa() } }
    onVivoChanged: if (!vivo && va.running) descansa()
    Timer { id: espera; interval: 130; onTriggered: if (!va.running) { de._veces = 0; de.juega() } }
    function juega() {
        if (_calma || !vivo) { va.stop(); vuelve.stop(); t = si ? 1 : 0; return }
        vuelve.stop(); va.stop(); atras.duration = t > 0.02 ? 260 : 0; va.start()
    }
    // a su sitio: encendida, termina lo que estaba haciendo; apagada, vuelve a como estaba
    function descansa() {
        va.stop(); vuelve.stop()
        var fin = si ? 1 : 0
        if (_calma || !vivo || Math.abs(t - fin) < 0.002) { t = fin; return }
        vuelve.to = fin; vuelve.duration = si ? Math.max(120, (1 - t) * dura * 0.5) : 340; vuelve.start()
    }
    NumberAnimation { id: vuelve; target: de; property: "t"; easing.type: Easing.InOutQuad }
    SequentialAnimation { id: va
        NumberAnimation { id: atras; target: de; property: "t"; to: 0; easing.type: Easing.InOutCubic }
        PauseAnimation { duration: 140 }
        NumberAnimation { target: de; property: "t"; from: 0; to: 1; duration: de.dura }
        PauseAnimation { duration: 1300 }
        ScriptAction { script: { de._veces++; if (de.encima && !de._callada && de.vivo && de._veces < 5) Qt.callLater(de.juega); else Qt.callLater(de.descansa) } }
    }

    // ---------------------------------------------------------------- el tiempo de cada pieza: su tramo de `t` y su curva
    function seg(a, b) { return Math.max(0, Math.min(1, (t - a) / (b - a))) }
    function sale(a, b) { var x = 1 - seg(a, b); return 1 - x * x * x }
    function va_y_viene(a, b) { var x = seg(a, b); return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2 }
    function llega(a, b) { var x = seg(a, b) - 1; return 1 + 2.4 * x * x * x + 1.4 * x * x }      // (se pasa un poco y vuelve)
    function cae(a, b) { var x = seg(a, b); return x < 0.62 ? x * x / 0.3844 : 1 - 0.13 * Math.sin(Math.PI * (x - 0.62) / 0.38) }
    function mix(a, b, k) { return a + (b - a) * k }
    function azar(i) { var x = Math.sin(i * 127.1 + 11.7) * 43758.5453; return x - Math.floor(x) }
    function tono(a, b) { return Qt.rgba(mix(a.r, b.r, vida), mix(a.g, b.g, vida), mix(a.b, b.b, vida), mix(a.a, b.a, vida)) }
    readonly property color oro: tono(Qt.color("#87929A"), Qt.color("#E2B04F"))
    readonly property color claro: tono(Qt.color("#87929A"), Qt.color("#F4F5F5"))
    readonly property color caja: "#141B1D"
    readonly property real apagado: 0.9 * (1 - vida)       // sin color
    readonly property real penumbra: mix(0.66, 1, vida)

    readonly property var _cual: ({ "ruido": cRuido, "nitidez": cNitidez, "igualar": cIgualar, "vert": cVert, "datos": cDatos,
        "rescate": cRescate, "flujo": cFlujo, "super": cSuper, "proxies": cProxies, "cache": cCache, "api": cApi,
        "celular": cCelular, "quieto": cQuieto, "ingles": cIngles, "liberar": cLiberar, "4k": c4k, "editor": cEditor })
    // (aparte: la página se arma al abrir el programa y las quince escenas de golpe paraban la ventana)
    Loader { anchors.centerIn: parent; width: 240; height: 150; scale: Math.min(de.width / 240, de.height / 150)
        asynchronous: true; sourceComponent: de._cual[de.clave] || null }

    // ================================================================ las que arreglan la imagen
    // el ruido hierve, sus granos se caen de la foto y se posan en el suelo; ella queda limpia
    Component { id: cRuido
        Item {
            FotoDemo { x: 16; y: 8; width: 208; height: 117; foto: "boda_07"; sy: 0.6; gris: de.apagado; luz: de.penumbra
                grano: 1 - de.va_y_viene(0.2, 0.74); semilla: 1 + Math.floor(de.seg(0, 0.74) * 18) }
            Repeater { model: 46
                Rectangle {
                    readonly property real r: de.azar(index)
                    readonly property real y0: 11 + 104 * de.azar(index * 7 + 2)
                    readonly property real monton: de.azar(index * 3 + 1)
                    readonly property real k: { var x = de.seg(0.16 + 0.36 * r, 0.42 + 0.36 * r); return x * x }
                    width: 2.2 + 2.4 * de.azar(index + 50); height: width; radius: width * 0.3; antialiasing: true
                    x: 19 + 200 * monton; y: de.mix(y0, 145 - width - 9 * de.azar(index + 9) * Math.sin(Math.PI * monton), k)
                    color: de.oro; opacity: de.mix(0.55, 0.95, k) } }
        }
    }
    // el foco busca, se pasa, vuelve y se queda en la corona
    Component { id: cNitidez
        Item {
            FotoDemo { x: 16; y: 14; width: 208; height: 117; foto: "xv_26"; sy: 0.27; gris: de.apagado; luz: de.penumbra
                borroso: 5.6 * (1 - de.va_y_viene(0.06, 0.5)) + 2.2 * Math.sin(Math.PI * de.seg(0.5, 0.76)) }
            Item { id: marco
                readonly property real k: de.va_y_viene(0.06, 0.62)
                readonly property bool fijo: de.t > 0.76
                x: de.mix(28, 112, k); y: de.mix(24, 20, k); width: de.mix(184, 84, k); height: de.mix(97, 72, k)
                opacity: de.t > 0.76 && de.t < 0.84 ? 0.25 : 1
                Repeater { model: 4
                    Item { x: index % 2 ? marco.width : 0; y: index > 1 ? marco.height : 0; rotation: [0, 90, 270, 180][index]
                        Rectangle { width: 17; height: 3; radius: 1.5; antialiasing: true; color: marco.fijo ? de.oro : de.claro }
                        Rectangle { width: 3; height: 17; radius: 1.5; antialiasing: true; color: marco.fijo ? de.oro : de.claro } } } }
        }
    }
    // tres tomas, cada una con su luz, que se emparejan una detrás de otra
    Component { id: cIgualar
        Item {
            Repeater { model: [["xv_28", 0.40, Qt.vector4d(0.55, 0.78, 1.25, 0.8), 9], ["xv_31", 1.75, Qt.vector4d(1.05, 1.0, 0.92, 0.3), -9],
                               ["xv_30", 1.0, Qt.vector4d(1.35, 0.82, 0.42, 0.9), 5]]
                Item {
                    readonly property real k: de.va_y_viene(0.14 + 0.2 * index, 0.44 + 0.2 * index)
                    readonly property vector4d tn: modelData[2]
                    FotoDemo { x: 17 + 72 * index; y: 10; width: 62; height: 108; foto: modelData[0]; sy: 0.5; zoom: 1.12; gris: de.apagado
                        luz: de.mix(modelData[1], index === 2 ? 1.16 : 1.04, parent.k) * de.penumbra
                        tinte: Qt.vector4d(de.mix(parent.tn.x, 0.98, parent.k), de.mix(parent.tn.y, 0.96, parent.k), de.mix(parent.tn.z, 0.98, parent.k), de.mix(parent.tn.w, 0.35, parent.k)) }
                    Rectangle { x: 43 + 72 * index; y: 129 + modelData[3] * (1 - parent.k); width: 10; height: 10; radius: 5; antialiasing: true
                        color: de.oro } } }
            Rectangle { x: 48; y: 133; width: 144 * de.va_y_viene(0.72, 1); height: 2; color: de.oro; antialiasing: true }
        }
    }
    // el celular entra en la pantalla ancha y su imagen la llena por los lados
    Component { id: cVert
        Item {
            readonly property real k: de.va_y_viene(0.16, 0.72)
            Item { id: ancha
                x: de.mix(80, 16, parent.k); y: de.mix(31, 14, parent.k); width: de.mix(146, 208, parent.k); height: de.mix(82, 117, parent.k)
                Rectangle { anchors.fill: parent; radius: 8; color: de.caja; border.width: 1.6; border.color: Qt.alpha(de.claro, 0.45); antialiasing: true }
                FotoDemo { anchors.fill: parent; foto: "xv_27"; borroso: 11; luz: 0.85 * de.penumbra; gris: de.apagado; sy: 0.45; opacity: de.sale(0.52, 0.95); visible: opacity > 0.01 } }
            Item {
                x: de.mix(14, 87, parent.k); y: de.mix(16, 14, parent.k) - 9 * Math.sin(Math.PI * parent.k); width: 66; height: 117
                Rectangle { anchors.fill: parent; anchors.margins: -3; radius: 12; color: "#0A0D0E"; border.width: 2; border.color: de.claro; antialiasing: true }
                FotoDemo { anchors.fill: parent; foto: "xv_27"; sy: 0.62; zoom: 1.08; radio: 9; gris: de.apagado; luz: de.penumbra; filo: "transparent" }
                Rectangle { anchors.horizontalCenter: parent.horizontalCenter; y: 5; width: 16; height: 3; radius: 1.5; color: Qt.rgba(0, 0, 0, 0.7) } }
        }
    }
    // a la foto se le cuelga su momento y le caen sus estrellas
    Component { id: cDatos
        Item {
            FotoDemo { x: 32; y: 6; width: 176; height: 99; foto: "boda_11"; sy: 0.3; rotation: -2.5; gris: de.apagado; luz: de.penumbra }
            Rectangle { id: etiqueta
                readonly property real k: de.llega(0.04, 0.3)
                x: 18 - 34 * (1 - k); y: 14; width: 46; height: 30; radius: 9; rotation: -9 + 22 * (1 - k); antialiasing: true
                opacity: de.seg(0.04, 0.14); color: de.oro
                Image { anchors.centerIn: parent; width: 19; height: 19; mipmap: true; source: "image://icono/anillo/1A1407/19"; sourceSize: Qt.size(76, 76) } }
            Repeater { model: 5
                Item { x: 45 + 31 * index; y: 113; width: 26; height: 26
                    Image { anchors.fill: parent; mipmap: true; source: "image://icono/estrella/87929A/26"; sourceSize: Qt.size(104, 104); opacity: 0.55 }
                    Shape {
                        visible: index < 4 && k > 0
                        readonly property real k: index < 4 ? de.cae(0.24 + 0.11 * index, 0.56 + 0.11 * index) : 0
                        width: 26; height: 26; y: -118 * (1 - k); rotation: -70 * (1 - Math.min(1, k)); preferredRendererType: Shape.CurveRenderer
                        ShapePath { fillColor: de.oro; strokeColor: de.oro; strokeWidth: 1.6; joinStyle: ShapePath.RoundJoin
                            PathSvg { path: "M13 2.2 L16.4 9 L23.8 10.1 L18.4 15.3 L19.7 22.8 L13 19.3 L6.3 22.8 L7.6 15.3 L2.2 10.1 L9.6 9 Z" } } } } }
        }
    }
    // la estela se recoge hacia quien se movía
    Component { id: cRescate
        Item {
            FotoDemo { x: 16; y: 14; width: 208; height: 117; foto: "boda_18"; sx: 0.42; zoom: 1.25; gris: de.apagado; luz: de.penumbra * 1.12
                estela: 34 * (1 - de.va_y_viene(0.14, 0.78)) }
            Repeater { model: [[48, 46, 0, 16], [66, 60, 0.05, 24], [84, 38, 0.1, 12]]
                Rectangle { readonly property real k: de.va_y_viene(0.12 + modelData[2], 0.72 + modelData[2])
                    x: de.mix(24, 82 - modelData[3], k); y: modelData[0]; width: de.mix(modelData[1], modelData[3], k); height: 3.6; radius: 1.8
                    antialiasing: true; color: de.oro } }
        }
    }
    // la bola salta de cuadro en cuadro; salen los que faltaban y corre
    Component { id: cFlujo
        Item { id: fl
            function px_(p) { return 24 + 192 * p }
            function py_(p) { return 120 - 384 * p * (1 - p) }
            Repeater { model: 16
                Rectangle { readonly property real p: index / 15
                    readonly property bool clave: index % 5 === 0
                    readonly property real k: clave ? 1 : de.llega(0.36 + 0.2 * p, 0.46 + 0.2 * p)
                    width: clave ? 24 : 9; height: width; radius: width / 2; antialiasing: true
                    x: fl.px_(p) - width / 2; y: fl.py_(p) - width / 2; scale: Math.max(0, k)
                    color: clave ? "transparent" : de.oro; opacity: clave ? 0.5 : 0.3 + 0.7 * p; border.width: clave ? 2 : 0; border.color: de.claro } }
            Rectangle {
                readonly property real p: de.t < 0.4 ? Math.min(3, Math.floor(de.t / 0.1)) / 3 : 0.5 - 0.5 * Math.cos(Math.PI * de.seg(0.6, 1))
                width: 26; height: 26; radius: 13; antialiasing: true; x: fl.px_(p) - 13; y: fl.py_(p) - 13; color: de.claro
                opacity: de.t >= 0.4 && de.t < 0.6 ? 0.25 : 1
                Rectangle { x: 6; y: 5; width: 8; height: 8; radius: 4; color: Qt.rgba(1, 1, 1, 0.9); visible: de.vida > 0.5 } }
        }
    }
    // un cuadrito que crece y, al pasar la línea, gana su detalle
    Component { id: cSuper
        Item {
            readonly property real s: de.mix(0.3, 1, de.va_y_viene(0.06, 0.42))
            readonly property real c: de.va_y_viene(0.46, 0.92)
            Rectangle { x: 16; y: 14; width: 208; height: 117; radius: 8; color: de.caja; border.width: 1.6; border.color: Qt.alpha(de.claro, 0.3); antialiasing: true }
            FotoDemo { id: gr; width: 208 * parent.s; height: 117 * parent.s; x: 120 - width / 2; y: 72.5 - height / 2; foto: "boda_10"; sy: 0.3; zoom: 1.15
                radio: 8 * parent.s; bloque: 13 * parent.s; corte: parent.c; gris: de.apagado; luz: de.penumbra }
            Rectangle { x: 16 + 208 * parent.c - 1.5; y: 10; width: 3; height: 125; radius: 1.5; color: de.oro; antialiasing: true
                visible: parent.c > 0 && parent.c < 1 }
            FotoDemo { x: 24; y: 95; width: 50; height: 28; foto: "boda_10"; sy: 0.3; zoom: 1.15; radio: 5; bloque: 3.125; gris: de.apagado; filo: Qt.rgba(1, 1, 1, 0.7)
                opacity: de.seg(0.92, 1); visible: opacity > 0.01 }
        }
    }
    // el marco de 1080 crece hasta el de 4K
    Component { id: c4k
        Item {
            readonly property real k: de.va_y_viene(0.1, 0.85)
            Rectangle { x: 16; y: 14; width: 208; height: 117; radius: 8; color: de.caja; border.width: 1.6; border.color: Qt.alpha(de.claro, 0.4); antialiasing: true }
            FotoDemo { width: 104 * (1 + parent.k); height: 58.5 * (1 + parent.k); x: 120 - width / 2; y: 72.5 - height / 2; foto: "boda_02"; sy: 0.7; gris: de.apagado; luz: de.penumbra }
            Rectangle { x: 68; y: 43; width: 104; height: 58.5; radius: 5; color: "transparent"; border.width: 1.6; border.color: Qt.alpha(de.oro, 0.9 * parent.k); antialiasing: true }
        }
    }

    // ================================================================ las que trabajan por detrás
    // la película pesada suelta una copia ligera, que es la que se edita
    Component { id: cProxies
        Item {
            readonly property real k: de.va_y_viene(0.16, 0.72)
            Item { x: de.mix(46, 2, parent.k); y: 24; width: 148; height: 100; opacity: de.mix(1, 0.66, parent.k); scale: de.mix(1, 0.88, parent.k)
                Rectangle { anchors.fill: parent; radius: 7; color: "#20292C"; border.width: 1.4; border.color: Qt.alpha(de.claro, 0.55); antialiasing: true }
                Repeater { model: 16
                    Rectangle { x: 8 + 17.6 * (index % 8); y: index < 8 ? 6 : 87; width: 9; height: 7; radius: 2; color: Qt.alpha(de.claro, 0.6); antialiasing: true } }
                FotoDemo { x: 6; y: 18; width: 136; height: 64; radio: 3; foto: "boda_03"; sy: 0.35; gris: de.apagado; luz: de.penumbra } }
            Repeater { model: 2
                Rectangle { x: 146 + 8 * index; y: 71.5; width: 4.6; height: 4.6; radius: 2.3; color: de.oro; antialiasing: true; opacity: de.seg(0.6 + 0.1 * index, 0.72 + 0.1 * index) } }
            Item { x: de.mix(76, 164, parent.k) + 8 * (de.llega(0.5, 0.9) - 1); width: 70; height: 46
                y: 52 - 26 * Math.sin(Math.PI * de.seg(0.16, 0.72)) + 3 * Math.sin(9.4 * de.seg(0.72, 1)) * (1 - de.seg(0.72, 1))
                scale: de.mix(0.7, 1, parent.k); opacity: de.seg(0.14, 0.24)
                FotoDemo { anchors.fill: parent; foto: "boda_03"; sy: 0.35; radio: 7; gris: de.apagado; luz: de.penumbra * 0.9; filo: de.oro }
                Rectangle { anchors.centerIn: parent; width: 24; height: 24; radius: 12; color: de.oro; antialiasing: true; scale: de.llega(0.7, 0.95)
                    Image { anchors.centerIn: parent; anchors.horizontalCenterOffset: 1; width: 11; height: 11; mipmap: true; source: "image://icono/play/1A1407/11"; sourceSize: Qt.size(44, 44) } } }
        }
    }
    // la barra se adelanta a donde va el video
    Component { id: cCache
        Item {
            readonly property real cabeza: de.mix(0.2, 0.42, de.seg(0.2, 1))
            readonly property real hecho: de.mix(cabeza, 0.94, de.sale(0.16, 0.86))
            FotoDemo { x: 48; y: 8; width: 144; height: 81; foto: "boda_14"; gris: de.apagado; sy: 0.7; luz: de.penumbra * de.mix(0.4, 1, de.sale(0.2, 0.5)) }
            Item { x: 104; y: 32.5; width: 32; height: 32; opacity: 1 - de.seg(0.2, 0.4); visible: opacity > 0.01; rotation: 900 * de.seg(0, 0.4)
                Arco { anchors.fill: parent; grosor: 4; color: de.claro; inicio: -90; barrido: 250 } }
            Rectangle { x: 20; y: 113; width: 200; height: 12; radius: 6; color: Qt.rgba(1, 1, 1, 0.13); antialiasing: true }
            Rectangle { x: 20 + 200 * parent.cabeza; y: 113; width: 200 * (parent.hecho - parent.cabeza); height: 12; radius: 6; color: de.oro; antialiasing: true; visible: width > 1 }
            Rectangle { x: 20; y: 113; width: 200 * parent.cabeza + 3; height: 12; radius: 6; color: Qt.alpha(de.claro, 0.55); antialiasing: true }
            Rectangle { x: 18 + 200 * parent.cabeza; y: 103; width: 5; height: 32; radius: 2.5; color: de.claro; antialiasing: true }
        }
    }
    // (25-dic) el editor: las tomas caen una a una en su línea y la aguja la recorre; debajo, su sonido
    Component { id: cEditor
        Item {
            readonly property var an: [0.2, 0.15, 0.24, 0.17, 0.24]
            function desde(n) { var x = 0; for (var j = 0; j < n; j++) x += an[j]; return x }
            Repeater { model: 5
                FotoDemo { readonly property real k: de.mix(0.62, 1, de.llega(0.06 + 0.1 * index, 0.3 + 0.1 * index)); x: 16 + 208 * parent.desde(index); y: 50 - 30 * (1 - de.seg(0.06 + 0.1 * index, 0.26 + 0.1 * index)); width: 208 * parent.an[index] - 3; height: 46; radio: 6
                    foto: ["boda_03", "boda_07", "boda_14", "boda_03", "boda_07"][index]; sy: [0.35, 0.6, 0.7, 0.35, 0.6][index]; gris: de.apagado; luz: de.penumbra * k } }
            Rectangle { x: 16; y: 102; width: 205; height: 22; radius: 6; color: Qt.rgba(1, 1, 1, 0.08); antialiasing: true }
            Repeater { model: 26
                Rectangle { x: 23 + 7.6 * index; width: 3; height: 4 + 12 * Math.abs(Math.sin(index * 1.7) * Math.cos(index * 0.4)); y: 113 - height / 2; radius: 1.5; antialiasing: true; color: Qt.alpha(de.claro, 0.3 + 0.55 * de.seg(0.5 + 0.015 * index, 0.56 + 0.015 * index)) } }
            Repeater { model: [[0.04, 0.26], [0.6, 0.22]]
                Rectangle { x: 16 + 208 * modelData[0]; y: 26; width: 208 * modelData[1] * de.sale(0.5 + 0.12 * index, 0.76 + 0.12 * index); height: 16; radius: 5; color: de.oro; antialiasing: true; visible: width > 2 } }
            Rectangle { x: 14 + 208 * de.va_y_viene(0.3, 1) * 0.98; y: 18; width: 4; height: 112; radius: 2; color: de.claro; antialiasing: true }
        }
    }
    // otro programa le manda una orden y este le contesta
    Component { id: cApi
        Item {
            readonly property real golpeI: Math.sin(Math.PI * de.seg(0.44, 0.6))
            readonly property real golpeD: Math.sin(Math.PI * de.seg(0.86, 1))
            Rectangle { x: 78; y: 73; width: de.mix(18, 84, de.va_y_viene(0, 0.2)); height: 2.4; color: Qt.alpha(de.oro, 0.8); antialiasing: true }
            Rectangle { x: 144; y: 73; width: 18; height: 2.4; color: Qt.alpha(de.oro, 0.8); antialiasing: true }
            Repeater { model: 3
                Rectangle { readonly property real k: de.va_y_viene(0.16 + 0.06 * index, 0.42 + 0.06 * index)
                    x: de.mix(160, 72, k); y: 68; width: 12; height: 12; radius: 6; color: de.oro; antialiasing: true; visible: k > 0.01 && k < 0.99 } }
            Repeater { model: 3      // (la respuesta se queda en el camino: así se lee también quieta)
                Rectangle { readonly property real k: de.va_y_viene(0.54 + 0.07 * index, 0.82 + 0.07 * index)
                    x: de.mix(72, [134, 114, 94][index], k); y: 68; width: 12; height: 12; radius: 6; color: "#5CD69A"; antialiasing: true; visible: k > 0.01 } }
            Repeater { model: ["claqueta", "codigo"]
                Rectangle { x: 14 + 142 * index; y: 39; width: 70; height: 70; radius: 18; antialiasing: true; color: "#1B2426"
                    scale: 1 + 0.09 * (index ? parent.golpeD : parent.golpeI); border.width: 2; border.color: Qt.alpha(de.claro, 0.75)
                    Image { anchors.centerIn: parent; width: 36; height: 36; mipmap: true; source: "image://icono/" + modelData + "/F4F5F5/36"; sourceSize: Qt.size(144, 144); opacity: de.mix(0.55, 1, de.vida) } } }
        }
    }
    // el teléfono vibra y le llega la palomita
    Component { id: cCelular
        Item {
            readonly property real tiembla: Math.sin(de.t * 62) * Math.sin(Math.PI * de.seg(0.1, 0.58))
            Repeater { model: 4
                Arco { readonly property real lado: 100 + 34 * (index % 2); x: 120 - lado / 2; y: 74 - lado / 2; width: lado; height: lado; grosor: 3.4; color: de.oro
                    inicio: index < 2 ? 160 : -20; barrido: 40; opacity: Math.sin(Math.PI * de.seg(0.1 + 0.1 * (index % 2), 0.56 + 0.06 * (index % 2))) ; visible: opacity > 0.02 } }
            Item { x: de.mix(86, 50, de.va_y_viene(0.46, 0.68)); y: 12; width: 68; height: 124; rotation: 6 * parent.tiembla
                Rectangle { anchors.fill: parent; radius: 14; color: "#0A0D0E"; border.width: 3; border.color: de.claro; antialiasing: true }
                Rectangle { anchors.horizontalCenter: parent.horizontalCenter; y: 8; width: 18; height: 3.4; radius: 1.7; color: Qt.alpha(de.claro, 0.6) }
                FotoDemo { x: 6; y: 16; width: 56; height: 94; radio: 6; foto: "xv_31"; sy: 0.5; zoom: 1.1; gris: de.apagado; luz: 0.62 * de.penumbra; filo: "transparent" } }
            Rectangle { readonly property real k: de.llega(0.5, 0.78)
                x: 94; y: 32; width: 124; height: 50; radius: 15; antialiasing: true; color: "#F4F5F5"; scale: 0.6 + 0.4 * k; opacity: de.seg(0.5, 0.6); visible: opacity > 0.01
                transformOrigin: Item.Left
                Aro { x: 10; y: 10; width: 30; height: 30; bien: "#1FA76B"; vivo: de.vivo; estado: de.t > 0.7 ? "listo" : "espera" }
                Rectangle { x: 51; y: 15; width: 58; height: 6; radius: 3; color: "#2A3033"; antialiasing: true }
                Rectangle { x: 51; y: 28; width: 38; height: 6; radius: 3; color: "#A9B2B5"; antialiasing: true } }
        }
    }
    // los programas pesados se van y queda este
    Component { id: cLiberar
        Item {
            Rectangle { x: 62; y: 38; width: 116; height: 76; radius: 10; antialiasing: true; color: "#1B2426"; border.width: 2.4; border.color: de.oro
                scale: 1 + 0.22 * de.llega(0.62, 0.95)
                Rectangle { x: 10; y: 9; width: 26; height: 4; radius: 2; color: Qt.alpha(de.oro, 0.8) }
                Rectangle { anchors.centerIn: parent; anchors.verticalCenterOffset: 4; width: 34; height: 34; radius: 17; color: de.oro; antialiasing: true
                    Image { anchors.centerIn: parent; anchors.horizontalCenterOffset: 1.5; width: 15; height: 15; mipmap: true; source: "image://icono/play/1A1407/15"; sourceSize: Qt.size(60, 60) } } }
            Repeater { model: [[12, 8, -40, -30, -5], [138, 14, 46, -34, 4], [20, 78, -46, 34, 4], [130, 80, 44, 36, -4]]
                Rectangle { readonly property real k: de.va_y_viene(0.1 + 0.13 * index, 0.42 + 0.13 * index)
                    x: modelData[0] + modelData[2] * k; y: modelData[1] + modelData[3] * k; width: 92; height: 62; radius: 9; antialiasing: true
                    rotation: modelData[4]; scale: 1 - 0.45 * k; opacity: 1 - k; visible: opacity > 0.01
                    color: ["#3A4A52", "#4A4038", "#38463C", "#443A48"][index]; border.width: 1.4; border.color: Qt.rgba(1, 1, 1, 0.34)
                    Rectangle { x: 9; y: 9; width: 30; height: 4; radius: 2; color: Qt.rgba(1, 1, 1, 0.55) }
                    Repeater { model: 3; Rectangle { x: 9; y: 24 + 11 * index; width: [70, 52, 62][index]; height: 4; radius: 2; color: Qt.rgba(1, 1, 1, 0.16) } }
                    Rectangle { x: 74; y: 4; width: 14; height: 14; radius: 7; antialiasing: true; color: parent.k > 0.001 ? "#E5534B" : Qt.rgba(1, 1, 1, 0.2)
                        Image { anchors.centerIn: parent; width: 8; height: 8; mipmap: true; source: "image://icono/x/FFFFFF/8"; sourceSize: Qt.size(32, 32) } } } }
        }
    }
    // la ola se calma
    Component { id: cQuieto
        Item {
            readonly property real a: 46 * (1 - de.va_y_viene(0.05, 0.92))
            readonly property real pasa: 15 * de.seg(0, 0.95)
            Repeater { model: 33
                Rectangle { readonly property bool medio: index === 16
                    width: medio ? 17 : 6.4; height: width; radius: width / 2; antialiasing: true; x: 20 + 6.25 * index - width / 2
                    y: 74 - width / 2 + parent.a * Math.sin(index * 0.36 - parent.pasa); color: medio ? de.oro : de.claro; opacity: medio ? 1 : 0.85; z: medio ? 1 : 0 } }
        }
    }
    // el mundo da la vuelta y lo escrito también: sale la bandera (sin letras: aquí no se enseña nada escrito)
    Component { id: cIngles
        Item {
            id: mundo
            readonly property real g: de.va_y_viene(0.05, 0.95)
            Item { x: 20; y: 28; width: 92; height: 92; opacity: de.mix(0.6, 1, de.vida)
                transform: Rotation { origin.x: 46; origin.y: 46; axis { x: 0; y: 1; z: 0 } angle: 360 * mundo.g }
                Image { anchors.fill: parent; mipmap: true; source: "image://icono/idioma/F4F5F5/92"; sourceSize: Qt.size(368, 368) } }
            Item { x: 124; y: 40; width: 98; height: 68; scale: 1 + 0.08 * Math.sin(Math.PI * mundo.g)
                transform: Scale { origin.y: 34; yScale: Math.max(0.02, Math.abs(Math.cos(Math.PI * mundo.g))) }
                Rectangle { anchors.fill: parent; radius: 9; antialiasing: true; color: "#1B2426"; border.width: 2; border.color: Qt.alpha(de.claro, 0.75); visible: mundo.g <= 0.5
                    Repeater { model: [56, 70, 40]; Rectangle { x: 14; y: 16 + 15 * index; width: modelData; height: 6; radius: 3; color: Qt.alpha(de.claro, 0.7); antialiasing: true } } }
                Item { anchors.fill: parent; visible: mundo.g > 0.5
                    Repeater { model: 7; Rectangle { y: 68 / 7 * index; width: 98; height: 68 / 7 + 0.4; color: index % 2 ? "#F4F1EA" : "#C5434C" } }
                    Rectangle { width: 44; height: 68 / 7 * 4; color: "#2E4778"
                        Repeater { model: 9; Rectangle { x: 6 + 14 * (index % 3); y: 6 + 11.5 * Math.floor(index / 3); width: 4.4; height: 4.4; radius: 2.2; color: "#FFFFFF"; antialiasing: true } } }
                    Rectangle { anchors.fill: parent; color: "transparent"; border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.35) } } }
        }
    }
}
