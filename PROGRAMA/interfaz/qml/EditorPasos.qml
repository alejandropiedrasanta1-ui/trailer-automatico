// (25-dic, la persona: «debe funcionar con DaVinci Free y Studio y Premiere Pro, y sin ellos también») LLEVAR EL EVENTO A SU EDITOR, enseñado y no
// escrito: mientras se prepara, la línea se va llenando con sus tomas; luego, cada paso HACIÉNDOSE (el proyecto que se abre, el menú que se despliega,
// las teclas que se pulsan, la ruta que se pega) y debajo, en tres palabras, cuál es. Da dos vueltas y se queda quieto; un paso se repite al tocarlo.
// Los dos estilos de ventana (Popup.qml, forma «editor»), cada uno con su color.
//   d = { fase: "prepara" | "pasos" | "listo", pasos: [{ e: escena, t: texto, teclas: ["Ctrl", "I"] }], menu: ["Espacio de trabajo", "Scripts"], fotos: [url] }
import QtQuick
import QtQuick.Shapes

Item {
    id: ep
    property var d: ({})
    property bool isla: false
    property real e: 0.6                         // la escala de la ventana
    property string familia: "Segoe UI"
    property color oro: "#FFFFFF"
    property bool vivo: true                     // el aviso, abierto
    property bool calma: false                   // «menos movimiento»: cada escena, ya hecha
    readonly property string fase: d.fase || "prepara"
    readonly property var pasos: d.pasos || []
    readonly property var fotos: d.fotos || []
    readonly property color tinta: isla ? "#000000" : "#1A1407"       // la letra sobre lo encendido
    readonly property color caja: isla ? "#1E1E21" : Qt.rgba(1, 1, 1, 0.055)
    readonly property color cosa: isla ? "#2E2E33" : "#2A3133"        // una ventana, una tecla
    readonly property color raya: isla ? "#55555C" : "#59666A"        // lo escrito que no importa
    property int cual: 0
    property int vueltas: 0
    readonly property var paso: pasos[cual] || ({})
    readonly property string escena: fase === "pasos" ? paso.e || "" : fase
    readonly property int dura: ({ prepara: 2800, listo: 2200, menu: 3400, pega: 3000, teclas: 2000 })[escena] || 2600
    property real g: 0                           // por dónde va la escena, 0-1
    implicitWidth: 820 * e
    implicitHeight: columna.height
    height: implicitHeight

    function u(v) { return v * e }
    function tr(a, b) { var x = (g - a) / (b - a); return x < 0 ? 0 : x > 1 ? 1 : x }
    function suave(a, b) { var x = tr(a, b); return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(2 - 2 * x, 3) / 2 }
    function sale(a, b) { var x = 1 - tr(a, b); return 1 - x * x * x }
    function mix(a, b, f) { return a + (b - a) * f }
    function toque(a) { var x = tr(a, a + 0.09); return Math.sin(Math.PI * x) }          // un clic: baja y sube
    function entre(c1, c2, f) { return Qt.rgba(mix(c1.r, c2.r, f), mix(c1.g, c2.g, f), mix(c1.b, c2.b, f), mix(c1.a, c2.a, f)) }

    // ---- el turno de cada uno
    function empieza() { an.stop(); g = 0; if (calma || !vivo) { g = 1; return } an.start() }
    function ve(n) { vueltas = 2; cual = n; empieza() }                                   // tocado: ese, una vez
    onEscenaChanged: empieza()
    onCualChanged: if (fase === "pasos") empieza()
    onFaseChanged: { cual = 0; vueltas = 0 }
    onVivoChanged: if (vivo) { if (vueltas >= 2) { vueltas = 1; cual = 0 } empieza() } else an.stop()     // (al volver a mirarlo, otra vuelta)
    Component.onCompleted: empieza()
    NumberAnimation { id: an; target: ep; property: "g"; from: 0; to: 1; duration: ep.dura; onFinished: ep.sigue() }
    Timer { id: pausa; interval: 520; onTriggered: ep.otro() }
    function sigue() { if (fase === "prepara") { empieza(); return } if (fase === "pasos" && vueltas < 2) pausa.restart() }
    function otro() {
        if (fase !== "pasos" || vueltas >= 2 || !vivo) return
        if (cual + 1 < pasos.length) cual++
        else { vueltas++; if (vueltas < 2) { if (pasos.length > 1) cual = 0; else empieza() } }
    }

    // ---------------------------------------------------------------- piezas
    component Raya: Rectangle { height: ep.u(10); radius: height / 2; antialiasing: true; color: ep.raya }
    component Letra: Text { color: "white"; font { family: ep.familia; pixelSize: Math.max(8, ep.u(24)); weight: Font.DemiBold } }
    // el puntero: de dónde a dónde, y cuándo pulsa
    component Puntero: Item {
        id: pu
        property real pulsa: 0
        z: 20; scale: 1 - 0.16 * pulsa; transformOrigin: Item.TopLeft
        Rectangle { x: -ep.u(26); y: x; width: ep.u(52); height: width; radius: width / 2; antialiasing: true; color: ep.oro; opacity: 0.34 * pu.pulsa; scale: 0.5 + 0.7 * pu.pulsa }
        Shape { preferredRendererType: Shape.CurveRenderer; scale: ep.u(2.1); transformOrigin: Item.TopLeft
            ShapePath { strokeColor: "#101012"; strokeWidth: 1.3; fillColor: "white"; joinStyle: ShapePath.RoundJoin; PathSvg { path: "M0 0 L0 17 L4.4 13.2 L7.3 20 L10.4 18.6 L7.5 12 L13.2 11.6 Z" } } }
    }
    component Tecla: Item {
        id: te
        property string dice: ""
        property real baja: 0
        property real alto: 108
        property color cuerpo: ep.cosa
        width: Math.max(ep.u(alto), lt.implicitWidth + ep.u(alto * 0.52)); height: ep.u(alto)
        Rectangle { anchors.fill: parent; anchors.topMargin: ep.u(8); radius: ep.u(te.alto * 0.24); antialiasing: true; color: Qt.darker(te.cuerpo, 1.7) }
        Rectangle { width: parent.width; height: parent.height; y: ep.u(8) * te.baja; radius: ep.u(te.alto * 0.24); antialiasing: true; color: ep.entre(te.cuerpo, ep.oro, te.baja)
            Text { id: lt; anchors.centerIn: parent; text: te.dice; color: ep.entre(Qt.color("white"), ep.tinta, te.baja); font { family: ep.familia; pixelSize: Math.max(8, ep.u(te.alto * 0.37)); weight: Font.DemiBold } } }
    }
    // la línea del evento: títulos, tomas y sonido; `f` = cuánto hay puesto, `va` = la aguja (< 0, sin ella)
    component Linea: Item {
        id: li
        property real f: 1
        property real va: -1
        readonly property var tomas: [0.12, 0.09, 0.14, 0.08, 0.11, 0.13, 0.09, 0.12, 0.12]
        function desde(l, n) { var x = 0; for (var j = 0; j < n; j++) x += l[j]; return x }
        function hay(x) { var q = (f * 1.16 - x) / 0.16; return q < 0 ? 0 : q > 1 ? 1 : 1 - Math.pow(1 - q, 3) }
        readonly property real aire: ep.u(5)
        Repeater { model: [[0.05, 0.2], [0.42, 0.16], [0.74, 0.18]]
            Rectangle { required property var modelData; readonly property real h: li.hay(modelData[0]); x: modelData[0] * li.width; width: modelData[1] * li.width * h; height: li.height * 0.15; radius: height * 0.34; antialiasing: true; color: ep.oro; opacity: 0.92 * h } }
        Repeater { model: li.tomas
            Rectangle { id: to; required property int index; required property var modelData; readonly property real x0: li.desde(li.tomas, index); readonly property real h: li.hay(x0)
                x: x0 * li.width; y: li.height * 0.23 + (1 - h) * ep.u(18); width: modelData * li.width - li.aire; height: li.height * 0.44; radius: ep.u(11); antialiasing: true; clip: true; opacity: h
                color: ["#4A4A50", "#5B5B62", "#44444A"][index % 3]
                IslaFoto { anchors.fill: parent; visible: ep.fotos.length > 0; fuente: visible ? String(ep.fotos[to.index % ep.fotos.length]) : ""; radio: ep.u(11); viva: false; funde: 0; lado: 260 } } }
        Rectangle { readonly property real h: li.hay(0.02); y: li.height * 0.75; width: (li.width - li.aire) * Math.min(1, li.f * 1.05); height: li.height * 0.25; radius: ep.u(11); antialiasing: true; color: ep.cosa; opacity: h; clip: true
            Row { anchors.verticalCenter: parent.verticalCenter; x: ep.u(10); spacing: ep.u(5)
                Repeater { model: Math.floor(li.width / Math.max(1, ep.u(10))); Rectangle { required property int index; anchors.verticalCenter: parent.verticalCenter; width: ep.u(5); radius: width / 2; color: "#8E8E95"; height: li.height * 0.25 * (0.2 + 0.56 * Math.abs(Math.sin(index * 1.9) * Math.cos(index * 0.37))) } } } }
        Rectangle { visible: li.va >= 0 && li.va <= 1; x: li.va * li.width - width / 2; y: -ep.u(12); width: Math.max(2, ep.u(4)); height: li.height + ep.u(24); radius: width / 2; color: "white"; antialiasing: true
            Rectangle { anchors.horizontalCenter: parent.horizontalCenter; y: -ep.u(4); width: ep.u(18); height: width; radius: width / 2; color: "white"; antialiasing: true } }
    }

    Column {
        id: columna
        width: parent.width; spacing: ep.u(24)
        // ------------------------------------------------------------ la escena
        Rectangle {
            id: mesa
            anchors.horizontalCenter: parent.horizontalCenter
            width: Math.min(parent.width, ep.u(820)); height: ep.u(330); radius: ep.u(ep.isla ? 44 : 28); antialiasing: true; clip: true
            color: ep.caja
            readonly property real x0: (width - ep.u(760)) / 2          // las escenas, en una hoja de 760 × 330
            opacity: 1
            Accessible.role: Accessible.Graphic; Accessible.name: ep.fase === "pasos" ? (ep.cual + 1) + ". " + (ep.paso.t || "") : ""

            // la línea, llenándose; y ya en el editor, con su palomita
            Linea { visible: ep.escena === "prepara"; x: mesa.x0 + ep.u(60); y: ep.u(74); width: ep.u(640); height: ep.u(182); f: ep.suave(0, 0.78); va: ep.suave(0, 0.78) * 0.995; opacity: 1 - ep.tr(0.92, 1) }
            Item { visible: ep.escena === "listo"; anchors.fill: parent
                Linea { x: mesa.x0 + ep.u(60); y: ep.u(74); width: ep.u(640); height: ep.u(182); opacity: ep.mix(1, 0.34, ep.suave(0.34, 0.6)); va: ep.g < 0.4 ? ep.suave(0, 0.38) : -1 }
                Rectangle { anchors.centerIn: parent; width: ep.u(132) * ep.sale(0.36, 0.66); height: width; radius: width / 2; antialiasing: true; color: ep.oro; visible: width > 1
                    IslaIcono { anchors.centerIn: parent; nombre: "ok"; tam: ep.u(70); grosor: 2; dibuja: ep.suave(0.52, 0.86); visible: dibuja > 0.01; color: ep.tinta } }
            }

            // se abre un proyecto cualquiera
            Item { id: es1; visible: ep.escena === "proyecto"; anchors.fill: parent
                readonly property real abre: ep.suave(0.62, 0.9)
                Rectangle { x: mesa.x0 + ep.u(140); y: ep.u(36); width: ep.u(480); height: ep.u(258); radius: ep.u(24); antialiasing: true; color: ep.cosa; clip: true
                    Raya { x: ep.u(28); y: ep.u(28); width: ep.u(120) }
                    Repeater { model: 3
                        Item { required property int index; x: ep.u(28 + index * 146); y: ep.u(70); width: ep.u(132); height: ep.u(120)
                            Rectangle { width: parent.width; height: ep.u(86); radius: ep.u(14); antialiasing: true; color: ep.isla ? "#3F3F45" : "#3B4447"; clip: true
                                IslaFoto { anchors.fill: parent; visible: index === 0 && ep.fotos.length > 0; fuente: visible ? String(ep.fotos[0]) : ""; radio: ep.u(14); viva: false; funde: 0; lado: 300; oscuro: 0.25 }
                                IslaIcono { anchors.centerIn: parent; nombre: ["", "pelicula", "mas"][index]; visible: index > 0; tam: ep.u(38); color: "#B9B9C0"; grosor: 1.6 } }
                            Raya { y: ep.u(102); width: ep.u([92, 74, 60][index]) } } }
                    Rectangle { readonly property real q: es1.abre; x: ep.mix(ep.u(174), 0, q); y: ep.mix(ep.u(70), 0, q); width: ep.mix(ep.u(132), parent.width, q); height: ep.mix(ep.u(86), parent.height, q); radius: ep.mix(ep.u(14), ep.u(24), q); antialiasing: true
                        color: ep.entre(Qt.rgba(1, 1, 1, 0), ep.isla ? Qt.color("#3F3F45") : Qt.color("#3B4447"), Math.min(1, q * 3)); border { width: Math.max(1.5, ep.u(4)); color: ep.oro } opacity: ep.tr(0.36, 0.42) * (1 - 0.9 * ep.tr(0.94, 1) * 0)
                        IslaIcono { anchors.centerIn: parent; nombre: "pelicula"; tam: ep.mix(ep.u(38), ep.u(74), es1.abre); color: "white"; grosor: 1.4 } }
                }
                Puntero { x: ep.mix(mesa.x0 + ep.u(640), mesa.x0 + ep.u(382), ep.suave(0.04, 0.36)); y: ep.mix(ep.u(296), ep.u(154), ep.suave(0.04, 0.36)); pulsa: Math.max(ep.toque(0.42), ep.toque(0.53)); opacity: 1 - ep.tr(0.66, 0.74) }
            }

            // su menú: arriba, y dentro el guion
            Item { id: es2; visible: ep.escena === "menu"; anchors.fill: parent
                readonly property var menu: ep.d.menu || ["Espacio de trabajo", "Scripts"]
                readonly property real a: ep.sale(0.27, 0.38)                              // se despliega
                readonly property real b: ep.sale(0.5, 0.6)                                // y el de al lado
                readonly property real pone: ep.tr(0.2, 0.25)
                Rectangle { x: mesa.x0 + ep.u(20); y: ep.u(30); width: ep.u(720); height: ep.u(54); radius: ep.u(16); antialiasing: true; color: ep.cosa }
                Row { x: mesa.x0 + ep.u(44); y: ep.u(52); spacing: ep.u(16); Repeater { model: [44, 30, 38, 34, 30]; Raya { required property var modelData; width: ep.u(modelData) } } }
                Rectangle { id: boca; x: mesa.x0 + ep.u(298); y: ep.u(36); width: l1.implicitWidth + ep.u(36); height: ep.u(42); radius: ep.u(12); antialiasing: true; color: ep.entre(Qt.rgba(1, 1, 1, 0), ep.oro, es2.pone)
                    Letra { id: l1; anchors.centerIn: parent; text: es2.menu[0]; color: ep.entre(Qt.color("white"), ep.tinta, es2.pone) } }
                Raya { x: boca.x + boca.width + ep.u(18); y: ep.u(52); width: ep.u(40) }
                Rectangle { id: desplegado; x: boca.x; y: ep.u(92); width: ep.u(196); height: ep.u(172) * es2.a; radius: ep.u(18); antialiasing: true; color: ep.cosa; clip: true; visible: es2.a > 0.01
                    readonly property real en: ep.tr(0.45, 0.49)
                    Raya { x: ep.u(24); y: ep.u(30); width: ep.u(104) } Raya { x: ep.u(24); y: ep.u(134); width: ep.u(82) }
                    Rectangle { x: ep.u(8); y: ep.u(60); width: parent.width - ep.u(16); height: ep.u(46); radius: ep.u(12); antialiasing: true; color: ep.entre(Qt.rgba(1, 1, 1, 0), ep.oro, desplegado.en)
                        Letra { x: ep.u(16); anchors.verticalCenter: parent.verticalCenter; text: es2.menu[1]; color: ep.entre(Qt.color("white"), ep.tinta, desplegado.en) }
                        IslaIcono { anchors { right: parent.right; rightMargin: ep.u(10); verticalCenter: parent.verticalCenter } nombre: "flecha"; tam: ep.u(20); color: ep.entre(Qt.color("white"), ep.tinta, desplegado.en) } } }
                Rectangle { id: vecino; x: desplegado.x + desplegado.width + ep.u(8); y: ep.u(142); width: Math.max(ep.u(210), l3.implicitWidth + ep.u(48)) * es2.b; height: ep.u(122); radius: ep.u(18); antialiasing: true; color: ep.cosa; clip: true; visible: es2.b > 0.01
                    readonly property real en: ep.tr(0.7, 0.74)
                    Rectangle { x: ep.u(8); y: ep.u(10); width: parent.width - ep.u(16); height: ep.u(50); radius: ep.u(12); antialiasing: true; color: ep.entre(Qt.rgba(1, 1, 1, 0), ep.oro, vecino.en)
                        Letra { id: l3; x: ep.u(16); anchors.verticalCenter: parent.verticalCenter; text: ep.paso.t || ""; color: ep.entre(Qt.color("white"), ep.tinta, vecino.en) } }
                    Raya { x: ep.u(24); y: ep.u(84); width: ep.u(112) } }
                Puntero {
                    readonly property real p1: ep.suave(0.03, 0.22)
                    readonly property real p2: ep.suave(0.33, 0.46)
                    readonly property real p3: ep.suave(0.56, 0.71)
                    x: ep.mix(ep.mix(ep.mix(mesa.x0 + ep.u(120), boca.x + boca.width * 0.6, p1), desplegado.x + ep.u(120), p2), vecino.x + ep.u(130), p3)
                    y: ep.mix(ep.mix(ep.mix(ep.u(250), ep.u(56), p1), ep.u(176), p2), ep.u(178), p3); pulsa: Math.max(ep.toque(0.22), ep.toque(0.76)) }
            }

            // las teclas, una tras otra y juntas
            Row { visible: ep.escena === "teclas"; anchors.centerIn: parent; spacing: ep.u(22)
                Repeater { id: rt; model: ep.escena === "teclas" ? ep.paso.teclas || [] : []
                    Row { required property string modelData; required property int index; spacing: ep.u(22)
                        Letra { visible: index > 0; anchors.verticalCenter: parent.verticalCenter; text: "+"; color: "#8E8E95"; font.pixelSize: Math.max(8, ep.u(38)) }
                        Tecla { dice: modelData; alto: 124; baja: ep.suave(0.16 + 0.13 * index, 0.24 + 0.13 * index) * (1 - ep.suave(0.72, 0.82)) } } }
            }

            // se pega la ruta, que ya va copiada, y se abre
            Item { id: es4; visible: ep.escena === "pega"; anchors.fill: parent
                readonly property var teclas: ep.paso.teclas || ["Ctrl", "V"]
                readonly property real escrito: ep.suave(0.3, 0.46)
                readonly property real en: ep.tr(0.76, 0.8)
                Rectangle { x: mesa.x0 + ep.u(110); y: ep.u(40); width: ep.u(540); height: ep.u(250); radius: ep.u(24); antialiasing: true; color: ep.cosa
                    Row { x: ep.u(30); y: ep.u(26); spacing: ep.u(10); Repeater { model: es4.teclas; Tecla { required property string modelData; dice: modelData; alto: 52; cuerpo: ep.isla ? "#46464D" : "#3F494C"; baja: ep.suave(0.12, 0.18) * (1 - ep.suave(0.3, 0.36)) } } }
                    Rectangle { x: ep.u(30); y: ep.u(104); width: ep.u(480); height: ep.u(56); radius: ep.u(15); antialiasing: true; color: ep.isla ? "#17171A" : "#12181A"; border { width: Math.max(1, ep.u(2.4)); color: ep.entre(ep.raya, ep.oro, es4.escrito) }
                        Item { x: ep.u(18); height: parent.height; width: (parent.width - ep.u(36)) * es4.escrito; clip: true
                            Letra { anchors.verticalCenter: parent.verticalCenter; text: "…  ›  PARA EDITAR"; font.weight: Font.Medium } } }
                    Rectangle { x: parent.width - width - ep.u(30); y: ep.u(180); width: l4.implicitWidth + ep.u(56); height: ep.u(48); radius: height / 2; antialiasing: true; color: ep.entre(ep.isla ? Qt.color("#46464D") : Qt.color("#3F494C"), ep.oro, es4.en)
                        Letra { id: l4; anchors.centerIn: parent; text: qsTr("Abrir"); color: ep.entre(Qt.color("white"), ep.tinta, es4.en) } } }
                Puntero { x: ep.mix(mesa.x0 + ep.u(700), mesa.x0 + ep.u(570), ep.suave(0.5, 0.72)); y: ep.mix(ep.u(306), ep.u(244), ep.suave(0.5, 0.72)); pulsa: ep.toque(0.77); opacity: ep.tr(0.46, 0.54) }
            }

            // en Premiere, el video ya importado: doble clic y se abre su línea
            Item { id: es5; visible: ep.escena === "secuencia"; anchors.fill: parent
                Rectangle { x: mesa.x0 + ep.u(24); y: ep.u(48); width: ep.u(212); height: ep.u(234); radius: ep.u(22); antialiasing: true; color: ep.cosa
                    Repeater { model: 3
                        Rectangle { required property int index; readonly property real en: index === 1 ? ep.tr(0.3, 0.36) : 0; x: ep.u(12); y: ep.u(16 + index * 70); width: ep.u(188); height: ep.u(60); radius: ep.u(14); antialiasing: true; color: ep.entre(Qt.rgba(1, 1, 1, 0), ep.oro, en)
                            IslaIcono { x: ep.u(14); anchors.verticalCenter: parent.verticalCenter; nombre: ["carpeta", "pelicula", "pelicula"][index]; tam: ep.u(30); color: ep.entre(Qt.color("#B9B9C0"), ep.tinta, parent.en) }
                            Raya { x: ep.u(58); anchors.verticalCenter: parent.verticalCenter; width: ep.u([70, 104, 84][index]); color: ep.entre(ep.raya, ep.tinta, parent.en) } } } }
                Linea { x: mesa.x0 + ep.u(268); y: ep.u(84); width: ep.u(468); height: ep.u(162); f: ep.suave(0.52, 0.9); va: ep.g > 0.52 ? ep.suave(0.52, 0.9) * 0.995 : -1; visible: ep.g > 0.52 }
                Puntero { x: ep.mix(mesa.x0 + ep.u(420), mesa.x0 + ep.u(158), ep.suave(0.04, 0.3)); y: ep.mix(ep.u(290), ep.u(166), ep.suave(0.04, 0.3)); pulsa: Math.max(ep.toque(0.36), ep.toque(0.46)); opacity: 1 - ep.tr(0.6, 0.68) }
            }

            // se cierra y se vuelve a abrir (el menú se arma al abrir): una sola vez en la vida
            Item { id: es6; visible: ep.escena === "reabre"; anchors.fill: parent
                readonly property real s: ep.g < 0.5 ? 1 - ep.suave(0.36, 0.5) : ep.sale(0.62, 0.84)
                Rectangle { anchors.centerIn: parent; width: ep.u(430); height: ep.u(236); radius: ep.u(24); antialiasing: true; color: ep.cosa; scale: 0.72 + 0.28 * es6.s; opacity: es6.s
                    Raya { x: ep.u(28); y: ep.u(28); width: ep.u(120) }
                    Rectangle { anchors { right: parent.right; rightMargin: ep.u(18) } y: ep.u(14); width: ep.u(44); height: width; radius: ep.u(12); antialiasing: true; color: ep.entre(Qt.rgba(1, 1, 1, 0), ep.oro, ep.g < 0.5 ? ep.tr(0.26, 0.32) : 0)
                        IslaIcono { anchors.centerIn: parent; nombre: "x"; tam: ep.u(24); color: ep.entre(Qt.color("white"), ep.tinta, ep.g < 0.5 ? ep.tr(0.26, 0.32) : 0) } }
                    Linea { x: ep.u(28); y: ep.u(92); width: ep.u(374); height: ep.u(110) } }
                IslaIcono { anchors.centerIn: parent; nombre: "refrescar"; tam: ep.u(84); grosor: 1.6; color: "white"; g: ep.tr(0.46, 0.68); opacity: ep.tr(0.46, 0.5) * (1 - ep.tr(0.64, 0.7)); visible: opacity > 0.01 }
                Puntero { x: ep.mix(mesa.x0 + ep.u(500), mesa.x0 + ep.u(556), ep.suave(0.04, 0.26)); y: ep.mix(ep.u(292), ep.u(80), ep.suave(0.04, 0.26)); pulsa: ep.toque(0.29); opacity: 1 - ep.tr(0.44, 0.5) }
            }
        }

        // ------------------------------------------------------------ los pasos: su número y tres palabras. El que va, encendido
        Row {
            id: fila
            visible: ep.fase === "pasos"
            anchors.horizontalCenter: parent.horizontalCenter
            readonly property real cada: Math.min(ep.u(270), mesa.width / Math.max(1, ep.pasos.length))
            Repeater { model: ep.pasos.length
                Item { id: pa; required property int index
                    readonly property bool va: index === ep.cual
                    width: fila.cada; height: ep.u(104); scale: zp.pressed ? 0.96 : 1; Behavior on scale { NumberAnimation { duration: 120; easing.type: Easing.OutCubic } }
                    // de uno al siguiente
                    Rectangle { visible: pa.index > 0; x: -parent.width / 2 + ep.u(34); y: ep.u(23); width: parent.width - ep.u(68); height: Math.max(1, ep.u(3)); radius: height / 2; color: ep.isla ? "#2E2E33" : Qt.rgba(1, 1, 1, 0.14)
                        Rectangle { height: parent.height; radius: parent.radius; color: ep.oro; width: parent.width * (pa.index <= ep.cual ? 1 : 0); Behavior on width { enabled: ep.vivo && !ep.calma; NumberAnimation { duration: 420; easing.type: Easing.OutCubic } } } }  // revisar_qml: ok
                    Rectangle { anchors.horizontalCenter: parent.horizontalCenter; width: ep.u(48); height: width; radius: width / 2; antialiasing: true; color: pa.va ? ep.oro : zp.containsMouse ? "#3A3A40" : ep.isla ? "#2A2A2E" : "#22292B"; Behavior on color { ColorAnimation { duration: 220 } }
                        Text { anchors.centerIn: parent; text: pa.index + 1; color: pa.va ? ep.tinta : "white"; font { family: ep.familia; pixelSize: Math.max(8, ep.u(25)); weight: Font.Bold } } }
                    Text { y: ep.u(62); width: parent.width - ep.u(12); x: ep.u(6); horizontalAlignment: Text.AlignHCenter; elide: Text.ElideRight; fontSizeMode: Text.HorizontalFit; minimumPixelSize: Math.max(8, ep.u(19))
                        text: (ep.pasos[pa.index] || {}).t || ""; opacity: pa.va ? 1 : 0; visible: opacity > 0.01; Behavior on opacity { NumberAnimation { duration: 220 } } color: pa.va ? "white" : ep.isla ? "#8E8E95" : "#9DAAAE"; Behavior on color { ColorAnimation { duration: 220 } } font { family: ep.familia; pixelSize: Math.max(8, ep.u(ep.pasos.length > 3 ? 23 : 25)); weight: pa.va ? Font.DemiBold : Font.Medium } }
                    MouseArea { id: zp; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: ep.ve(pa.index) }
                    Accessible.role: Accessible.Button; Accessible.name: (index + 1) + ". " + ((ep.pasos[index] || {}).t || ""); Accessible.onPressAction: ep.ve(pa.index)
                }
            }
        }
    }
}
