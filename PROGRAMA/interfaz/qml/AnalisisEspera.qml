// (22-dic, mejora 2617) LA ESPERA: con la carpeta ya soltada, el análisis corre mientras la persona escribe el nombre y elige. A
// la izquierda, lo que acaba de medir, ver u oír en una toma (su película, su cuadro o una cara); a la derecha, el día entero, que
// se enciende toma por toma. Cuando llega la siguiente, la de antes vuela a su hora. Solo se mueve cuando llega algo. Los datos:
// datos_analisis._Obra._carta y _dia; la pone barra_qml.EsperaQML en la sala del Inicio.
// (24-dic, la persona: «menos texto es mejor, en vez de texto motion graphics») Sin frases ni horas: cuánto sirve la toma, en su aro con
// la palomita; quién celebra, con su tiara y el aro de cuánto sale; lo que se oye o lo que pasa, en sus dibujos; la nota, en el suyo.
import QtQuick
import QtQuick.Effects

Item {
    id: tira
    property var datos: ({})
    property var datosParte: null          // solo las claves que cambian (barra_qml.Buzon, parte=True)
    property string familia: "Segoe UI"
    property real escala: 0.738            // piezas.ESCALA; las medidas de aquí, las de una ventana de 960 puntos de alto
    property bool aVista: false
    property string dice: ""               // (23-dic, mejora 2834) qué hace el análisis mientras no hay nada medido
    readonly property bool quieta: typeof quieto !== "undefined" && quieto
    readonly property bool vivo: aVista && !quieta
    readonly property real ke: escala / 0.738
    property var dia: null
    property var carta: null
    property bool turnoA: false
    property int visto: 0
    readonly property var va: turnoA ? cartaA : cartaB
    readonly property real carton: 74      // alto de la imagen de la tarjeta
    readonly property real pelicula: carton * 1100 / 284      // lo que ocupa una película (datos_analisis._Obra.ANCHO, ALTO)
    readonly property real xDia: 16 + pelicula + 130
    readonly property color oro: "#E2B04F"
    function mix(a, b, g) { return a + (b - a) * g }
    function seg(t, a, b) { return Math.max(0, Math.min(1, (t - a) / (b - a))) }
    function io(g) { return g < 0.5 ? 4 * g * g * g : 1 - Math.pow(-2 * g + 2, 3) / 2 }
    function ob(g) { var u = g - 1; return 1 + 2.7 * u * u * u + 1.7 * u * u }
    onDatosChanged: toma(datos)
    onDatosParteChanged: if (datosParte) { var p = datosParte; datosParte = null; toma(p) }
    function entrar(espera) {
        if (quieta) return
        asoma.stop(); lienzo.opacity = 0; aguarda.duration = espera; asomaN.duration = 240; asoma.restart()
    }
    function toma(p) {
        if (!p) return
        if (p.dia !== undefined && p.dia !== dia) dia = p.dia
        if (p.carta !== undefined && p.carta !== null && p.carta.id !== visto) {
            visto = p.carta.id; carta = p.carta
            va.irse()
            turnoA = !turnoA
            va.poner(p.carta)
        }
    }

    Item {
        id: lienzo
        width: tira.width / tira.ke; height: tira.height / tira.ke
        scale: tira.ke; transformOrigin: Item.TopLeft
        opacity: 0
        SequentialAnimation { id: asoma; running: true       // (24-dic, mejora 2930) y otra vez, corta, al volver al Inicio
            PauseAnimation { id: aguarda; duration: 0 }
            NumberAnimation { id: asomaN; target: lienzo; property: "opacity"; from: 0; to: 1; duration: tira.quieta ? 1 : 520; easing.type: Easing.OutCubic } }

        // la placa, como las fichas de las carpetas
        Rectangle { anchors.fill: parent; anchors.margins: 0.5; radius: 19; color: "#A8101112"; border.width: 1; border.color: "#18FFFFFF" }
        // mientras no hay nada medido, el sitio de la tarjeta y el del día
        Item {
            id: hueco
            anchors.fill: parent
            opacity: tira.dia ? 0 : 1
            visible: opacity > 0.01
            Behavior on opacity { enabled: tira.vivo; NumberAnimation { duration: 420 } }
            // (24-dic, mejora 2934, VISTO: dos bloques grises muertos hasta la primera toma medida) tres cuadros que respiran uno
            // tras otro, como la película que va a llegar ahí. Nada cruza la tira; solo se mueve mientras no hay nada que enseñar
            property real aire: 0
            readonly property bool respira: typeof pulido !== "undefined" && !!pulido.m2934
            NumberAnimation on aire { running: hueco.respira && tira.vivo && !tira.dia; from: 0; to: 1; duration: 2100; loops: Animation.Infinite }
            Rectangle { visible: !hueco.respira; x: 16; y: (lienzo.height - tira.carton) / 2; width: tira.pelicula; height: tira.carton; radius: 8; color: "#0EFFFFFF" }
            Repeater {
                model: hueco.respira ? 3 : 0
                Rectangle {
                    readonly property real ola: 0.5 - 0.5 * Math.cos(2 * Math.PI * (hueco.aire - index * 0.16))
                    width: (tira.pelicula - 12) / 3; height: tira.carton; x: 16 + index * (width + 6); y: (lienzo.height - height) / 2; radius: 9
                    color: Qt.rgba(1, 1, 1, tira.vivo ? 0.035 + 0.075 * ola : 0.055)
                }
            }
            // (mejora 2834) lo que hace el análisis en este momento (EsperaQML.decir), en un aro: cuánto lleva o, si no se sabe, girando
            Aro {
                readonly property var van: /(\d+) de (\d+)/.exec(tira.dice)
                x: tira.xDia + 8; anchors.verticalCenter: parent.verticalCenter; width: 58; height: 58; vivo: tira.vivo && !tira.dia; visible: tira.dice !== ""
                estado: "va"; f: van ? Number(van[1]) / Math.max(1, Number(van[2])) : -1
                icono: /o[ií]do|escuch|sonido|ruido/i.test(tira.dice) ? "oido" : /persona|cara/i.test(tira.dice) ? "personas" : /\bIA\b/.test(tira.dice) ? "ojo" : "pelicula"
                Pista { texto: tira.dice }
            }
            Rectangle { x: tira.xDia + (tira.dice !== "" ? 92 : 8); y: (lienzo.height - 44) / 2; width: lienzo.width - x - 24; height: 44; radius: 9; color: "#0BFFFFFF" }
        }

        AnalisisDia {
            id: cinta
            dato: tira.dia; vivo: tira.vivo && tira.dia !== null; familia: tira.familia
            readonly property real alta: fin + (moms.length ? 14 : 0)
            readonly property real cabe: Math.min(1.25, (lienzo.height - 26) / Math.max(1, alta))
            x: tira.xDia; width: (lienzo.width - x - 20) / cabe; height: alta
            y: Math.round((lienzo.height - alta * cabe) / 2)
            scale: cabe; transformOrigin: Item.TopLeft
            Behavior on y { enabled: cinta.vivo; NumberAnimation { duration: 420; easing.type: Easing.InOutCubic } }
            activa: tira.carta ? tira.carta.i : -1
            marcas: tira.carta && tira.carta.marcas ? tira.carta.marcas : []
            opacity: tira.dia ? 1 : 0
            Behavior on opacity { enabled: tira.vivo; NumberAnimation { duration: 620; easing.type: Easing.OutCubic } }
        }
        Carta { id: cartaA }
        Carta { id: cartaB }
    }

    component Carta: Item {
        id: ca
        property var q: null
        property bool lista: false
        property real entra: 0
        property real vuela: 0
        readonly property bool cara: q !== null && q.corona !== undefined      // quien celebra: su retrato, en su aro
        readonly property bool dos: cara && !!q.url2
        readonly property real ancho: !q ? 0 : cara ? (dos ? 2 * tira.carton + 18 : tira.carton + 8) : tira.carton * q.r
        readonly property real v: tira.io(vuela)
        readonly property point meta: q && q.i >= 0 ? cinta.mapToItem(lienzo, cinta.centro(q.i).x, cinta.centro(q.i).y) : Qt.point(0, 0)
        anchors.fill: parent
        visible: q !== null && vuela < 1
        function poner(n) {
            vuelo.stop(); llegada.stop()
            q = n; vuela = 0
            if (tira.vivo) { entra = 0; lista = true; arranca() } else { entra = 1; lista = false }
        }
        function arranca() {                 // la imagen se carga aparte: la tarjeta nunca entra vacía
            if (!lista || imagen.status === Image.Loading) return
            lista = false
            llegada.restart()
        }
        function irse() {
            if (q === null) return
            llegada.stop(); lista = false
            if (tira.vivo) vuelo.restart(); else vuela = 1
        }
        NumberAnimation { id: llegada; target: ca; property: "entra"; from: 0; to: 1; duration: 1100 }
        SequentialAnimation {
            id: vuelo
            NumberAnimation { target: ca; property: "vuela"; from: 0; to: 1; duration: ca.q && ca.q.i >= 0 ? 640 : 300 }
            ScriptAction { script: if (ca.q && ca.q.i >= 0) cinta.destella(ca.q.i) }
        }
        Item {
            id: cuerpo
            readonly property bool va: ca.q !== null && ca.q.i >= 0          // tiene su hora en el día: ahí se va
            readonly property real llega: 1 - Math.pow(1 - tira.seg(ca.entra, 0.06, 0.55), 3)
            x: 16 - 26 * (1 - llega); y: (lienzo.height - tira.carton) / 2
            width: ca.ancho; height: tira.carton
            opacity: tira.seg(ca.entra, 0.06, 0.32) * (va ? 1 - tira.seg(ca.vuela, 0.8, 1) : 1 - ca.vuela)
            transform: [
                Scale { xScale: cuerpo.va ? tira.mix(1, 0.05, ca.v) : 1; yScale: xScale },
                Translate { x: cuerpo.va ? (ca.meta.x - 16) * ca.v : 0
                            y: cuerpo.va ? (ca.meta.y - cuerpo.y) * ca.v - 16 * Math.sin(Math.PI * ca.v) : 0 }
            ]
            Image { id: imagen; x: ca.cara ? 7 : 0; y: x; width: ca.cara ? tira.carton - 14 : parent.width; height: parent.height - 2 * y
                asynchronous: !ca.cara; smooth: true; mipmap: true; source: ca.q ? ca.q.url : ""; onStatusChanged: ca.arranca() }      // (las caras, de memoria)
            Image { x: tira.carton + 25; y: 7; width: tira.carton - 14; height: width; visible: ca.dos; smooth: true; mipmap: true; source: ca.dos ? ca.q.url2 : "" }
            Repeater {                      // en cuántas tomas sale
                model: ca.dos ? 2 : ca.cara ? 1 : 0
                Item {
                    required property int index
                    x: index * (tira.carton + 18); width: tira.carton; height: tira.carton
                    Arco { anchors.fill: parent; grosor: 4; color: "white"; opacity: 0.16; barrido: 360 }
                    Arco { anchors.fill: parent; grosor: 4; color: tira.oro; barrido: 360 * tira.seg(ca.entra, 0.3, 1) * (ca.q ? (index ? ca.q.f2 : ca.q.f) : 0) }
                }
            }
        }
        // ---- lo que se supo de ella
        Row {
            x: 16 + ca.ancho + 22; anchors.verticalCenter: parent.verticalCenter; spacing: 14
            opacity: 1 - tira.seg(ca.vuela, 0, 0.35)
            Item {                          // cuánto sirve: su aro, con la palomita (o la cruz)
                visible: ca.q !== null && !ca.cara && ca.q.f !== undefined; width: 54; height: 54; scale: Math.max(0, tira.ob(tira.seg(ca.entra, 0.36, 0.66)))
                readonly property bool bien: ca.q !== null && ca.q.bien === true
                Arco { anchors.fill: parent; grosor: 5; color: "white"; opacity: 0.16; barrido: 360 }
                Arco { anchors.fill: parent; grosor: 5; color: parent.bien ? "#5CD69A" : "#E5534B"; barrido: 360 * tira.seg(ca.entra, 0.42, 1) * (parent.bien && ca.q ? ca.q.f : 1) }
                Image { anchors.centerIn: parent; width: 26; height: 26; source: "image://icono/" + (parent.bien ? "palomita/5CD69A" : "x/E5534B") + "/16"; sourceSize: Qt.size(52, 52); smooth: true }
            }
            AnalisisNota {                  // la nota que le puso la IA a ese cuadro (mejora 2618)
                readonly property bool hay: ca.q !== null && (ca.q.nota || 0) > 0
                visible: hay; width: 56; nota: hay ? ca.q.nota : 0; va: tira.seg(ca.entra, 0.36, 1); familia: tira.familia
            }
            Image { visible: ca.cara && ca.q.corona !== ""; width: 44; height: 44; anchors.verticalCenter: parent.verticalCenter; scale: Math.max(0, tira.ob(tira.seg(ca.entra, 0.5, 0.85)))
                source: visible ? "image://icono/" + ca.q.corona + "/E2B04F/26" : ""; sourceSize: Qt.size(88, 88); smooth: true; mipmap: true }
            Repeater {                      // lo que se oye, lo que pasa
                model: ca.q && ca.q.iconos ? ca.q.iconos.length : 0
                Image {
                    required property int index
                    readonly property var ic: ca.q && ca.q.iconos && ca.q.iconos[index] ? ca.q.iconos[index] : ["brillo", "#E2B04F"]
                    width: 38; height: 38; anchors.verticalCenter: parent.verticalCenter; scale: Math.max(0, tira.ob(tira.seg(ca.entra, 0.36 + 0.14 * index, 0.66 + 0.14 * index)))
                    source: "image://icono/" + ic[0] + "/" + String(ic[1]).slice(1).toUpperCase() + "/23"; sourceSize: Qt.size(76, 76); smooth: true
                }
            }
        }
        Pista { texto: ca.q ? ca.q.pista || "" : "" }
    }
}