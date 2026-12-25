// (25-dic, la persona: «menos texto y más motions») LO QUE PASA EN UN AVISO, pasando: en el sitio del emblema, una escena en vez de la frase. Al
// elegir, la escena HACE lo elegido (contesta) y entonces el aviso se va. Los dos estilos de ventana (Popup.qml, datos.escena = { es, …lo suyo }).
//   cancela { parte }            la línea va por ahí y se para · cancelar: lo que falta se cae y lo hecho se junta · seguir: la cabeza sigue
//   corte   { parte, mal, sigue } la línea se parte donde se paró · continuar: se une y sigue
//   rearma  {}                   lo tocado a mano, con su lápiz · volver a armar: todas las tomas se dan la vuelta · lo editado: se junta en un video
//   borra   {}                   los cuadritos de la caché, junto a tus fotos con candado · borrar: caen a la papelera, uno tras otro
//   lleno   { libre, necesita }  lo que cabe y lo que falta, a escala
//   reel    {}                   de un Reel a tu video: los mismos cortes con tus fotos
// Un solo reloj (`t`, en ms) que corre una vez, y otro (`r`, 0-1) para la respuesta: en reposo no hay nada corriendo.
import QtQuick

Item {
    id: es
    property string cual: ""
    property var d: ({})                          // lo suyo
    property real e: 0.6                          // la escala de la ventana
    property bool isla: false
    property color tono: "#E2B04F"
    property color mal: "#E5534B"
    property string letra: "Segoe UI"
    property bool vivo: false                     // el aviso, abierto
    readonly property bool _calma: typeof quieto !== "undefined" && quieto
    readonly property color hueco: isla ? "#1E1E21" : Qt.rgba(1, 1, 1, 0.07)
    signal acabo()
    height: (cual === "reel" ? 252 : cual === "lleno" ? 176 : 206) * e
    Accessible.role: Accessible.Graphic

    property real t: 0
    property real r: 0
    property int eligio: -1
    readonly property int dura: ({ cancela: 1500, corte: 1900, rearma: 1700, borra: 1300, lleno: 1500, reel: 3000 })[cual] || 1200
    NumberAnimation { id: reloj; target: es; property: "t"; from: 0; to: es.dura; duration: es.dura }
    NumberAnimation { id: hace; target: es; property: "r"; from: 0; to: 1; duration: es.cual === "borra" ? 900 : 760; onFinished: es.acabo() }
    Timer { id: espera; interval: 200; onTriggered: reloj.restart() }      // (cuando la tarjeta ya le hizo sitio)
    function _entra() { hace.stop(); r = 0; eligio = -1; if (_calma) { espera.stop(); reloj.stop(); t = dura } else { t = 0; espera.restart() } }
    onVivoChanged: if (vivo) _entra(); else { espera.stop(); reloj.stop() }
    onCualChanged: if (vivo) _entra()
    Component.onCompleted: if (vivo) _entra()
    // true = lo enseña y avisa con acabo(); false = no hay nada que enseñar: el aviso se va ya
    function contesta(i) {
        var si = cual === "cancela" || cual === "borra" && i === 0 || cual === "rearma" && i < 2 || cual === "corte" && i === 0 && d.sigue
        if (!si) return false
        espera.stop(); if (reloj.running) { reloj.stop(); t = dura }
        eligio = i; hace.restart()
        return true
    }

    function u(v) { return v * e * 1.18 }
    function f(a, b) { return Math.max(0, Math.min(1, (t - a) / (b - a))) }
    function g(a, b) { return Math.max(0, Math.min(1, (r - a) / (b - a))) }
    function sale(x) { return 1 - Math.pow(1 - x, 4) }
    function pasa(x) { return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(2 - 2 * x, 3) / 2 }
    function mix(a, b, x) { return a + (b - a) * x }
    IslaPlantillaLibres { id: libres }
    readonly property var fotos: d.fotos && d.fotos.length > 3 ? d.fotos : [libres.url("14"), libres.url("09"), libres.url("10"), libres.url("17"), libres.url("11"), libres.url("13")]
    function foto(j) { return fotos[j % fotos.length] }

    // ================================================== la línea: seis tomas, y la cabeza que las recorre
    Item {
        id: linea
        visible: es.cual === "cancela" || es.cual === "corte" || es.cual === "rearma"
        width: es.u(560); height: es.u(96); anchors.centerIn: parent
        anchors.horizontalCenterOffset: suelta ? es.u((560 - para_) / 2) * es.pasa(es.g(0.25, 0.8)) : 0      // (lo hecho se queda en el centro)
        readonly property var largos: [96, 66, 118, 74, 104, 72]
        readonly property var sitios: { var x = 0, l = []; for (var j = 0; j < 6; j++) { l.push(x); x += largos[j] + 6 } return l }
        readonly property bool cancela: es.cual === "cancela"
        readonly property bool corte: es.cual === "corte"
        readonly property int hechas: Math.max(1, Math.min(5, Math.round(6 * (es.d.parte === undefined ? 0.5 : es.d.parte))))
        readonly property real para_: es.cual === "rearma" ? 560 : sitios[hechas] - 3
        readonly property bool sigue: es.eligio >= 0 && (corte || cancela && es.eligio > 0)
        readonly property bool suelta: cancela && es.eligio === 0
        readonly property bool junta: es.cual === "rearma" && es.eligio === 0
        readonly property bool otra: es.cual === "rearma" && es.eligio === 1
        readonly property real cabeza: sigue ? es.mix(para_, 560, es.pasa(es.g(0.12, 0.92))) : para_ * es.pasa(es.f(120, 1100))
        // la línea, partida: el trozo de la derecha se descuelga
        readonly property real roto: corte ? es.sale(es.f(1080, 1420)) * (sigue ? 1 - es.pasa(es.g(0, 0.3)) : 1) : 0
        Repeater {
            model: 6
            Item {
                id: toma
                required property int index
                readonly property bool pendiente: es.cual !== "rearma" && index >= linea.hechas
                readonly property real entra: es.sale(es.f(40 + index * 45, 460 + index * 45))
                readonly property real cae: linea.suelta && pendiente ? es.g(0.04 * (index - linea.hechas), 0.5 + 0.04 * (index - linea.hechas)) : 0
                readonly property real junta: linea.junta ? es.pasa(es.g(0, 0.62)) : 0
                readonly property real vuelta: linea.otra ? es.g(0.09 * index, 0.42 + 0.09 * index) : 0
                readonly property bool mano: es.cual === "rearma" && index === 2
                readonly property real alza: mano ? es.sale(es.f(700, 1050)) * (1 - junta) * (1 - vuelta) : 0
                readonly property real luz: es.cual === "rearma" ? 1 : Math.max(0, Math.min(1, (linea.cabeza - linea.sitios[index]) / linea.largos[index] * 3))
                width: es.u(es.mix(linea.largos[index], 152, junta)); height: es.u(96)
                x: es.u(es.mix(linea.sitios[index], 204, junta)) + (pendiente ? es.u(26) * linea.roto : -es.u(10) * linea.roto)
                y: es.u(26) * (1 - entra) + es.u(130) * cae * cae + (pendiente ? es.u(12) * linea.roto : 0) - es.u(16) * alza
                rotation: (pendiente ? 5 * linea.roto * (linea.hechas === index ? 1 : 0.8) : 0) + cae * (index % 2 ? 16 : -14)
                z: junta > 0 ? (index === 2 ? 3 : 0) : mano ? 2 : 1
                opacity: entra * (1 - Math.max(0, cae * 1.6 - 0.6)) * (index === 2 ? 1 : 1 - Math.max(0, junta * 2 - 1))
                visible: opacity > 0.01
                transform: Scale { origin.x: toma.width / 2; origin.y: toma.height / 2; xScale: Math.max(0.02, Math.abs(Math.cos(Math.PI * toma.vuelta))) }
                IslaFoto {
                    anchors.fill: parent; radio: es.u(16); lado: 360; viva: false; funde: 0; donde: libres.caja; base: es.isla ? "#1E1E21" : "#1B1C1E"
                    fuente: es.foto(toma.index + (toma.vuelta > 0.5 ? 3 : 0)); oscuro: 0.72 * (1 - toma.luz)
                }
                Rectangle { anchors.fill: parent; anchors.margins: -es.u(3); radius: es.u(19); color: "transparent"; antialiasing: true; border.width: es.u(4); border.color: es.tono; opacity: toma.alza; visible: opacity > 0.01 }
            }
        }
        // la cabeza
        Rectangle {
            visible: es.cual !== "rearma" && opacity > 0.01
            readonly property color parada: linea.corte && es.d.mal && !linea.sigue && linea.roto > 0.2 ? es.mal : linea.corte ? es.tono : "white"
            x: es.u(linea.cabeza) - width / 2; y: -es.u(20); width: es.u(6); height: es.u(136); radius: width / 2; antialiasing: true; color: parada
            Behavior on color { ColorAnimation { duration: 160 } }
            opacity: es.f(60, 200) * (linea.suelta ? 1 - es.g(0, 0.25) : 1)
            Rectangle { anchors.horizontalCenter: parent.horizontalCenter; y: -height / 2; width: es.u(22); height: width; radius: width / 2; antialiasing: true; color: parent.color
                scale: 1 + 0.5 * Math.sin(Math.PI * es.f(1100, 1420)) }      // (se para: un latido)
        }
        // lo tocado a mano
        Item {
            visible: es.cual === "rearma" && opacity > 0.01
            opacity: es.f(760, 900) * (1 - es.g(0, 0.2)); width: es.u(44); height: width
            x: es.u(linea.sitios[2] + linea.largos[2]) - width * 0.62; y: -es.u(42) + es.u(20) * (1 - es.sale(es.f(760, 1100)))
            Rectangle { anchors.fill: parent; radius: width / 2; color: es.tono; antialiasing: true }
            IslaIcono { anchors.centerIn: parent; nombre: "lapiz"; tam: es.u(25); color: es.isla ? "black" : "#1A1407"; grosor: 2.2 }
        }
        // en un video
        Rectangle { z: 9; visible: scale > 0.02; anchors.verticalCenter: parent.verticalCenter; x: es.u(280) - width / 2; width: es.u(54); height: width; radius: width / 2; antialiasing: true; color: "white"
            scale: linea.junta ? es.sale(es.g(0.55, 0.9)) : 0
            IslaIcono { anchors { centerIn: parent; horizontalCenterOffset: es.u(1.4) } nombre: "play"; tam: es.u(25); color: "black" } }
    }

    // ================================================== la caché, a la papelera
    Item {
        visible: es.cual === "borra"
        width: es.u(500); height: es.u(150); anchors.centerIn: parent
        // tus fotos, que no se tocan
        Repeater {
            model: es.cual === "borra" ? 3 : 0
            IslaFoto {
                required property int index
                readonly property real entra: es.sale(es.f(60 + index * 60, 560 + index * 60))
                width: es.u(104); height: es.u(132); radio: es.u(18); lado: 360; viva: false; funde: 0; donde: libres.caja; fuente: es.foto(index)
                x: es.u(6 + index * 20); y: es.u(8 + (2 - index) * 3) + es.u(24) * (1 - entra); rotation: (index - 1) * 7 * entra; opacity: entra
            }
        }
        Rectangle { x: es.u(118); y: es.u(100); width: es.u(46); height: width; radius: width / 2; color: "white"; antialiasing: true; scale: es.sale(es.f(520, 860))
            IslaIcono { anchors.centerIn: parent; nombre: "candado"; tam: es.u(25); color: "black"; grosor: 2.1; gesto: es.t > 700 } }
        Repeater {
            model: es.cual === "borra" ? 12 : 0
            Rectangle {
                required property int index
                readonly property int c: index % 4
                readonly property int l: Math.floor(index / 4)
                readonly property real entra: es.sale(es.f(260 + index * 34, 620 + index * 34))
                readonly property real va: es.pasa(es.g(0.045 * index, 0.42 + 0.045 * index))
                width: es.u(30) * (1 - 0.55 * va); height: width; radius: es.u(8); antialiasing: true; color: es.tono
                x: es.u(es.mix(216 + c * 38, 443, va)) + (es.u(30) - width) / 2; y: es.u(es.mix(26 + l * 38, 52, va) - 74 * Math.sin(Math.PI * va)) + es.u(30) * (1 - entra)
                rotation: 200 * va; opacity: entra * (0.42 + 0.58 * ((index * 5) % 7) / 6) * (1 - Math.max(0, va * 5 - 4)); visible: opacity > 0.01
            }
        }
        IslaIcono { id: cesta; x: es.u(406); y: es.u(34); nombre: "papelera"; tam: es.u(88); grosor: 1.5; color: "white"; opacity: es.f(120, 420)
            gesto: es.eligio === 0; scale: 1 + 0.07 * Math.sin(Math.PI * es.g(0.4, 1)) }
    }

    // ================================================== lo que cabe y lo que falta
    Item {
        id: tanque
        visible: es.cual === "lleno"
        width: es.u(560); height: es.u(130); anchors.centerIn: parent
        readonly property real parte: Math.max(0.03, Math.min(1, Number(es.d.libre || 0) / Math.max(0.001, Number(es.d.necesita || 1))))
        readonly property real va: es.pasa(es.f(160, 1000))
        Rectangle { id: tubo; y: es.u(62); width: parent.width; height: es.u(52); radius: height / 2; color: es.hueco; antialiasing: true
            border.width: es.u(3); border.color: Qt.rgba(es.mal.r, es.mal.g, es.mal.b, 0.35 + 0.65 * Math.abs(Math.sin(Math.PI * 1.5 * es.f(900, 1500)))) }
        Rectangle { y: tubo.y + es.u(8); x: es.u(8); height: es.u(36); radius: height / 2; antialiasing: true; color: es.tono; width: Math.max(height, (tanque.width - es.u(16)) * tanque.parte * tanque.va) }
        component Cifra: Text { color: "white"; font.family: es.letra; font.pixelSize: es.u(42); font.weight: Font.Bold; y: 0 }
        Cifra { x: Math.max(0, Math.min(tanque.width * 0.62 - width, (tanque.width - es.u(16)) * tanque.parte * tanque.va + es.u(8) - width / 2)); text: (Number(es.d.libre || 0) * tanque.va).toFixed(1) }
        Cifra { anchors.right: parent.right; text: Number(es.d.necesita || 0).toFixed(0) + " GB"; color: es.mal; opacity: es.f(300, 620) }
    }

    // ================================================== de un Reel, tu video
    Item {
        id: reel
        visible: es.cual === "reel"
        width: es.u(430); height: es.u(206); anchors.centerIn: parent
        readonly property var cortes: [300, 760, 1060, 1500, 1800, 2300]            // cuándo cambia la toma, en los dos
        function va(atraso) { var n = 0; for (var j = 0; j < cortes.length; j++) if (es.t - atraso >= cortes[j]) n++; return n }
        component Tele: Item {
            id: tele
            property int n: 0
            property int desde: 0
            width: es.u(116); height: es.u(206)
            Rectangle { anchors.fill: parent; radius: es.u(24); color: es.hueco; antialiasing: true }
            IslaFoto { anchors.fill: parent; anchors.margins: es.u(6); radio: es.u(19); lado: 420; viva: false; funde: 130; donde: libres.caja; base: es.isla ? "#1E1E21" : "#1B1C1E"; fuente: tele.n > 0 || tele.desde === 0 ? es.foto(tele.desde + tele.n) : "" }
        }
        Tele { n: reel.va(0); x: 0; opacity: es.f(0, 220) }
        Repeater {      // cada corte viaja del uno al otro
            model: es.cual === "reel" ? 6 : 0
            Rectangle {
                required property int index
                readonly property real v: es.f(reel.cortes[index], reel.cortes[index] + 420)
                width: es.u(6); height: es.u([54, 34, 70, 40, 62, 46][index]); radius: width / 2; antialiasing: true; color: es.tono
                x: es.u(es.mix(128, 296, es.pasa(v))); anchors.verticalCenter: parent.verticalCenter
                opacity: Math.sin(Math.PI * v); visible: opacity > 0.01
            }
        }
        Tele { n: reel.va(420); desde: 2; x: es.u(314); opacity: es.f(0, 220)
            Rectangle { anchors.centerIn: parent; width: es.u(50); height: width; radius: width / 2; color: "white"; antialiasing: true; scale: es.sale(es.f(2560, 2900)); visible: scale > 0.02
                IslaIcono { anchors { centerIn: parent; horizontalCenterOffset: es.u(1.4) } nombre: "play"; tam: es.u(23); color: "black" } } }
    }
}
