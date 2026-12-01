// (1.7, parte 4) Pagina Tráilers: «Elige el estilo». (1.7.9, la persona eligio la propuesta B) La musica en PORTADAS
// en carrusel: la del centro es la elegida (clic en una de los lados, arrastrar o la rueda del raton), con su ▶ para
// oirla; un disco gira despacio solo en la elegida. La intro, en pastillas con sus 8 fotos latiendo a su ritmo.
// (1.9.29) Ahora «Portada grande con filas» (propuesta 10): ver el comentario de `foco`.
// Python (PaginaQML) pone d = {estilos, estilo, intros, intro, speed_ramp} y hace accion("estilo"|"oir"|"intro"|
// "ver_intro", i) o accion("speed_ramp", si).
import QtQuick

Item {
    id: raiz
    // (1.8.4, auditoria) la pagina se ve (barra_qml.PaginaQML.sincronizar): sin esto sus animaciones infinitas
    // seguian con la pestaña escondida
    property bool activa: true
    property real escala: 0.6
    property string familia: "Segoe UI"
    property var d: ({})
    signal accion(string nombre, var valor)
    signal soltado(var urls)
    // las listas solo se renuevan si cambian (si no, el Repeater rehace las tarjetas y repite su entrada)
    property var estilosL: []
    property var introsL: []
    property var propiasL: []
    property var largasL: []
    onDChanged: {
        if (JSON.stringify(d.propias || []) !== JSON.stringify(propiasL)) propiasL = d.propias || []
        if (JSON.stringify(d.largas || []) !== JSON.stringify(largasL)) largasL = d.largas || []
        if (JSON.stringify(d.estilos || []) !== JSON.stringify(estilosL)) estilosL = d.estilos || []
        if (JSON.stringify(d.intros || []) !== JSON.stringify(introsL)) introsL = d.intros || []
    }
    function px(v) { return Math.round(v * escala) }
    // (1.8.4) con movimiento reducido entra solo fundiendose (sin deslizar); «entro» avisa a las piezas que
    // escalonan su entrada (antes se animaban al crearse la pagina, escondida, y nunca se veia)
    signal entro()
    function entrar(dx) { var q = typeof quieto !== "undefined" && quieto
        opacity = 0; baja.x = q ? 0 : (dx || 0) * px(60); baja.y = (q || dx) ? 0 : px(14); entra.restart(); entro() }   // (1.7.8) dx: +1 entra desde la derecha (pestaña de mas adelante), -1 desde la izquierda
    transform: Translate { id: baja }
    ParallelAnimation { id: entra
        NumberAnimation { target: raiz; property: "opacity"; to: 1; duration: 200; easing.type: Easing.OutCubic }
        NumberAnimation { target: baja; property: "y"; to: 0; duration: 280; easing.type: Easing.OutQuint }
        NumberAnimation { target: baja; property: "x"; to: 0; duration: 300; easing.type: Easing.OutQuint } }

    implicitHeight: col.implicitHeight + px(60)

    // icono, descripcion y los dos colores de la portada de cada estilo
    readonly property var info: ({
        "auto": ["brillo", "El que le va al tipo de evento", "#2BD08C", "#0B4A3B"],
        "cine latino": ["pelicula", "Épica y cálida, de película", "#E2B04F", "#6B3410"],
        "juvenil": ["fiesta", "Ritmo y energía para bailar", "#D4537E", "#3C3489"],
        "clásico": ["nota", "Cuerdas y piano, elegante", "#85B7EB", "#173C6E"],
        "emotivo": ["corazon", "Suave, para emocionar", "#F0997B", "#7A2E16"],
        "plantilla": ["claqueta", "Las canciones de la plantilla", "#8C8A82", "#2E2E2C"]
    })
    readonly property var ritmos: ({ "rampa": [5, 5, 5, 5, 5, 5, 5, 5], "acelera": [9, 7, 6, 5, 4, 4, 3, 2],
                                     "frena": [2, 3, 4, 4, 5, 6, 7, 9], "latido": [7, 3, 7, 3, 7, 3, 7, 3],
                                     "zoom": [7, 6, 5, 5, 5, 4, 4, 4], "destello": [7, 6, 5, 5, 5, 4, 4, 4],
                                     "b/n a color": [9, 7, 6, 5, 4, 4, 3, 2] })
    readonly property var textosIntro: ({ "rampa": "Cada 5 cuadros", "acelera": "De lenta a rápida",
                                          "frena": "Ráfaga que se frena", "latido": "De dos en dos",
                                          "zoom": "Zoom continuo", "destello": "Destello dorado",
                                          "b/n a color": "El video entra a color" })

    // (1.9.29, 1-dic, la persona eligio la propuesta 10 de 10 «Portada grande con filas») Arriba, la plantilla en
    // una PORTADA 16:9 grande (la que se mira: su nombre, para que es, «En uso»/«Usar esta plantilla» y «Ver ejemplo»)
    // con una tira de miniaturas para mirar las otras (1, 2, las tuyas, las largas) y subir; abajo, una fila de
    // pastillas para la musica y otra para la intro, con el speed ramp a la derecha.
    // foco: «p1» | «p2» | «t:<nombre>» (tus plantillas de 1 a 3 min) | «l:<nombre>» (las de 15 a 30 min)
    property string foco: ""
    readonly property string focoVivo: foco !== "" && dato(foco).hay !== undefined ? foco : "p" + (d.plantilla || 1)
    function buscar(lista, nombre) { for (var i = 0; i < lista.length; i++) if (lista[i].nombre === nombre) return lista[i]; return null }
    // lo que dice la portada de cada cosa que se puede mirar
    function dato(k) {
        var v = d.vistas || {}
        if (k === "p1") return { titulo: "Plantilla 1", hay: true, usada: (d.plantilla || 1) === 1, portada: (v["1"] || {}).portada || "",
            video: !!(v["1"] || {}).video, detalle: "La de siempre: 1, 3, 15 y 30 min, con sus capítulos, sus frases y la foto final." }
        if (k === "p2") return { titulo: "Plantilla 2", hay: !!d.plantilla2, usada: d.plantilla === 2, portada: (v["2"] || {}).portada || "",
            video: !!(v["2"] || {}).video, detalle: d.plantilla2 ? "Como «Denis e Iris»: 2:55 de cine, con su música y sus fundidos."
                                                                  : "Falta importar el video de referencia." }
        var t = k.indexOf("t:") === 0 ? buscar(propiasL, k.slice(2)) : (k.indexOf("l:") === 0 ? buscar(largasL, k.slice(2)) : null)
        if (!t) return {}
        return { titulo: t.titulo || t.nombre, hay: true, usada: !!t.marcada, portada: t.portada || "", video: true,
                 detalle: (k[0] === "t" ? "Tu plantilla de tráiler · " : "Tu plantilla larga · ") + (t.detalle || "") }
    }
    function usar(k) {
        if (k === "p1" || k === "p2") { var n = parseInt(k[1]); if (dato(k).hay && (d.plantilla || 1) !== n) accion("plantilla", n) }
        else if (k.indexOf("t:") === 0) accion("plantilla_propia", k.slice(2))
        else if (k.indexOf("l:") === 0) accion("plantilla_larga", k.slice(2))
    }
    function ver(k) {
        if (k === "p1" || k === "p2") accion("ver_plantilla", parseInt(k[1]))
        else accion("ver_propia", k.slice(2))
    }
    readonly property var miniaturas: {
        var r = ["p1", "p2"]
        for (var i = 0; i < propiasL.length; i++) r.push("t:" + propiasL[i].nombre)
        for (var j = 0; j < largasL.length; j++) r.push("l:" + largasL[j].nombre)
        return r
    }

    Column {
        id: col
        width: Math.min(parent.width - px(120), px(1700))
        anchors.horizontalCenter: parent.horizontalCenter
        y: px(30)
        spacing: px(14)

        // ---------------------------------------------------------------- la portada grande
        Rectangle {
            id: portada
            width: col.width; height: Math.round(col.width * 0.35)
            radius: px(40); clip: true; color: "#0B1417"
            border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.10)
            readonly property var actual: raiz.dato(raiz.focoVivo)
            // al cambiar lo que se mira, la foto y los textos entran de nuevo (fundido y un poco de desliz)
            property string _mirada: raiz.focoVivo
            on_MiradaChanged: entrada.restart()
            ParallelAnimation { id: entrada
                NumberAnimation { target: fondoP; property: "opacity"; from: 0.25; to: 1; duration: 380; easing.type: Easing.OutCubic }
                NumberAnimation { target: textosP; property: "opacity"; from: 0; to: 1; duration: 300; easing.type: Easing.OutCubic }
                NumberAnimation { target: deslizP; property: "x"; from: -px(24); to: 0; duration: 380; easing.type: Easing.OutQuint } }
            Image { id: fondoP; anchors.fill: parent; source: portada.actual.portada || ""; asynchronous: true
                fillMode: Image.PreserveAspectCrop; sourceSize.width: 1920 }
            Image { anchors.right: parent.right; anchors.rightMargin: px(120); anchors.verticalCenter: parent.verticalCenter
                visible: !portada.actual.portada; width: px(220); height: width; opacity: 0.25
                source: "image://icono/claqueta/E2B04F/" + width; sourceSize: Qt.size(width * 4, height * 4) }
            Rectangle { anchors.fill: parent
                gradient: Gradient { orientation: Gradient.Horizontal
                    GradientStop { position: 0.0; color: Qt.rgba(4 / 255, 9 / 255, 10 / 255, 0.94) }
                    GradientStop { position: 0.40; color: Qt.rgba(4 / 255, 9 / 255, 10 / 255, 0.62) }
                    GradientStop { position: 0.72; color: Qt.rgba(4 / 255, 9 / 255, 10 / 255, 0) } } }
            Column {
                id: textosP
                x: px(64); y: px(58); width: parent.width * 0.46
                spacing: px(10)
                transform: Translate { id: deslizP }
                Seccion { texto: "Plantilla del tráiler"; icono: "claqueta" }
                Text { width: parent.width; text: portada.actual.titulo || ""; color: "white"; elide: Text.ElideRight
                    font.family: raiz.familia; font.pixelSize: px(96); font.weight: Font.Bold }
                Text { width: parent.width; text: portada.actual.detalle || ""; color: "#D5DDE0"; wrapMode: Text.WordWrap
                    maximumLineCount: 2; elide: Text.ElideRight; font.family: raiz.familia; font.pixelSize: px(30) }
                Item { width: 1; height: px(14) }
                Row {
                    spacing: px(18)
                    Boton { escala: raiz.escala; familia: raiz.familia; activo: !!portada.actual.hay
                        principal: !!portada.actual.usada
                        icono: portada.actual.usada ? "palomita" : "check"
                        texto: portada.actual.usada ? "En uso" : "Usar esta plantilla"
                        onClic: raiz.usar(raiz.focoVivo) }
                    Boton { escala: raiz.escala; familia: raiz.familia; visible: !!portada.actual.video
                        icono: "play"; texto: "Ver ejemplo"; onClic: raiz.ver(raiz.focoVivo) }
                }
            }
            // abajo a la derecha: las miniaturas para mirar las demas y subir las tuyas
            Rectangle {
                id: tira
                anchors.right: parent.right; anchors.bottom: parent.bottom
                anchors.rightMargin: px(36); anchors.bottomMargin: px(32)
                width: Math.min(filaMini.implicitWidth + px(36), parent.width * 0.62); height: filaMini.implicitHeight + px(32)
                radius: px(28); color: Qt.rgba(4 / 255, 9 / 255, 10 / 255, 0.62)
                border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.08)
                Flickable {
                    anchors.fill: parent; anchors.margins: px(16)
                    contentWidth: filaMini.implicitWidth; clip: true
                    flickableDirection: Flickable.HorizontalFlick; interactive: contentWidth > width
                    Row {
                        id: filaMini
                        spacing: px(18)
                        Repeater {
                            model: raiz.miniaturas
                            Mini { clave: modelData }
                        }
                        Subir { texto: "Tráiler\n1 a 3 min"; onClic: raiz.accion("agregar_plantilla", 0) }
                        Subir { texto: "Largo\n15 a 30 min"; onClic: raiz.accion("agregar_larga", 0) }
                    }
                }
            }
        }

        // ---------------------------------------------------------------- la musica, en pastillas
        Item {
            width: col.width; height: px(74)
            Seccion { anchors.verticalCenter: parent.verticalCenter; texto: "Música"; icono: "nota" }
            Row {
                anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; spacing: px(14)
                Text { anchors.verticalCenter: parent.verticalCenter; color: "#9DB0B6"; text: "Escuchar sus canciones"
                    font.family: raiz.familia; font.pixelSize: px(26) }
                Redondo { anchors.verticalCenter: parent.verticalCenter; onClic: raiz.accion("oir", Math.max(0, raiz.d.estilo || 0)) }
            }
        }
        Flow {
            width: col.width; spacing: px(16)
            Repeater {
                model: raiz.estilosL
                Pastilla {
                    readonly property var info: raiz.info[modelData.toLowerCase()] || ["nota", "", "#2BD08C", "#0B4A3B"]
                    elegida: raiz.d.estilo === index
                    texto: modelData
                    pista: info[1]
                    retraso: index * 30
                    onElegir: raiz.accion("estilo", index)
                    onDoble: raiz.accion("oir", index)
                    // la tapa: el degradado y el icono del estilo
                    Rectangle {
                        parent: contenido
                        width: px(54); height: width; radius: width / 2
                        gradient: Gradient { GradientStop { position: 0; color: info[2] } GradientStop { position: 1; color: info[3] } }
                        Image { anchors.centerIn: parent; width: px(28); height: width
                            source: "image://icono/" + info[0] + "/FFFFFF/" + width; sourceSize: Qt.size(width * 4, height * 4) }
                    }
                }
            }
        }

        // ---------------------------------------------------------------- la intro, en pastillas, y el speed ramp
        Item {
            width: col.width; height: px(84)
            Seccion { anchors.verticalCenter: parent.verticalCenter; texto: "Intro"; icono: "brillo" }
            // (1.9.1, la persona: «agrega la opción en Tráiler de speed ramp») a la derecha del rotulo
            Row {
                anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                spacing: px(16)
                Image { anchors.verticalCenter: parent.verticalCenter; width: px(32); height: width
                    source: "image://icono/rayo/E2B04F/" + width; sourceSize: Qt.size(width * 4, height * 4) }
                Column {
                    anchors.verticalCenter: parent.verticalCenter
                    Text { text: "Speed ramp"; color: "white"; font.family: raiz.familia; font.pixelSize: px(28); font.weight: Font.DemiBold }
                    Text { text: "Rápido y cámara lenta en tomas de acción"; color: "#9DB0B6"; font.family: raiz.familia; font.pixelSize: px(21) }
                }
                Interruptor { anchors.verticalCenter: parent.verticalCenter; escala: raiz.escala; si: !!raiz.d.speed_ramp
                    onCambiado: (si) => raiz.accion("speed_ramp", si) }
            }
        }
        Flow {
            width: col.width; spacing: px(16)
            Repeater {
                model: raiz.introsL
                Pastilla {
                    id: pi
                    readonly property string clave: modelData.toLowerCase()
                    readonly property var ritmo: raiz.ritmos[clave] || [5, 5, 5, 5, 5, 5, 5, 5]
                    elegida: raiz.d.intro === index
                    texto: modelData
                    pista: raiz.textosIntro[clave] || ""
                    retraso: index * 30
                    conVer: true
                    onElegir: raiz.accion("intro", index)
                    onDoble: raiz.accion("ver_intro", index)
                    onVer: raiz.accion("ver_intro", index)
                    // las 8 fotos de la intro como barritas a su ritmo; la que «suena» se ilumina (en la elegida o al pasar)
                    Row {
                        id: barrasI
                        parent: contenido
                        spacing: px(2)
                        property int foco: 0
                        Repeater {
                            model: 8
                            Rectangle {
                                width: Math.max(px(3), px(44) * (pi.ritmo[index] || 5) / 40); height: px(24); radius: px(3)
                                anchors.verticalCenter: parent.verticalCenter
                                color: index === barrasI.foco && (pi.elegida || pi.encima) ? (pi.elegida ? "#3BEE9F" : "#E2B04F")
                                       : (pi.elegida ? Qt.rgba(59 / 255, 238 / 255, 159 / 255, 0.45) : Qt.rgba(1, 1, 1, 0.22))
                            }
                        }
                        Timer {
                            running: raiz.activa && pi.visible && (pi.elegida || pi.encima)
                            repeat: true
                            interval: Math.max(60, (pi.ritmo[barrasI.foco] || 5) * 1000 / 24 * 2)
                            onTriggered: barrasI.foco = (barrasI.foco + 1) % 8
                        }
                    }
                }
            }
        }
        Item { width: 1; height: px(10) }
    }

    // (26-nov) soltar un video en la pagina = subirlo como plantilla de tráiler
    DropArea {
        anchors.fill: parent
        onDropped: (drop) => { if (drop.hasUrls) { raiz.soltado(drop.urls); drop.accept() } }
    }

    component Seccion: Row {
        property string texto: ""
        property string icono: ""
        spacing: px(18)
        // (1.7.8, auditoria) rotulo de seccion: mas chico que los titulos, en versalitas doradas
        Image { anchors.verticalCenter: parent.verticalCenter; width: px(34); height: width
            source: "image://icono/" + parent.icono + "/E2B04F/" + width; sourceSize: Qt.size(width * 4, height * 4) }
        Text { anchors.verticalCenter: parent.verticalCenter; text: parent.texto; color: "#E2B04F"
            font.family: raiz.familia; font.pixelSize: px(30); font.weight: Font.DemiBold
            font.capitalization: Font.AllUppercase; font.letterSpacing: px(4) }
    }

    // ------------------------------------------------------------------ (1.9.29) una miniatura de la tira
    component Mini: Item {
        id: m
        property string clave: ""
        readonly property var dat: raiz.dato(clave)
        readonly property bool mirada: raiz.focoVivo === clave
        width: px(200); height: px(112) + px(34)
        opacity: dat.hay ? 1 : 0.45
        Rectangle {
            id: marcoM
            width: parent.width; height: px(112); radius: px(16); color: "#101418"; clip: true
            border.width: m.dat.usada ? px(4) : (m.mirada ? px(3) : 1)
            border.color: m.dat.usada ? "#3BEE9F" : (m.mirada ? "white" : Qt.rgba(1, 1, 1, 0.20))
            Behavior on border.color { ColorAnimation { duration: 200 } }
            Image { anchors.fill: parent; anchors.margins: parent.border.width; source: m.dat.portada || ""; asynchronous: true
                fillMode: Image.PreserveAspectCrop; sourceSize.width: 400 }
            Image { anchors.centerIn: parent; visible: !m.dat.portada; width: px(44); height: width
                source: "image://icono/claqueta/9DB0B6/" + width; sourceSize: Qt.size(width * 4, height * 4) }
            scale: zonaMi.pressed ? 0.95 : (zonaMi.containsMouse && !m.mirada ? 1.04 : 1)
            Behavior on scale { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
        }
        Text { y: px(118); width: parent.width; text: m.dat.titulo || ""; elide: Text.ElideRight
            color: m.dat.usada ? "#3BEE9F" : (m.mirada ? "white" : "#C9D6DA")
            font.family: raiz.familia; font.pixelSize: px(22); font.weight: m.mirada ? Font.DemiBold : Font.Normal }
        MouseArea { id: zonaMi; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
            onClicked: raiz.foco = m.clave
            onDoubleClicked: raiz.ver(m.clave) }
    }

    // ------------------------------------------------------------------ (1.9.29) subir una plantilla (en la tira)
    component Subir: Item {
        id: sb
        property string texto: ""
        signal clic()
        width: px(150); height: px(112)
        Rectangle {
            anchors.fill: parent; radius: px(16)
            color: zonaSb.containsMouse ? Qt.rgba(1, 1, 1, 0.10) : Qt.rgba(1, 1, 1, 0.03)
            Behavior on color { ColorAnimation { duration: 160 } }
            border.width: px(2); border.color: Qt.rgba(1, 1, 1, zonaSb.containsMouse ? 0.45 : 0.25)
            scale: zonaSb.pressed ? 0.95 : 1
            Behavior on scale { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }
            Column { anchors.centerIn: parent; spacing: px(4)
                Text { anchors.horizontalCenter: parent.horizontalCenter; text: "+"; color: "#E2B04F"
                    font.family: raiz.familia; font.pixelSize: px(40); font.weight: Font.Light }
                Text { anchors.horizontalCenter: parent.horizontalCenter; text: sb.texto; color: "#C9D6DA"
                    horizontalAlignment: Text.AlignHCenter; font.family: raiz.familia; font.pixelSize: px(19) } }
        }
        MouseArea { id: zonaSb; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: sb.clic() }
    }

    // ------------------------------------------------------------------ (1.9.29) el ▶ redondo de vidrio verde
    component Redondo: Rectangle {
        id: rd
        signal clic()
        width: px(64); height: width; radius: width / 2; color: "transparent"
        Vidrio { anchors.fill: parent; radio: parent.radius; tinte: "#22C47E"; tinteA: 0.85; brillo: "#22C47E"; brilloA: 0.55; filo: 1.0; encima: zonaRd.containsMouse; apretado: zonaRd.pressed }
        scale: zonaRd.pressed ? 0.9 : (zonaRd.containsMouse ? 1.06 : 1)
        Behavior on scale { NumberAnimation { duration: zonaRd.pressed ? 90 : 260; easing.type: Easing.OutBack; easing.overshoot: 2.0 } }
        Image { anchors.centerIn: parent; anchors.horizontalCenterOffset: px(2); width: px(28); height: width
            source: "image://icono/play/04150D/" + width; sourceSize: Qt.size(width * 4, height * 4) }
        MouseArea { id: zonaRd; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: rd.clic() }
    }

    // ------------------------------------------------------------------ (1.9.29) una pastilla de musica o de intro
    // `contenido` recibe lo de adelante (la tapa del estilo o las barritas de la intro); el nombre va detras y el
    // texto de ayuda sale como globo al pasar el raton. Clic = elegir, doble clic = oir / ver.
    component Pastilla: Item {
        id: o
        property string texto: ""
        property string pista: ""
        property bool elegida: false
        property bool conVer: false
        property int retraso: 0
        readonly property bool encima: zonaO.containsMouse
        property alias contenido: frente
        signal elegir()
        signal doble()
        signal ver()
        width: fila.implicitWidth + px(34); height: px(76)
        // entra escalonada cada vez que se muestra la pagina
        opacity: 0
        Component.onCompleted: aparece.start()
        transform: Translate { id: subeO; y: 0 }
        Connections { target: raiz; function onEntro() {
            var q = typeof quieto !== "undefined" && quieto
            o.opacity = 0; subeO.y = q ? 0 : px(10); aparece.restart() } }
        SequentialAnimation { id: aparece
            PauseAnimation { duration: o.retraso }
            ParallelAnimation {
                NumberAnimation { target: o; property: "opacity"; to: 1; duration: 220; easing.type: Easing.OutCubic }
                NumberAnimation { target: subeO; property: "y"; to: 0; duration: 260; easing.type: Easing.OutQuint } } }
        Rectangle {
            anchors.fill: parent; radius: height / 2
            color: o.elegida ? Qt.rgba(59 / 255, 238 / 255, 159 / 255, 0.13) : (o.encima ? Qt.rgba(1, 1, 1, 0.08) : Qt.rgba(1, 1, 1, 0.04))
            Behavior on color { ColorAnimation { duration: 180 } }
            border.width: o.elegida ? px(3) : 1
            border.color: o.elegida ? "#3BEE9F" : Qt.rgba(1, 1, 1, o.encima ? 0.25 : 0.10)
            Behavior on border.color { ColorAnimation { duration: 180 } }
            scale: zonaO.pressed ? 0.96 : 1
            Behavior on scale { NumberAnimation { duration: zonaO.pressed ? 90 : 260; easing.type: zonaO.pressed ? Easing.OutQuad : Easing.OutBack; easing.overshoot: 2.0 } }
        }
        Row {
            id: fila
            anchors.verticalCenter: parent.verticalCenter; x: px(12)
            spacing: px(12)
            Item { id: frente; anchors.verticalCenter: parent.verticalCenter
                width: childrenRect.width; height: childrenRect.height }
            Text { anchors.verticalCenter: parent.verticalCenter; text: o.texto; color: o.elegida ? "white" : "#D5DDE0"
                font.family: raiz.familia; font.pixelSize: px(27); font.weight: o.elegida ? Font.DemiBold : Font.Normal }
            Item { width: o.conVer && o.elegida ? px(40) : px(4); height: 1
                Behavior on width { NumberAnimation { duration: 200; easing.type: Easing.OutCubic } } }
        }
        MouseArea { id: zonaO; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
            onClicked: o.elegir(); onDoubleClicked: o.doble() }
        // ▶ ver (la intro elegida)
        Rectangle {
            x: parent.width - width - px(12); anchors.verticalCenter: parent.verticalCenter
            width: px(44); height: width; radius: width / 2; color: zonaV.containsMouse ? "#3BEE9F" : Qt.rgba(1, 1, 1, 0.10)
            Behavior on color { ColorAnimation { duration: 150 } }
            visible: opacity > 0; opacity: o.conVer && o.elegida ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: 200; easing.type: Easing.OutCubic } }
            Image { anchors.centerIn: parent; anchors.horizontalCenterOffset: px(2); width: px(20); height: width
                source: "image://icono/play/" + (zonaV.containsMouse ? "04150D" : "FFFFFF") + "/" + width; sourceSize: Qt.size(width * 4, height * 4) }
            MouseArea { id: zonaV; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: o.ver() }
        }
        // el globo con su descripcion
        Rectangle {
            visible: opacity > 0; opacity: o.encima && o.pista !== "" ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }
            anchors.horizontalCenter: parent.horizontalCenter; y: -height - px(10); z: 50
            width: globo.implicitWidth + px(28); height: globo.implicitHeight + px(16); radius: px(12)
            color: "#0E1B1F"; border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.14)
            Text { id: globo; anchors.centerIn: parent; text: o.pista; color: "#D5DDE0"
                font.family: raiz.familia; font.pixelSize: px(22) }
        }
    }
}
