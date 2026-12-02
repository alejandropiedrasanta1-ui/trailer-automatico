// (1.7, parte 4) Pagina Tráilers: «Elige el estilo». (1.7.9, la persona eligio la propuesta B) La musica en PORTADAS
// en carrusel: la del centro es la elegida (clic en una de los lados, arrastrar o la rueda del raton), con su ▶ para
// oirla; un disco gira despacio solo en la elegida. La intro, en pastillas con sus 8 fotos latiendo a su ritmo.
// (1.9.29) Ahora «Portada grande con filas» (propuesta 10): ver el comentario de `foco`.
// (1.9.32) Y sobre el fondo negro, «Foto completa y barra abajo» (propuesta 8 de 10): ver `foto`.
// Python (PaginaQML) pone d = {estilos, estilo, intros, intro, speed_ramp} y hace accion("estilo"|"oir"|"intro"|
// "ver_intro", i) o accion("speed_ramp", si).
import QtQuick
import QtQuick.Effects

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

    implicitHeight: altoZona > 0 ? alto : alto + px(10)
    property int altoZona: 0             // (1.9.32) lo que se ve de la pagina, de Python (PaginaQML._alto)
    readonly property int alto: Math.max(px(860), altoZona)
    readonly property int margen: Math.max(px(70), Math.round((width - px(1700)) / 2))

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
        // (1.9.33) la Plantilla 1 / 2 se puede apagar (d.base false): entonces solo salen tus plantillas marcadas
        // (2-dic) trae_captions: la plantilla ya pone los suyos (la Horizontal 1, sus frases); captions: «Poner captions»
        if (k === "p1") return { titulo: "Horizontal 1", hay: true, usada: (d.plantilla || 1) === 1 && d.base !== false, portada: (v["1"] || {}).portada || "", trae_captions: true,
            video: !!(v["1"] || {}).video, detalle: "La de siempre: 1, 3, 15 y 30 min, con sus capítulos, sus frases y la foto final." }
        if (k === "p2") return { titulo: "Horizontal 2", hay: !!d.plantilla2, usada: d.plantilla === 2 && d.base !== false, portada: (v["2"] || {}).portada || "",
            trae_captions: !!d.p2_captions, captions: !!d.p2_con_captions,
            video: !!(v["2"] || {}).video, detalle: d.plantilla2 ? "Como «Denis e Iris»: 2:55 de cine, con su música y sus fundidos."
                                                                  : "Falta importar el video de referencia." }
        var t = k.indexOf("t:") === 0 ? buscar(propiasL, k.slice(2)) : (k.indexOf("l:") === 0 ? buscar(largasL, k.slice(2)) : null)
        if (!t) return {}
        return { titulo: t.titulo || t.nombre, hay: true, usada: !!t.marcada, portada: t.portada || "", video: true,
                 trae_captions: !!t.trae_captions, captions: (d.captions || []).indexOf(t.nombre) >= 0,
                 detalle: (k[0] === "t" ? "Tu plantilla de tráiler · " : "Tu plantilla larga · ") + (t.detalle || "") }
    }
    function usar(k) {
        // (1.9.33, la persona: «no puedo desactivar la plantilla 1») pulsar la que esta en uso la apaga
        if (k === "p1" || k === "p2") { var n = parseInt(k[1]); if (dato(k).hay) accion("plantilla", n) }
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

    // (1.9.32, 1-dic, la persona: «la página de tráiler se ve fea con el nuevo fondo», eligio la propuesta 8 «Foto
    // completa y barra abajo») La portada de lo que se mira ocupa TODA la página y se funde con el negro de la
    // ventana (una máscara: arriba y abajo se desvanece y a la izquierda, detrás de los textos, casi no se ve); a la
    // izquierda el nombre en grande y fino, sus botones; a la derecha, la tira de las demás plantillas; abajo una barra
    // de vidrio oscuro con dos filas: la música y la intro (con el speed ramp). Todo quieto: nada repinta solo.
    // (1.9.34, 1-dic, la persona eligio la propuesta 5 de 10 «Cartel de cine centrado»: «que abarque también hasta
    // arriba, se verá más bonito») La portada de lo que se mira la pinta la VENTANA entera, detras de las pestañas
    // (Python: accion «mirando» -> Cielo.poner_portada); aqui, centrado como un cartel: el nombre grande y fino, sus
    // datos, «En uso / Ver ejemplo», el speed ramp y, abajo al centro, la tira de tus plantillas.
    readonly property var actual: dato(focoVivo)
    property string _mirada: focoVivo
    on_MiradaChanged: { entrada.restart(); entradaCap.restart() }
    readonly property string _portada: actual.portada || ""
    on_PortadaChanged: accion("mirando", _portada)
    Component.onCompleted: accion("mirando", _portada)
    ParallelAnimation { id: entrada
        NumberAnimation { target: textosP; property: "opacity"; from: 0; to: 1; duration: 300; easing.type: Easing.OutCubic }
        NumberAnimation { target: deslizP; property: "y"; from: px(14); to: 0; duration: 380; easing.type: Easing.OutQuint } }

    // ---------------------------------------------------------------- la foto, fundida con el fondo
    // (medido: con umbral 0 la mascara deja TODO a la vista; con 0,5 y 1 el alfa pasa suave, en S, de 0 a 1)
    // alfa = vertical × horizontal: la foto enmascarada a lo ancho, dentro de otra enmascarada a lo alto (dos
    // degradados quietos; se recomponen solo cuando cambia la foto o el tamaño)
    Item {
        id: foto
        visible: false                      // (1.9.34) la foto la pinta la ventana, hasta arriba
        width: raiz.width; height: raiz.alto
        layer.enabled: true
        layer.effect: MultiEffect { maskEnabled: true; maskSource: mascaraV; maskThresholdMin: 0.5; maskSpreadAtMin: 1.0 }
        Item {
            anchors.fill: parent
            layer.enabled: true
            layer.effect: MultiEffect { maskEnabled: true; maskSource: mascaraH; maskThresholdMin: 0.5; maskSpreadAtMin: 1.0 }
            Image { id: fondoP; anchors.fill: parent; source: raiz.actual.portada || ""; asynchronous: true
                fillMode: Image.PreserveAspectCrop; sourceSize.width: 1920 }
        }
    }
    Rectangle {
        id: mascaraV
        width: foto.width; height: foto.height; visible: false; layer.enabled: true
        gradient: Gradient {
            GradientStop { position: 0.0; color: Qt.rgba(1, 1, 1, 0) }
            GradientStop { position: 0.14; color: Qt.rgba(1, 1, 1, 1) }
            GradientStop { position: 0.58; color: Qt.rgba(1, 1, 1, 1) }
            GradientStop { position: 1.0; color: Qt.rgba(1, 1, 1, 0) } }
    }
    Rectangle {
        id: mascaraH
        width: foto.width; height: foto.height; visible: false; layer.enabled: true
        gradient: Gradient { orientation: Gradient.Horizontal
            GradientStop { position: 0.0; color: Qt.rgba(1, 1, 1, 0) }
            GradientStop { position: 0.05; color: Qt.rgba(1, 1, 1, 0.30) }
            GradientStop { position: 0.40; color: Qt.rgba(1, 1, 1, 0.50) }
            GradientStop { position: 0.72; color: Qt.rgba(1, 1, 1, 0.95) }
            GradientStop { position: 0.96; color: Qt.rgba(1, 1, 1, 0.95) }
            GradientStop { position: 1.0; color: Qt.rgba(1, 1, 1, 0) } }
    }
    Image { anchors.horizontalCenter: parent.horizontalCenter; y: px(40)
        visible: !raiz.actual.portada; width: px(260); height: width; opacity: 0.18
        source: "image://icono/claqueta/E2B04F/" + width; sourceSize: Qt.size(width * 4, height * 4) }

    // ---------------------------------------------------------------- el cartel, centrado
    Column {
        id: textosP
        anchors.horizontalCenter: parent.horizontalCenter
        y: Math.max(px(70), (raiz.alto - tira.height - px(110) - height) / 2)
        width: Math.min(raiz.width - 2 * raiz.margen, px(1500))
        spacing: px(12)
        transform: Translate { id: deslizP }
        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            Seccion { texto: "Plantilla del tráiler"; icono: "claqueta" }
        }
        // un nombre largo se achica hasta caber
        Text { width: parent.width; height: px(160); text: (raiz.actual.titulo || "").toUpperCase(); color: "white"
            horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; elide: Text.ElideRight
            maximumLineCount: 1; fontSizeMode: Text.HorizontalFit; minimumPixelSize: px(56)
            font.family: raiz.familia; font.pixelSize: px(140); font.weight: Font.Light; font.letterSpacing: px(14) }
        Text { width: parent.width; text: raiz.actual.detalle || ""; color: "#C9D2D5"; wrapMode: Text.WordWrap
            horizontalAlignment: Text.AlignHCenter
            maximumLineCount: 2; elide: Text.ElideRight; font.family: raiz.familia; font.pixelSize: px(29) }
        Item { width: 1; height: px(26) }
        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: px(18)
            Boton { escala: raiz.escala; familia: raiz.familia; activo: !!raiz.actual.hay
                principal: !!raiz.actual.usada
                icono: raiz.actual.usada ? "palomita" : "check"
                texto: raiz.actual.usada ? "En uso" : "Usar esta plantilla"
                onClic: raiz.usar(raiz.focoVivo) }
            Boton { escala: raiz.escala; familia: raiz.familia; visible: !!raiz.actual.video
                icono: "play"; texto: "Ver ejemplo"; onClic: raiz.ver(raiz.focoVivo) }
        }
        // (2-dic, la persona: «coloca abajo poner captions, ya que algunas plantillas no tienen y quisiera poner»)
        // debajo, «Poner captions»: se guarda por plantilla (accion «captions»: estado «captions_plantillas») y el
        // video armado lleva las frases del programa (armar_ref.captions_propios). La que ya trae los suyos (la
        // Horizontal 1, o una con captions medidos) lo dice, sin poder pulsarse: no se pondrian dos veces.
        Item {
            id: filaCap
            anchors.horizontalCenter: parent.horizontalCenter
            visible: !!raiz.actual.hay
            width: botonCap.implicitWidth; height: botonCap.implicitHeight
            transform: Translate { id: deslizCap }
            ParallelAnimation { id: entradaCap      // entra un poco despues de los dos de arriba
                SequentialAnimation { PropertyAction { target: filaCap; property: "opacity"; value: 0 }
                    PauseAnimation { duration: 90 }
                    NumberAnimation { target: filaCap; property: "opacity"; to: 1; duration: 320; easing.type: Easing.OutCubic } }
                SequentialAnimation { PropertyAction { target: deslizCap; property: "y"; value: raiz.px(12) }
                    PauseAnimation { duration: 90 }
                    NumberAnimation { target: deslizCap; property: "y"; to: 0; duration: 420; easing.type: Easing.OutQuint } } }
            Boton {
                id: botonCap
                anchors.fill: parent
                escala: raiz.escala; familia: raiz.familia
                readonly property bool trae: !!raiz.actual.trae_captions
                activo: !trae
                principal: !trae && !!raiz.actual.captions
                icono: trae || raiz.actual.captions ? "palomita" : "texto"
                texto: trae ? "Trae sus captions" : (raiz.actual.captions ? "Con captions" : "Poner captions")
                onClic: if (!trae) raiz.accion("captions", raiz.focoVivo === "p2" ? "p2" : raiz.focoVivo.slice(2))
            }
        }
        // (1.9.1, la persona: «agrega la opción en Tráiler de speed ramp»; 1.9.35, «elimina eso»: ya no se ve, queda
        // como este guardado —apagado de fabrica—)
        Row {
            visible: false
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: px(14)
            Image { anchors.verticalCenter: parent.verticalCenter; width: px(26); height: width
                source: "image://icono/rayo/E2B04F/" + width; sourceSize: Qt.size(width * 4, height * 4) }
            Text { anchors.verticalCenter: parent.verticalCenter; text: "Speed ramp"; color: "#D5DDE0"
                font.family: raiz.familia; font.pixelSize: px(24) }
            Text { anchors.verticalCenter: parent.verticalCenter; text: "· rápido y cámara lenta en tomas de acción"; color: "#9DB0B6"
                font.family: raiz.familia; font.pixelSize: px(21) }
            Item { width: px(6); height: 1 }
            Interruptor { anchors.verticalCenter: parent.verticalCenter; escala: raiz.escala; si: !!raiz.d.speed_ramp
                onCambiado: (si) => raiz.accion("speed_ramp", si) }
        }
    }

    // ---------------------------------------------------------------- abajo al centro: tus plantillas y subir
    Flickable {
        id: tira
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom; anchors.bottomMargin: px(64)
        width: Math.min(filaMini.implicitWidth, raiz.width - 2 * raiz.margen); height: filaMini.implicitHeight
        contentWidth: filaMini.implicitWidth; clip: true
        flickableDirection: Flickable.HorizontalFlick; interactive: contentWidth > width
        Row {
            id: filaMini
            spacing: px(18)
            Repeater {
                model: raiz.miniaturas
                Mini { clave: modelData }
            }
            Subir { texto: "Tráiler
1 a 3 min"; onClic: raiz.accion("agregar_plantilla", 0) }
            Subir { texto: "Largo
15 a 30 min"; onClic: raiz.accion("agregar_larga", 0) }
        }
    }

    // ---------------------------------------------------------------- abajo: la barra de vidrio oscuro
    Rectangle {
        id: barra
        // (1.9.33, la persona: «elimina eso») sin la barra de Música e Intro: quedan las de siempre (la música segun el
        // tipo de evento y la intro Zoom)
        visible: false
        x: raiz.margen; width: raiz.width - 2 * raiz.margen
        y: raiz.alto - height - px(36); height: filas.implicitHeight + px(56)
        radius: px(40); color: Qt.rgba(5 / 255, 6 / 255, 7 / 255, 0.74)
        border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.12)
        Column {
            id: filas
            x: px(40); y: px(28); width: parent.width - px(80)
            spacing: px(18)
            // la musica
            Item {
                width: parent.width; height: px(60)
                Text { id: rotM; anchors.verticalCenter: parent.verticalCenter; text: "MÚSICA"; color: "#E2B04F"; width: px(150)
                    font.family: raiz.familia; font.pixelSize: px(21); font.weight: Font.DemiBold; font.letterSpacing: px(5) }
                Flickable {
                    x: rotM.width; y: -px(30); height: parent.height + px(30) + px(4)
                    width: parent.width - rotM.width - escuchar.width - px(20)
                    contentWidth: filaM.implicitWidth; clip: contentWidth > width; interactive: contentWidth > width
                    flickableDirection: Flickable.HorizontalFlick
                Row {
                    id: filaM
                    y: px(30); height: px(60); spacing: px(12)
                    Repeater {
                        model: raiz.estilosL
                        Chip {
                            readonly property var info: raiz.info[modelData.toLowerCase()] || ["nota", "", "#2BD08C", "#0B4A3B"]
                            elegida: raiz.d.estilo === index
                            texto: modelData; icono: info[0]; pista: info[1]
                            retraso: index * 30
                            onElegir: raiz.accion("estilo", index)
                            onDoble: raiz.accion("oir", index)
                        }
                    }
                }
                }
                Row {
                    id: escuchar
                    anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; spacing: px(14)
                    Text { anchors.verticalCenter: parent.verticalCenter; color: "#9DB0B6"; text: "Escuchar"
                        font.family: raiz.familia; font.pixelSize: px(23) }
                    Redondo { anchors.verticalCenter: parent.verticalCenter; onClic: raiz.accion("oir", Math.max(0, raiz.d.estilo || 0)) }
                }
            }
            Rectangle { width: parent.width; height: 1; color: Qt.rgba(1, 1, 1, 0.08) }
            // la intro y el speed ramp
            Item {
                width: parent.width; height: px(60)
                Text { id: rotI; anchors.verticalCenter: parent.verticalCenter; text: "INTRO"; color: "#E2B04F"; width: px(150)
                    font.family: raiz.familia; font.pixelSize: px(21); font.weight: Font.DemiBold; font.letterSpacing: px(5) }
                Flickable {
                    x: rotI.width; y: -px(30); height: parent.height + px(30) + px(4)
                    width: parent.width - rotI.width
                    contentWidth: filaI.implicitWidth; clip: contentWidth > width; interactive: contentWidth > width
                    flickableDirection: Flickable.HorizontalFlick
                Row {
                    id: filaI
                    y: px(30); height: px(60); spacing: px(12)
                    Repeater {
                        model: raiz.introsL
                        Chip {
                            id: pi
                            readonly property string clave: modelData.toLowerCase()
                            readonly property var ritmo: raiz.ritmos[clave] || [5, 5, 5, 5, 5, 5, 5, 5]
                            elegida: raiz.d.intro === index
                            texto: modelData
                            pista: raiz.textosIntro[clave] || ""
                            retraso: 180 + index * 30
                            conVer: true
                            onElegir: raiz.accion("intro", index)
                            onDoble: raiz.accion("ver_intro", index)
                            onVer: raiz.accion("ver_intro", index)
                            // las 8 fotos de la intro como barritas a su ritmo; la que «suena» se ilumina
                            Row {
                                id: barrasI
                                parent: pi.contenido
                                spacing: px(2)
                                property int foco: 0
                                Repeater {
                                    model: 8
                                    Rectangle {
                                        width: Math.max(px(3), px(34) * (pi.ritmo[index] || 5) / 40); height: px(18); radius: px(2)
                                        anchors.verticalCenter: parent.verticalCenter
                                        color: index === barrasI.foco && (pi.elegida || pi.encima) ? (pi.elegida ? "#0B0F10" : "#E2B04F")
                                               : (pi.elegida ? Qt.rgba(11 / 255, 15 / 255, 16 / 255, 0.40) : Qt.rgba(1, 1, 1, 0.25))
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
                }
            }
        }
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
            border.color: m.dat.usada ? "#FFFFFF" : (m.mirada ? "white" : Qt.rgba(1, 1, 1, 0.20))
            Behavior on border.color { ColorAnimation { duration: 200 } }
            Image { anchors.fill: parent; anchors.margins: parent.border.width; source: m.dat.portada || ""; asynchronous: true
                fillMode: Image.PreserveAspectCrop; sourceSize.width: 400 }
            Image { anchors.centerIn: parent; visible: !m.dat.portada; width: px(44); height: width
                source: "image://icono/claqueta/9DB0B6/" + width; sourceSize: Qt.size(width * 4, height * 4) }
            scale: zonaMi.pressed ? 0.95 : (zonaMi.containsMouse && !m.mirada ? 1.04 : 1)
            Behavior on scale { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
        }
        Text { y: px(118); width: parent.width; text: m.dat.titulo || ""; elide: Text.ElideRight
            color: m.dat.usada ? "#FFFFFF" : (m.mirada ? "white" : "#C9D6DA")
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
        Vidrio { anchors.fill: parent; radio: parent.radius; tinte: "#FFFFFF"; tinteA: 0.85; brillo: "#FFFFFF"; brilloA: 0.55; filo: 1.0; encima: zonaRd.containsMouse; apretado: zonaRd.pressed }
        scale: zonaRd.pressed ? 0.9 : (zonaRd.containsMouse ? 1.06 : 1)
        Behavior on scale { NumberAnimation { duration: zonaRd.pressed ? 90 : 260; easing.type: Easing.OutBack; easing.overshoot: 2.0 } }
        Image { anchors.centerIn: parent; anchors.horizontalCenterOffset: px(2); width: px(28); height: width
            source: "image://icono/play/04150D/" + width; sourceSize: Qt.size(width * 4, height * 4) }
        MouseArea { id: zonaRd; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: rd.clic() }
    }

    // ------------------------------------------------------------------ (1.9.32) una ficha de musica o de intro
    // Chica, de la barra de abajo: la elegida, blanca con letra oscura (como el instalador). `contenido` recibe lo de
    // adelante (las barritas de la intro); el texto de ayuda sale como globo encima. Clic = elegir, doble = oir / ver.
    component Chip: Item {
        id: o
        property string texto: ""
        property string icono: ""
        property string pista: ""
        property bool elegida: false
        property bool conVer: false
        property int retraso: 0
        readonly property bool encima: zonaO.containsMouse
        property alias contenido: frente
        signal elegir()
        signal doble()
        signal ver()
        width: fila.implicitWidth + px(40); height: px(58)
        // entra escalonada cada vez que se muestra la pagina
        opacity: 0
        Component.onCompleted: aparece.start()
        transform: Translate { id: subeO; y: 0 }
        Connections { target: raiz; function onEntro() {
            var q = typeof quieto !== "undefined" && quieto
            o.opacity = 0; subeO.y = q ? 0 : px(8); aparece.restart() } }
        SequentialAnimation { id: aparece
            PauseAnimation { duration: o.retraso }
            ParallelAnimation {
                NumberAnimation { target: o; property: "opacity"; to: 1; duration: 220; easing.type: Easing.OutCubic }
                NumberAnimation { target: subeO; property: "y"; to: 0; duration: 260; easing.type: Easing.OutQuint } } }
        Rectangle {
            anchors.fill: parent; radius: height / 2
            color: o.elegida ? "#F4F6F7" : (o.encima ? Qt.rgba(1, 1, 1, 0.09) : Qt.rgba(1, 1, 1, 0.03))
            Behavior on color { ColorAnimation { duration: 180 } }
            border.width: o.elegida ? 0 : 1
            border.color: Qt.rgba(1, 1, 1, o.encima ? 0.28 : 0.13)
            scale: zonaO.pressed ? 0.95 : 1
            Behavior on scale { NumberAnimation { duration: zonaO.pressed ? 90 : 260; easing.type: zonaO.pressed ? Easing.OutQuad : Easing.OutBack; easing.overshoot: 2.0 } }
        }
        Row {
            id: fila
            anchors.verticalCenter: parent.verticalCenter; x: px(20)
            spacing: px(10)
            Image { anchors.verticalCenter: parent.verticalCenter; visible: o.icono !== ""; width: px(22); height: width
                source: o.icono === "" ? "" : "image://icono/" + o.icono + "/" + (o.elegida ? "0B0F10" : "C9D2D5") + "/" + width
                sourceSize: Qt.size(width * 4, height * 4) }
            Item { id: frente; anchors.verticalCenter: parent.verticalCenter
                width: childrenRect.width; height: childrenRect.height }
            Text { anchors.verticalCenter: parent.verticalCenter; text: o.texto; color: o.elegida ? "#0B0F10" : "#D5DDE0"
                font.family: raiz.familia; font.pixelSize: px(23); font.weight: o.elegida ? Font.DemiBold : Font.Normal }
            Item { width: o.conVer && o.elegida ? px(34) : 0; height: 1
                Behavior on width { NumberAnimation { duration: 200; easing.type: Easing.OutCubic } } }
        }
        MouseArea { id: zonaO; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
            onClicked: o.elegir(); onDoubleClicked: o.doble() }
        // ▶ ver (la intro elegida)
        Rectangle {
            x: parent.width - width - px(10); anchors.verticalCenter: parent.verticalCenter
            width: px(38); height: width; radius: width / 2; color: zonaV.containsMouse ? "#0B0F10" : Qt.rgba(11 / 255, 15 / 255, 16 / 255, 0.12)
            Behavior on color { ColorAnimation { duration: 150 } }
            visible: opacity > 0; opacity: o.conVer && o.elegida ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: 200; easing.type: Easing.OutCubic } }
            Image { anchors.centerIn: parent; anchors.horizontalCenterOffset: px(2); width: px(17); height: width
                source: "image://icono/play/" + (zonaV.containsMouse ? "FFFFFF" : "0B0F10") + "/" + width; sourceSize: Qt.size(width * 4, height * 4) }
            MouseArea { id: zonaV; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: o.ver() }
        }
        // el globo con su descripcion
        Rectangle {
            visible: false   // (1.9.33, la persona: «no me gusta que al pasar el mouse salga información»)
            Behavior on opacity { NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }
            anchors.horizontalCenter: parent.horizontalCenter; y: -height - px(12); z: 50
            width: globo.implicitWidth + px(28); height: globo.implicitHeight + px(16); radius: px(12)
            color: "#0B0C0D"; border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.14)
            Text { id: globo; anchors.centerIn: parent; text: o.pista; color: "#D5DDE0"
                font.family: raiz.familia; font.pixelSize: px(21) }
        }
    }
}
