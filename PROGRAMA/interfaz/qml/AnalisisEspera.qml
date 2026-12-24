// (22-dic, mejora 2617) LA ESPERA: con la carpeta ya soltada, el análisis corre mientras la persona escribe el nombre y elige. A
// la izquierda, lo que acaba de medir, ver u oír: la toma (su película o su cuadro), su hora y lo que encontró; a la derecha, el
// día entero, que se enciende toma por toma. Cuando llega la siguiente, la de antes vuela a su hora. Solo se mueve cuando llega
// algo. Los datos: datos_analisis._Obra._carta y _dia; la pone barra_qml.EsperaQML en la sala del Inicio.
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
    readonly property real carton: 58      // alto de la imagen de la tarjeta
    readonly property real xDia: Math.min(560, lienzo.width * 0.36)
    readonly property color oro: "#E2B04F"
    readonly property color claro: "#C9D2D5"
    function mix(a, b, g) { return a + (b - a) * g }
    function seg(t, a, b) { return Math.max(0, Math.min(1, (t - a) / (b - a))) }
    function io(g) { return g < 0.5 ? 4 * g * g * g : 1 - Math.pow(-2 * g + 2, 3) / 2 }
    onDatosChanged: toma(datos)
    onDatosParteChanged: if (datosParte) { var p = datosParte; datosParte = null; toma(p) }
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
        NumberAnimation on opacity { from: 0; to: 1; duration: tira.quieta ? 1 : 520; easing.type: Easing.OutCubic }

        // la placa, como las fichas de las carpetas
        Rectangle { anchors.fill: parent; anchors.margins: 0.5; radius: 19; color: "#A8101112"; border.width: 1; border.color: "#18FFFFFF" }
        // mientras no hay nada medido, el sitio de la tarjeta y el del día
        Item {
            anchors.fill: parent
            opacity: tira.dia ? 0 : 1
            visible: opacity > 0.01
            Behavior on opacity { enabled: tira.vivo; NumberAnimation { duration: 420 } }
            Rectangle { x: 16; y: (lienzo.height - tira.carton) / 2; width: tira.carton * 4.237; height: tira.carton; radius: 8; color: "#0EFFFFFF" }
            Rectangle { x: tira.xDia + 92; y: (lienzo.height - 44) / 2; width: lienzo.width - x - 24; height: 44; radius: 8; color: "#0BFFFFFF"
                visible: tira.dice === "" }
            // (mejora 2834) lo que hace el análisis en este momento (EsperaQML.decir): nunca una caja vacía y muda
            Text { x: 16 + tira.carton * 4.237 + 26; width: lienzo.width - x - 24; anchors.verticalCenter: parent.verticalCenter
                text: tira.dice; visible: tira.dice !== ""; elide: Text.ElideRight; color: tira.claro
                font.family: tira.familia; font.pixelSize: 19; font.features: { "tnum": 1 } }
        }

        AnalisisDia {
            id: cinta
            dato: tira.dia; vivo: tira.vivo && tira.dia !== null; familia: tira.familia
            readonly property real alta: fin + (moms.length ? 21 : 0)
            readonly property real cabe: Math.min(1, (lienzo.height - 14) / Math.max(1, alta))
            x: tira.xDia; width: (lienzo.width - x - 20) / cabe; height: alta
            y: Math.round((lienzo.height - alta * cabe) / 2) - 2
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
        readonly property real ancho: q ? tira.carton * q.r : 0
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
        NumberAnimation { id: llegada; target: ca; property: "entra"; from: 0; to: 1; duration: 700 }
        SequentialAnimation {
            id: vuelo
            NumberAnimation { target: ca; property: "vuela"; from: 0; to: 1; duration: ca.q && ca.q.i >= 0 ? 640 : 300 }
            ScriptAction { script: if (ca.q && ca.q.i >= 0) cinta.destella(ca.q.i) }
        }
        Item {
            id: cuerpo
            readonly property bool va: ca.q !== null && ca.q.i >= 0          // tiene su hora en el día: ahí se va
            readonly property real llega: 1 - Math.pow(1 - tira.seg(ca.entra, 0.1, 0.85), 3)
            x: 16 - 26 * (1 - llega); y: (lienzo.height - tira.carton) / 2
            width: ca.ancho; height: tira.carton
            opacity: tira.seg(ca.entra, 0.1, 0.5) * (va ? 1 - tira.seg(ca.vuela, 0.8, 1) : 1 - ca.vuela)
            transform: [
                Scale { xScale: cuerpo.va ? tira.mix(1, 0.05, ca.v) : 1; yScale: xScale },
                Translate { x: cuerpo.va ? (ca.meta.x - 16) * ca.v : 0
                            y: cuerpo.va ? (ca.meta.y - cuerpo.y) * ca.v - 16 * Math.sin(Math.PI * ca.v) : 0 }
            ]
            Image { id: imagen; anchors.fill: parent; asynchronous: true; smooth: true; mipmap: true; source: ca.q ? ca.q.url : ""; onStatusChanged: ca.arranca() }

        }
        AnalisisNota {                       // la nota que le puso la IA a ese cuadro, entre él y lo que vio (mejora 2618)
            id: notada
            readonly property bool hay: ca.q !== null && (ca.q.nota || 0) > 0
            visible: hay; x: 16 + ca.ancho + 16; width: 42; anchors.verticalCenter: parent.verticalCenter
            nota: hay ? ca.q.nota : 0; va: tira.seg(ca.entra, 0.4, 1); familia: tira.familia
            opacity: tira.seg(ca.entra, 0.3, 0.6) * (1 - tira.seg(ca.vuela, 0, 0.35))
        }
        Column {
            x: 16 + ca.ancho + (notada.hay ? 72 : 18); width: tira.xDia - x - 10
            anchors.verticalCenter: parent.verticalCenter
            opacity: tira.seg(ca.entra, 0.35, 1) * (1 - tira.seg(ca.vuela, 0, 0.35))
            Text { width: parent.width; elide: Text.ElideRight; text: ca.q ? ca.q.hora : ""; color: "#F4F5F5"; font.family: tira.familia
                font.pixelSize: 22; font.weight: Font.DemiBold; font.features: { "tnum": 1 } }
            Text { width: parent.width; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight; text: ca.q ? ca.q.dice : ""
                color: ca.q && ca.q.tono ? ca.q.tono : tira.claro; font.family: tira.familia; font.pixelSize: 15; font.features: { "tnum": 1 } }
        }
    }
}
