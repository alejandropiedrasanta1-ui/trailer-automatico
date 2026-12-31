// (25-dic, la persona: «menos texto y más motions») LO QUE PASA EN UN AVISO, pasando: en el sitio del emblema, una escena en vez de la frase. Al
// elegir, la escena HACE lo elegido (contesta) y entonces el aviso se va. Los dos estilos de ventana (Popup.qml, datos.escena = { es, …lo suyo }).
//   cancela { parte }            la línea va por ahí y se para · cancelar: lo que falta se cae y lo hecho se junta · seguir: la cabeza sigue
//   corte   { parte, mal, sigue } la línea se parte donde se paró · continuar: se une y sigue
//   rearma  {}                   lo tocado a mano, con su lápiz · volver a armar: todas las tomas se dan la vuelta · lo editado: se junta en un video
//   borra   {}                   los cuadritos de la caché, junto a tus fotos con candado · borrar: caen a la papelera, uno tras otro
//   lleno   { libre, necesita }  lo que cabe y lo que falta, a escala
//   reel    {}                   de un Reel a tu video: los mismos cortes con tus fotos
//   permisos { cuales: [{i, t}] } cada permiso, con su candado · darlos: los candados se abren uno tras otro
//   antivirus { deja }           la carpeta del programa choca con el escudo · copiar: entra en su lista · ya lo hice: pasa
//   celular { codigo }           ntfy, el «+» que se toca y el código que se escribe · probar: el aviso cae en el teléfono
//   libera  { de, a, lleno, parte, falta }  tu disco lleno y el nuevo, con todo · liberar: lo dorado se vacía (con falta: antes pasa lo que falta)
//   trae    { de, a }            lo que se quedó en el de antes · traerlo: vuela al nuevo · quitarlo: cae
//   clave   { hace }             activa: la llave entra, gira y el candado se abre · suelta: pasa a otra computadora (al decir que sí) · libre: ya pasó
//   baja    {}                   lo que se descarga cae a trocitos y llena su sitio · bajar: se acaba de llenar
//   cola    { n, hace, empieza } los eventos en fila · empezar (el botón `empieza`): avanza uno · vacia: caen
//   carpeta { falta, hace }      le entran sus fotos y videos · saca: se va del programa con todo dentro, y su candado
//   version {}                   la ventana y lo que le llega · actualizar: se instala, se cierra y se vuelve a abrir
//   une     {}                   (la página del trabajo, al terminar) las tomas se juntan en un video
//   queda   { parte }            (la página del trabajo, al cancelar) lo hecho, junto y en el centro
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
    height: (cual === "reel" ? 252 : cual === "lleno" ? 176 : cual === "celular" ? 230 : 206) * e
    Accessible.role: Accessible.Graphic

    property real t: 0
    property real r: 0
    property int eligio: -1
    readonly property int dura: ({ cancela: 1500, corte: 1900, rearma: 1700, borra: 1300, lleno: 1500, reel: 3000, permisos: 1700, antivirus: 1500, clave: 1800, baja: 2050, cola: 1200, carpeta: 1600, celular: 2700, libera: 1500, trae: 1300, version: 1500, une: 1600, queda: 700 })[cual] || 1200
    NumberAnimation { id: reloj; target: es; property: "t"; from: 0; to: es.dura; duration: es.dura }
    NumberAnimation { id: hace; target: es; property: "r"; from: 0; to: 1; duration: ({ borra: 900, cola: 900, clave: 900, baja: 900, celular: 1000, version: 1250, libera: 1050 })[es.cual] || 760; onFinished: es.acabo() }
    Timer { id: espera; interval: 200; onTriggered: reloj.restart() }      // (cuando la tarjeta ya le hizo sitio)
    function _entra() { hace.stop(); r = 0; eligio = -1; if (_calma) { espera.stop(); reloj.stop(); t = dura } else { t = 0; espera.restart() } }
    onVivoChanged: if (vivo) _entra(); else { espera.stop(); reloj.stop() }
    onCualChanged: if (vivo) _entra()
    Component.onCompleted: if (vivo) _entra()
    // true = lo enseña y avisa con acabo(); false = no hay nada que enseñar: el aviso se va ya
    function contesta(i) {
        var si = cual === "clave" && i === 0 && d.hace === "suelta" || cual === "baja" && i === 0 || cual === "cola" && i === (d.empieza === undefined ? 0 : d.empieza) || cual === "carpeta" && i === 0 && d.hace === "saca" || cual === "cancela" || i === 0 && ["borra", "permisos", "celular", "libera", "version"].indexOf(cual) >= 0 || i < 2 && (cual === "rearma" || cual === "trae" || cual === "antivirus" && d.deja)
            || cual === "corte" && i === 0 && d.sigue
        if (!si) return false
        espera.stop(); if (reloj.running) { reloj.stop(); t = dura }
        eligio = i; hace.restart()
        return true
    }

    function u(v) { return v * e * 1.18 }
    function f(a, b) { return Math.max(0, Math.min(1, (t - a) / (b - a))) }
    function g(a, b) { return Math.max(0, Math.min(1, (r - a) / (b - a))) }
    function lim1(x) { return Math.max(0, Math.min(1, x)) }
    function sale(x) { x = lim1(x); return 1 - Math.pow(1 - x, 4) }
    function pasa(x) { return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(2 - 2 * x, 3) / 2 }
    function mix(a, b, x) { return a + (b - a) * x }
    IslaPlantillaLibres { id: libres }
    readonly property var fotos: d.fotos && d.fotos.length > 3 ? d.fotos : [libres.url("14"), libres.url("09"), libres.url("10"), libres.url("17"), libres.url("11"), libres.url("13")]
    function foto(j) { return fotos[j % fotos.length] }
    readonly property color prende: isla ? "white" : tono
    component Ficha: Item {                       // un cuadro con su dibujo, que se enciende
        id: ficha
        property string icono: ""
        property real luz: 0
        width: es.u(104); height: width
        Rectangle { anchors.fill: parent; radius: width / 4; antialiasing: true; color: es.hueco }
        Rectangle { anchors.fill: parent; radius: width / 4; antialiasing: true; color: es.prende; opacity: ficha.luz; visible: opacity > 0.01 }
        IslaIcono { anchors.centerIn: parent; nombre: ficha.icono; tam: parent.width * 0.44; grosor: 1.6; color: ficha.luz > 0.5 ? "black" : "white" }
    }
    component Sello: Rectangle {                  // la chapa redonda de una esquina
        property string icono: "ok"
        width: es.u(50); height: width; radius: width / 2; antialiasing: true; color: "white"; border.width: es.u(5); border.color: es.isla ? "black" : "#151516"; visible: scale > 0.02 && opacity > 0.01
        IslaIcono { anchors.centerIn: parent; nombre: parent.icono; tam: es.u(24); color: "black"; grosor: 2.3 }
    }

    // ================================================== la línea: seis tomas, y la cabeza que las recorre
    Item {
        id: linea
        visible: ["cancela", "corte", "rearma", "une", "queda"].indexOf(es.cual) >= 0
        width: es.u(560); height: es.u(96); anchors.centerIn: parent
        anchors.horizontalCenterOffset: queda ? es.u((560 - para_) / 2) : suelta ? es.u((560 - para_) / 2) * es.pasa(es.g(0.25, 0.8)) : 0      // (lo hecho se queda en el centro)
        readonly property var largos: [96, 66, 118, 74, 104, 72]
        readonly property var sitios: { var x = 0, l = []; for (var j = 0; j < 6; j++) { l.push(x); x += largos[j] + 6 } return l }
        readonly property bool cancela: es.cual === "cancela"
        readonly property bool corte: es.cual === "corte"
        readonly property bool une: es.cual === "une"
        readonly property bool queda: es.cual === "queda"
        readonly property int hechas: une ? 6 : Math.max(1, Math.min(5, Math.round(6 * (es.d.parte === undefined ? 0.5 : es.d.parte))))
        readonly property real para_: es.cual === "rearma" || une ? 560 : sitios[hechas] - 3
        readonly property bool sigue: es.eligio >= 0 && (corte || cancela && es.eligio > 0)
        readonly property bool suelta: cancela && es.eligio === 0
        readonly property bool junta: es.cual === "rearma" && es.eligio === 0
        readonly property bool otra: es.cual === "rearma" && es.eligio === 1
        readonly property real cabeza: sigue ? es.mix(para_, 560, es.pasa(es.g(0.12, 0.92))) : para_ * es.pasa(une ? es.f(180, 860) : es.f(120, 1100))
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
                readonly property real junta: linea.junta ? es.pasa(es.g(0, 0.62)) : linea.une ? es.pasa(es.f(880, 1360)) : 0
                readonly property real vuelta: linea.otra ? es.g(0.09 * index, 0.42 + 0.09 * index) : 0
                readonly property bool mano: es.cual === "rearma" && index === 2 && !es.d.limpio      // (limpio: nada tocado a mano)
                readonly property real alza: mano ? es.sale(es.f(700, 1050)) * (1 - junta) * (1 - vuelta) : 0
                readonly property real luz: es.cual === "rearma" || linea.queda ? 1 : Math.max(0, Math.min(1, (linea.cabeza - linea.sitios[index]) / linea.largos[index] * 3))
                width: es.u(es.mix(linea.largos[index], 152, junta)); height: es.u(96)
                x: es.u(es.mix(linea.sitios[index], 204, junta)) + (pendiente ? es.u(26) * linea.roto : -es.u(10) * linea.roto)
                y: es.u(26) * (1 - entra) + es.u(130) * cae * cae + (pendiente ? es.u(12) * linea.roto : 0) - es.u(16) * alza
                rotation: (pendiente ? 5 * linea.roto * (linea.hechas === index ? 1 : 0.8) : 0) + cae * (index % 2 ? 16 : -14)
                z: junta > 0 ? (index === 2 ? 3 : 0) : mano ? 2 : 1
                opacity: entra * (1 - Math.max(0, cae * 1.6 - 0.6)) * (index === 2 ? 1 : 1 - Math.max(0, junta * 2 - 1))
                visible: opacity > 0.01 && !(linea.queda && pendiente)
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
            visible: es.cual !== "rearma" && !linea.queda && opacity > 0.01
            readonly property color parada: linea.corte && es.d.mal && !linea.sigue && linea.roto > 0.2 ? es.mal : linea.corte ? es.tono : "white"
            x: es.u(linea.cabeza) - width / 2; y: -es.u(20); width: es.u(6); height: es.u(136); radius: width / 2; antialiasing: true; color: parada
            Behavior on color { ColorAnimation { duration: 160 } }
            opacity: es.f(60, 200) * (linea.suelta ? 1 - es.g(0, 0.25) : linea.une ? 1 - es.f(820, 940) : 1)
            Rectangle { anchors.horizontalCenter: parent.horizontalCenter; y: -height / 2; width: es.u(22); height: width; radius: width / 2; antialiasing: true; color: parent.color
                scale: 1 + 0.5 * Math.sin(Math.PI * es.f(1100, 1420)) }      // (se para: un latido)
        }
        // lo tocado a mano
        Item {
            visible: es.cual === "rearma" && !es.d.limpio && opacity > 0.01
            opacity: es.f(760, 900) * (1 - es.g(0, 0.2)); width: es.u(44); height: width
            x: es.u(linea.sitios[2] + linea.largos[2]) - width * 0.62; y: -es.u(42) + es.u(20) * (1 - es.sale(es.f(760, 1100)))
            Rectangle { anchors.fill: parent; radius: width / 2; color: es.tono; antialiasing: true }
            IslaIcono { anchors.centerIn: parent; nombre: "lapiz"; tam: es.u(25); color: es.isla ? "black" : "#1A1407"; grosor: 2.2 }
        }
        // en un video
        Rectangle { z: 9; visible: scale > 0.02; anchors.verticalCenter: parent.verticalCenter; x: es.u(280) - width / 2; width: es.u(54); height: width; radius: width / 2; antialiasing: true; color: "white"
            scale: linea.junta ? es.sale(es.g(0.55, 0.9)) : linea.une ? es.sale(es.f(1260, 1560)) : 0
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

    // ================================================== los permisos, con su candado
    Item {
        id: permisos
        visible: es.cual === "permisos"
        readonly property var cuales: visible && es.d.cuales ? es.d.cuales : []
        width: es.u(Math.max(1, cuales.length) * 150 - 46); height: es.u(158); anchors.centerIn: parent
        Repeater {
            model: permisos.cuales
            Item {
                id: pide
                required property int index
                required property var modelData
                readonly property real entra: es.sale(es.f(60 + index * 110, 560 + index * 110))
                readonly property real mueve: es.f(760 + index * 130, 1400 + index * 60)
                readonly property real abre: es.eligio === 0 ? es.pasa(es.g(0.1 * index, 0.5 + 0.1 * index)) : 0
                x: es.u(index * 150); y: es.u(4) + es.u(26) * (1 - entra); width: es.u(104); height: es.u(150); opacity: entra
                Ficha { icono: pide.modelData.i || "candado"; luz: pide.abre }
                Sello { x: es.u(68); y: es.u(66); icono: pide.abre > 0.5 ? "ok" : "candado"; color: pide.abre > 0.5 ? "white" : es.tono
                    rotation: 16 * Math.sin(4 * Math.PI * pide.mueve) * (1 - pide.mueve); scale: es.sale(es.f(420 + pide.index * 110, 760 + pide.index * 110)) + 0.22 * Math.sin(Math.PI * pide.abre) }
                Text { anchors.horizontalCenter: parent.horizontalCenter; y: es.u(122); text: pide.modelData.t || ""; color: es.isla ? "#A9A9B0" : "#C8D1D3"; font.family: es.letra; font.pixelSize: es.u(22); font.weight: Font.DemiBold }
            }
        }
    }

    // ================================================== el antivirus: la carpeta del programa choca con el escudo
    Item {
        id: guarda
        visible: es.cual === "antivirus"
        width: es.u(440); height: es.u(160); anchors.centerIn: parent; anchors.horizontalCenterOffset: es.u(62) * (1 - pasa)      // (los dos, en el centro)
        readonly property real va: es.pasa(es.f(140, 640))
        readonly property real rebota: es.sale(es.f(640, 1080))
        readonly property real copia: es.eligio === 0 ? es.pasa(es.g(0, 0.55)) : 0          // una copia entra en su lista
        readonly property real pasa: es.eligio === 1 ? es.pasa(es.g(0.05, 0.75)) : 0         // y ya la deja pasar
        readonly property real si: Math.max(es.eligio === 0 ? es.g(0.5, 0.7) : 0, es.eligio === 1 ? es.g(0, 0.2) : 0)
        Ficha { id: carpetaP; icono: "carpeta"; y: es.u(28); opacity: es.f(40, 260)
            x: es.u(es.mix(es.mix(es.mix(-40, 78, guarda.va), 14, guarda.rebota), 336, guarda.pasa)); rotation: -9 * Math.sin(Math.PI * es.f(640, 1080)); luz: guarda.pasa }
        Ficha { icono: "carpeta"; luz: 1; visible: guarda.copia > 0 && opacity > 0.01; x: es.u(es.mix(14, 168, guarda.copia)); y: es.u(28) - es.u(34) * Math.sin(Math.PI * guarda.copia); scale: es.mix(1, 0.3, guarda.copia); opacity: 1 - es.g(0.45, 0.58) }
        IslaIcono { id: escudo; anchors.horizontalCenter: parent.horizontalCenter; y: 0; nombre: "escudo"; tam: es.u(160); grosor: 1.1; opacity: es.f(0, 260)
            color: guarda.si > 0.5 ? "white" : es.f(620, 660) > 0 && es.f(1000, 1400) < 1 ? es.mal : es.tono; Behavior on color { ColorAnimation { duration: 180 } }
            scale: 1 + 0.09 * Math.sin(Math.PI * es.f(620, 900)) + 0.06 * Math.sin(Math.PI * guarda.si) }
        IslaIcono { anchors.centerIn: escudo; anchors.verticalCenterOffset: -es.u(4); nombre: guarda.si > 0.5 ? "ok" : "x"; tam: es.u(62); grosor: 2; color: escudo.color; opacity: guarda.pasa > 0.3 && guarda.pasa < 0.8 ? 0 : 1
            Behavior on opacity { NumberAnimation { duration: 120 } }
            dibuja: guarda.si > 0.5 ? 1 : es.sale(es.f(640, 900)) }
    }

    // ================================================== el celular: ntfy, el «+» y el código
    Item {
        id: cel
        visible: es.cual === "celular"
        width: es.u(560); height: es.u(188); anchors.centerIn: parent
        readonly property string codigo: String(es.d.codigo || "")
        readonly property real cae: es.eligio === 0 ? es.sale(es.g(0.12, 0.5)) : 0
        readonly property real toca: es.f(700, 1040)
        Rectangle { id: tele; width: es.u(106); height: parent.height; radius: es.u(24); antialiasing: true; color: es.hueco; border.width: es.u(4); border.color: "white"
            y: es.u(24) * (1 - es.sale(es.f(40, 520))); opacity: es.f(40, 300); rotation: 5 * Math.sin(8 * Math.PI * es.g(0.4, 0.9)) * (1 - es.g(0.4, 0.9))
            Rectangle { anchors.horizontalCenter: parent.horizontalCenter; y: es.u(13); width: es.u(26); height: es.u(6); radius: height / 2; color: "white"; opacity: 0.8 }
            Text { anchors.horizontalCenter: parent.horizontalCenter; y: es.u(76); text: "ntfy"; color: "white"; font.family: es.letra; font.pixelSize: es.u(32); font.weight: Font.Bold; opacity: 1 - 0.6 * cel.cae }
            Rectangle { x: es.u(11); width: parent.width - 2 * x; height: es.u(40); radius: es.u(12); antialiasing: true; color: "white"; y: es.u(es.mix(4, 28, cel.cae)); opacity: Math.min(1, cel.cae * 2); visible: opacity > 0.01
                IslaIcono { x: es.u(9); anchors.verticalCenter: parent.verticalCenter; nombre: "ok"; tam: es.u(22); color: "black"; grosor: 2.4 }
                Rectangle { x: es.u(38); anchors.verticalCenter: parent.verticalCenter; width: es.u(34); height: es.u(6); radius: height / 2; color: "black"; opacity: 0.35 } }
        }
        Rectangle { id: mas; x: es.u(136); anchors.verticalCenter: parent.verticalCenter; width: es.u(56); height: width; radius: width / 2; antialiasing: true; color: es.prende; scale: es.sale(es.f(420, 720)) - 0.16 * Math.sin(Math.PI * cel.toca); visible: scale > 0.02
            IslaIcono { anchors.centerIn: parent; nombre: "mas"; tam: es.u(28); color: "black"; grosor: 2.4 } }
        Rectangle { anchors.centerIn: mas; width: mas.width * (1 + 0.8 * es.sale(cel.toca)); height: width; radius: width / 2; color: "transparent"; antialiasing: true; border.width: es.u(3); border.color: es.prende; opacity: cel.toca > 0 ? 1 - cel.toca : 0; visible: opacity > 0.01 }
        Rectangle { x: es.u(208); anchors.verticalCenter: parent.verticalCenter; height: es.u(64); radius: height / 2; antialiasing: true; color: es.hueco; width: es.u(352); opacity: es.f(980, 1160); visible: opacity > 0.01
            Text { id: cod; x: (parent.width - ancho.width) / 2; anchors.verticalCenter: parent.verticalCenter; color: "white"; font.family: es.letra; font.weight: Font.DemiBold; font.pixelSize: es.u(29)
                text: cel.codigo.slice(0, Math.round(cel.codigo.length * es.f(1140, 2300))); Accessible.name: cel.codigo }
            TextMetrics { id: ancho; font: cod.font; text: cel.codigo }
            Rectangle { x: cod.x + cod.width + es.u(3); anchors.verticalCenter: parent.verticalCenter; width: es.u(3); height: es.u(32); color: es.prende; opacity: 1 - es.f(2400, 2600); visible: opacity > 0.01 } }
    }

    // ================================================== los discos: el de antes y el de ahora
    Item {
        id: discos
        visible: es.cual === "libera" || es.cual === "trae"
        width: es.u(420); height: es.u(172); anchors.centerIn: parent
        readonly property bool vacia: es.cual === "libera"
        readonly property bool vuela: es.eligio >= 0 && (vacia ? !!es.d.falta : es.eligio === 1)
        readonly property real alto: 110
        readonly property real parte: Math.max(0.1, Math.min(1, Number(es.d.parte || 0.25)))
        readonly property real lleno: Math.max(parte, Math.min(1, Number(es.d.lleno || 0)))
        readonly property real sube: es.pasa(es.f(260, 980))
        readonly property real baja: vacia && es.eligio === 0 ? es.pasa(es.d.falta ? es.g(0.42, 1) : es.g(0, 0.85)) : 0
        component Disco: Item {
            property string letra: ""
            property real llega: 0
            width: es.u(130); height: es.u(172); opacity: llega; transform: Translate { y: es.u(22) * (1 - llega) }
            Rectangle { width: parent.width; height: width; radius: es.u(30); antialiasing: true; color: es.hueco }
            Text { anchors.horizontalCenter: parent.horizontalCenter; y: es.u(138); text: parent.letra; color: "white"; font.family: es.letra; font.pixelSize: es.u(28); font.weight: Font.Bold }
        }
        Disco { letra: String(es.d.de || ""); llega: es.sale(es.f(40, 520))
            Item { visible: discos.vacia; x: es.u(10); y: es.u(10); width: es.u(110); height: es.u(discos.alto)
                Rectangle { id: fijo; anchors.bottom: parent.bottom; width: parent.width; height: es.u(discos.alto) * Math.max(0, discos.lleno - discos.parte) * discos.sube; radius: Math.min(es.u(20), height / 2); antialiasing: true; color: "white"; opacity: 0.22 }
                Rectangle { anchors.bottom: fijo.top; anchors.bottomMargin: fijo.height > 0 ? es.u(4) : 0; width: parent.width; height: Math.max(0, es.u(discos.alto) * discos.parte * discos.sube * (1 - discos.baja) - es.u(4)); radius: Math.min(es.u(20), height / 2); antialiasing: true; color: es.tono; visible: height > 1 } }
        }
        Disco { x: es.u(290); letra: String(es.d.a || ""); llega: es.sale(es.f(160, 640))
            Sello { x: es.u(40); y: es.u(40); border.width: 0; visible: discos.vacia && scale > 0.02; scale: (es.d.falta ? 0 : es.sale(es.f(760, 1080))) + (es.d.falta && es.eligio === 0 ? es.sale(es.g(0.4, 0.6)) : 0) } }
        IslaIcono { x: es.u(192); y: es.u(47); nombre: "flecha"; tam: es.u(36); grosor: 1.8; color: "white"; opacity: 0.55 * es.f(600, 900) * (es.eligio >= 0 && !discos.vuela ? 1 - es.g(0, 0.2) : 1) }
        Repeater {
            model: es.cual === "trae" || discos.vacia && es.d.falta ? 6 : 0
            Rectangle {
                required property int index
                readonly property real nace: es.sale(es.f(420 + 50 * index, 760 + 50 * index))
                readonly property real va: discos.vuela ? es.pasa(es.g(0.03 * index, (discos.vacia ? 0.3 : 0.72) + 0.03 * index)) : 0
                readonly property real cae: es.cual === "trae" && es.eligio === 0 ? es.g(0.04 * index, 0.7 + 0.04 * index) : 0
                width: es.u(26); height: width; radius: es.u(7); antialiasing: true; color: es.tono; rotation: 180 * va + 40 * cae
                x: es.u(22 + (index % 3) * 31 + 290 * va); y: es.u(discos.vacia ? 16 : 34) + es.u(Math.floor(index / 3) * 32 - 46 * Math.sin(Math.PI * va) + 120 * cae * cae)
                scale: nace; opacity: nace * (1 - cae * cae); visible: opacity > 0.01
            }
        }
    }

    // ================================================== la versión nueva: llega, se instala y el programa se vuelve a abrir
    Item {
        id: nueva
        visible: es.cual === "version"
        width: es.u(300); height: es.u(166); anchors.centerIn: parent
        readonly property real mete: es.eligio === 0 ? es.pasa(es.g(0, 0.26)) : 0
        readonly property real cierra: es.eligio === 0 ? es.pasa(es.g(0.26, 0.46)) : 0
        readonly property real abre: es.eligio === 0 ? es.sale(es.g(0.5, 0.86)) : 0
        Item { id: marcoP; x: es.u(38); y: es.u(6); width: es.u(224); height: es.u(142); opacity: es.sale(es.f(40, 420)) * (abierta > 0.02 ? 1 : 0)
            readonly property real abierta: Math.max(1 - nueva.cierra, nueva.abre)
            transform: Scale { origin.x: marcoP.width / 2; origin.y: marcoP.height / 2; yScale: Math.max(0.02, marcoP.abierta); xScale: 0.7 + 0.3 * marcoP.abierta }
            Rectangle { anchors.fill: parent; radius: es.u(22); antialiasing: true; color: es.hueco }
            Repeater { model: 3
                Rectangle { required property int index; x: es.u(16 + index * 15); y: es.u(14); width: es.u(8); height: width; radius: width / 2; color: "white"; opacity: 0.5 } }
            Repeater { model: es.cual === "version" ? 3 : 0
                IslaFoto { required property int index; x: es.u(14 + index * 67); y: es.u(36); width: es.u(61); height: es.u(92); radio: es.u(12); lado: 260; viva: false; funde: 0; donde: libres.caja; base: es.isla ? "#1E1E21" : "#1B1C1E"
                    fuente: es.foto(index + (nueva.abre > 0 ? 3 : 0)); oscuro: 0.35 * (1 - nueva.abre) } }
        }
        Rectangle { visible: nueva.cierra > 0.6 && nueva.abre < 0.2; anchors.centerIn: marcoP; width: es.u(150); height: es.u(4); radius: height / 2; color: es.prende }      // (cerrado: una raya, como una pantalla que se apaga)
        Rectangle { width: es.u(76); height: width; radius: width / 2; antialiasing: true; color: es.prende; border.width: es.u(6) * (1 - nueva.mete); border.color: es.isla ? "black" : "#151516"
            x: es.u(es.mix(212, 112, nueva.mete)); y: es.u(es.mix(es.mix(-10, 86, es.sale(es.f(520, 1000))), 39, nueva.mete)); scale: (1 - 0.7 * es.g(0.2, 0.4)) * (1 + 0.1 * Math.sin(Math.PI * es.f(1000, 1360))); opacity: es.f(520, 700) * (1 - es.g(0.3, 0.42)); visible: opacity > 0.01
            IslaIcono { anchors.centerIn: parent; nombre: "descarga"; tam: es.u(36); color: "black"; grosor: 2; gesto: es.t > 1000 } }
        Sello { x: es.u(224); y: es.u(108); scale: es.eligio === 0 ? es.sale(es.g(0.76, 0.96)) : 0 }
    }

    // ================================================== (31-dic) la clave: abre el candado, o pasa de esta computadora a otra
    Item {
        id: clave
        visible: es.cual === "clave"
        width: es.u(440); height: es.u(170); anchors.centerIn: parent
        readonly property bool activa: es.d.hace === "activa"
        readonly property real gira: activa ? es.pasa(es.f(820, 1180)) : 0
        readonly property real abre: activa ? es.sale(es.f(1160, 1480)) : 0
        // el candado, que se enciende al abrirse
        Rectangle { visible: clave.activa; anchors.centerIn: ficCand; width: ficCand.width * (1 + 0.62 * es.sale(es.f(1180, 1800))); height: width; radius: width / 4; antialiasing: true; color: "transparent"
            border.width: es.u(3); border.color: es.prende; opacity: 0.8 * es.f(1180, 1220) * (1 - es.f(1280, 1800)) }
        Ficha { id: ficCand; visible: clave.activa; x: es.u(158); y: es.u(18); width: es.u(124); icono: clave.abre > 0.02 ? "candado_abre" : "candado"; luz: clave.abre; opacity: es.sale(es.f(40, 420)); scale: 1 + 0.08 * Math.sin(Math.PI * es.f(1160, 1480)) }
        // las dos computadoras
        component Compu: Item {
            property real luz: 0
            property real llega: 0
            width: es.u(148); height: es.u(122); opacity: llega; transform: Translate { y: es.u(20) * (1 - llega) }
            Rectangle { width: parent.width; height: es.u(98); radius: es.u(18); antialiasing: true; color: es.hueco; border.width: es.u(3); border.color: Qt.rgba(1, 1, 1, 0.14 + 0.5 * parent.luz) }
            Rectangle { x: (parent.width - width) / 2; y: es.u(104); width: es.u(64); height: es.u(8); radius: height / 2; antialiasing: true; color: "white"; opacity: 0.18 + 0.5 * parent.luz }
        }
        readonly property real cruza: activa ? 0 : es.d.hace === "libre" ? es.pasa(es.f(620, 1500)) : es.eligio === 0 ? es.pasa(es.g(0.05, 0.86)) : 0
        Compu { visible: !clave.activa; x: es.u(16); y: es.u(26); llega: es.sale(es.f(40, 460)); luz: 1 - clave.cruza }
        Compu { visible: !clave.activa; x: es.u(276); y: es.u(26); llega: es.sale(es.f(160, 580)); luz: clave.cruza }
        // la llave
        Rectangle {
            id: llave
            readonly property real v: es.pasa(es.f(240, 820))
            width: es.u(62); height: width; radius: width / 2; antialiasing: true; color: es.prende
            x: clave.activa ? es.u(es.mix(20, 126, v)) : es.u(es.mix(59, 319, clave.cruza)); y: clave.activa ? es.u(es.mix(-6, 92, v)) : es.u(44 - 58 * Math.sin(Math.PI * clave.cruza))
            opacity: clave.activa ? es.f(240, 420) * (1 - es.f(1160, 1300)) : es.f(300, 520); scale: clave.activa ? 1 - 0.25 * es.f(1160, 1300) : es.sale(es.f(300, 700)); visible: opacity > 0.01
            IslaIcono { anchors.centerIn: parent; nombre: "llave"; tam: es.u(33); color: "black"; grosor: 2; rotation: clave.activa ? 90 * clave.gira : 360 * clave.cruza }
        }
        Sello { x: es.u(250); y: es.u(106); visible: clave.activa && scale > 0.02; scale: es.sale(es.f(1380, 1700)) }
    }

    // ================================================== (31-dic) lo que se baja: cae a trocitos y lo va llenando
    Item {
        id: bajada
        visible: es.cual === "baja"
        width: es.u(300); height: es.u(180); anchors.centerIn: parent
        readonly property real lleno: Math.min(1, 0.62 * es.f(420, 1900) + (es.eligio === 0 ? 0.38 * es.pasa(es.g(0.05, 0.7)) : 0))
        Rectangle { id: vaso; x: es.u(92); y: es.u(58); width: es.u(116); height: width; radius: es.u(30); antialiasing: true; color: es.hueco; opacity: es.sale(es.f(40, 400)); scale: 1 + 0.07 * Math.sin(Math.PI * es.g(0.6, 1)) }
        Item { x: vaso.x; y: vaso.y; width: vaso.width; height: vaso.height; scale: vaso.scale
            Rectangle { x: es.u(9); width: parent.width - es.u(18); height: Math.max(0, (parent.height - es.u(18)) * bajada.lleno); y: parent.height - es.u(9) - height; radius: Math.min(es.u(22), height / 2); antialiasing: true; color: es.prende; visible: height > 1 }
            IslaIcono { anchors.centerIn: parent; nombre: "destello"; tam: es.u(54); grosor: 1.6; color: bajada.lleno > 0.56 ? "black" : "white"; gesto: es.t > 700 } }
        Repeater {
            model: es.cual === "baja" ? 12 : 0
            Rectangle {
                required property int index
                readonly property real va: es.f(180 + index * 120, 640 + index * 120)
                width: es.u(17 + (index * 5) % 9) * (1 - 0.4 * va); height: width; radius: es.u(6); antialiasing: true; color: es.prende
                x: es.u(150 + (1 - va) * (((index * 47) % 150) - 75)) - width / 2; y: es.u(es.mix(-12, 66, va * va)); rotation: 130 * va * (index % 2 ? 1 : -1)
                opacity: Math.min(1, va * 5) * (1 - es.lim1((va - 0.86) / 0.14)); visible: opacity > 0.01
            }
        }
        Sello { x: es.u(180); y: es.u(144) - es.u(14); scale: es.eligio === 0 ? es.sale(es.g(0.7, 0.98)) : 0 }
    }

    // ================================================== (31-dic) la cola: los eventos, uno detrás de otro
    Item {
        id: fila
        visible: es.cual === "cola"
        width: es.u(460); height: es.u(170); anchors.centerIn: parent
        readonly property int cuantos: Math.max(1, Math.min(5, Number(es.d.n || 3)))
        readonly property bool cae: es.d.hace === "vacia" && es.eligio === 0
        readonly property real pasa1: es.d.hace !== "vacia" && es.eligio >= 0 ? es.pasa(es.g(0, 0.9)) : 0
        readonly property real an: 118 + (cuantos - 1) * 66
        Repeater {
            model: es.cual === "cola" ? fila.cuantos : 0
            Item {
                required property int index
                readonly property real j: index - fila.pasa1                        // (al empezar, todos avanzan un sitio)
                readonly property real entra: es.sale(es.f(60 + index * 110, 620 + index * 110))
                readonly property real va: fila.cae ? es.g(0.07 * index, 0.6 + 0.07 * index) : 0
                readonly property real esc: 1 - 0.13 * Math.max(0, j) + 0.12 * Math.max(0, -j)
                z: 10 - index
                width: es.u(118); height: es.u(152); scale: esc; opacity: entra * (1 - va) * (j < 0 ? 1 + j : 1); visible: opacity > 0.01
                x: es.u((460 - fila.an) / 2 + j * 66 + 60 * (1 - entra)); y: es.u(9 + 190 * va * va); rotation: va * (index % 2 ? 14 : -12)
                IslaFoto { anchors.fill: parent; radio: es.u(20); lado: 360; viva: false; funde: 0; donde: libres.caja; base: es.isla ? "#1E1E21" : "#1B1C1E"; fuente: es.foto(parent.index); oscuro: Math.max(0, Math.min(0.66, 0.24 * parent.j)) }
                Rectangle { anchors.fill: parent; radius: es.u(20); color: "transparent"; antialiasing: true; border.width: es.u(4); border.color: es.isla ? "black" : "#151516"; visible: fila.cuantos > 1 }
                Rectangle { anchors.centerIn: parent; width: es.u(50); height: width; radius: width / 2; color: "white"; antialiasing: true; visible: scale > 0.02
                    scale: es.d.hace === "vacia" ? 0 : parent.index === 0 ? es.sale(es.f(700, 1050)) : parent.index === 1 ? es.sale((fila.pasa1 - 0.6) / 0.4) : 0
                    IslaIcono { anchors { centerIn: parent; horizontalCenterOffset: es.u(1.4) } nombre: "play"; tam: es.u(24); color: "black" } }
            }
        }
    }

    // ================================================== (31-dic) la carpeta del evento: le entran sus fotos y videos, o sale del programa con todo dentro
    Item {
        id: carpe
        visible: es.cual === "carpeta"
        width: es.u(440); height: es.u(176); anchors.centerIn: parent
        readonly property bool saca: es.d.hace === "saca"
        readonly property real fuera: saca && es.eligio === 0 ? es.pasa(es.g(0, 0.85)) : 0
        readonly property real late: Math.sin(Math.PI * es.f(1220, 1560))
        // el sitio que ocupaba en el programa
        Rectangle { visible: carpe.saca; anchors.centerIn: parent; width: es.u(190); height: es.u(166); radius: es.u(34); antialiasing: true; color: es.hueco; opacity: es.sale(es.f(40, 420)) }
        Item {
            id: cubo
            width: es.u(150); height: es.u(118); x: es.u(145 + 200 * carpe.fuera); y: es.u(carpe.saca ? 34 : 54); scale: (0.9 + 0.1 * es.sale(es.f(40, 460))) * (1 + 0.05 * carpe.late); opacity: es.f(40, 300) * (1 - es.g(0.6, 0.9) * (carpe.saca ? 1 : 0)); transformOrigin: Item.Bottom
            Rectangle { x: es.u(8); y: 0; width: es.u(62); height: es.u(40); radius: es.u(12); antialiasing: true; color: Qt.darker(es.isla ? "#D8D8DC" : es.tono, 1.45) }
            Rectangle { y: es.u(14); width: parent.width; height: es.u(100); radius: es.u(18); antialiasing: true; color: Qt.darker(es.isla ? "#D8D8DC" : es.tono, 1.45) }
            Repeater {
                model: es.cual === "carpeta" ? 4 : 0
                IslaFoto {
                    required property int index
                    readonly property real va: carpe.saca ? 1 : es.pasa(es.f(260 + index * 210, 820 + index * 210))
                    readonly property real alto: carpe.saca ? 0 : 1
                    width: es.u(64); height: es.u(74); radio: es.u(11); lado: 260; viva: false; funde: 0; donde: libres.caja; fuente: es.foto(index); z: index
                    x: es.u(es.mix([-128, 214, -66, 150][index], 12 + index * 21, va)); y: es.u(es.mix([-20, -34, -48, -40][index], 6, va) - 34 * Math.sin(Math.PI * va) * alto); rotation: es.mix([-22, 18, -9, 12][index], [-7, 3, -2, 6][index], va)
                    opacity: carpe.saca ? es.f(60, 300) : Math.min(1, va * 6); visible: opacity > 0.01
                }
            }
            Rectangle { z: 9; y: es.u(38); width: parent.width; height: es.u(80); radius: es.u(18); antialiasing: true; color: es.isla ? "#EDEDF0" : es.tono
                IslaIcono { anchors.centerIn: parent; nombre: carpe.saca ? "carpeta" : es.d.falta === "video" ? "video" : "foto"; tam: es.u(38); grosor: 1.9; color: "black"; gesto: es.t > 1220 } }
        }
        // (sus archivos, a salvo)
        Rectangle { visible: carpe.saca && scale > 0.02; x: cubo.x + es.u(118); y: es.u(116); width: es.u(46); height: width; radius: width / 2; color: "white"; antialiasing: true; border.width: es.u(4); border.color: es.isla ? "black" : "#151516"; scale: es.sale(es.f(520, 860)); opacity: cubo.opacity
            IslaIcono { anchors.centerIn: parent; nombre: "candado"; tam: es.u(23); color: "black"; grosor: 2.1; gesto: es.t > 700 } }
    }
}
