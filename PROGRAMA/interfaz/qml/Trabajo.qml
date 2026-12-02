// (1.7, la persona: «QML por partes: pantalla de trabajo») Mientras trabaja. (1-dic, 1.9.28, la persona: «mejora la
// animación de los armados: que sea toda la página de ese armado con animaciones y procesos») LA PAGINA ENTERA:
//   arriba   el orbe con el avance total, lo que hace ahora, «Lleva 2:31 · Listo a las 16:40 · 8,8 GB» y «Cancelar»
//   centro   el ESCENARIO del paso que corre, animado: analizar (las tomas pasan bajo un escaner), la IA (un visor que
//            salta de toma en toma y una onda de sonido), armar (una linea de tiempo que se llena de clips con los
//            colores de cada momento), renderizar (la pelicula pasa por la lente y cuenta el %), masterizar (medidores
//            hasta -14 LUFS), revisar (hoja de contactos que se va palomeando) y el final (palomita con ondas)
//   abajo    la fila de pasos y cada version en su tarjeta (con muchas, mas columnas: nunca se sale de la pagina)
// Python (barra_qml.TrabajoQML) pone `pasos`, `versiones`, `eta`, `cancelarTexto`, `cancelarActivo`, `ahora`, `inicio`,
// `progreso`, `fotos` (miniaturas reales del material), `final` y `finalTexto`; escucha `cancelarClic`. Todo se mueve
// por tiempo en la tarjeta grafica y solo lo que se ve (cada escena corre mientras es la de su paso).
import QtQuick
import QtQuick.Shapes

Item {
    id: raiz
    property real escala: 0.6
    property string familia: "Segoe UI"
    property var pasos: []            // [{clave, nombre, estado, detalle, tiempo, pct, desde}]
    property var versiones: []        // [{etq, estado, texto, pct, detalle}]
    property string eta: ""
    property bool editado: false      // (2-dic) «Renderizar lo editado»: el paso de en medio solo abre DaVinci
    property string cancelarTexto: "Cancelar"
    property bool cancelarActivo: true
    property string ahora: ""
    property double inicio: 0
    property double ahoraMs: Date.now()
    property real progreso: 0         // 0-1, el avance de todo
    property var fotos: []            // ["file:///…jpg"] miniaturas del material (si no hay, tarjetas de color)
    property var fotosNombres: []     // (1.9.36) el archivo de cada miniatura (la IA muestra la toma que mira)
    property var eventos: ({})        // (1.9.36) lo REAL del armado: ia, armadas, master, revisiones (barra_qml.poner_eventos)
    function fotoDe(nombre) { var i = fotosNombres.indexOf(nombre); return i >= 0 && i < fotos.length ? fotos[i] : "" }
    property string final: ""         // "" trabajando · "ok" · "aviso" · "error"
    property string finalTexto: ""
    signal cancelarClic()
    signal abrirArchivo(string ruta)  // (1.9.38) la hoja REVISAR: la abre Python con el visor de fotos
    // (2-dic, la persona: «doble clic para ver el render que terminó desde la interfaz») doble clic en la tarjeta de un
    // video listo: Python lo abre con el reproductor del sistema (en un hilo); «Volver al inicio» y «Abrir carpeta» al final
    signal abrirVideo(string etq)
    signal volverClic()
    signal abrirCarpeta()
    // (2-dic) el ultimo video que acaba de quedar listo: el aviso del centro lo anuncia («1 min está listo»)
    property string recienListo: ""
    property int vecesListo: 0
    function anunciarListo(etq) { recienListo = etq; vecesListo++ }
    function px(v) { return Math.round(v * escala) }
    readonly property bool quieto_: typeof quieto !== "undefined" && quieto
    readonly property bool vivo: raiz.visible && !quieto_
    function reloj(ms) {
        var s = Math.max(0, Math.floor(ms / 1000)), h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), x = s % 60
        return (h > 0 ? h + ":" + (m < 10 ? "0" : "") + m : "" + m) + ":" + (x < 10 ? "0" : "") + x
    }
    Timer {
        interval: 1000; repeat: true; triggeredOnStart: true
        running: raiz.visible
        onTriggered: raiz.ahoraMs = Date.now()
    }

    // (1.7.8) las filas se ACTUALIZAN en su sitio (ListModel.set): con la lista directa todo se rehacia y nada se animaba
    ListModel { id: mPasos }
    ListModel { id: mVers }
    // (1.9.43, la persona: «que tenga animaciones o análisis reales de lo que realmente está haciendo») «Lo que hace
    // ahora»: cada hecho real del armado (trailer_xv.FEED) entra arriba deslizándose; los de antes bajan
    ListModel { id: mFeed }
    property int _ultimoFeed: 0
    onEventosChanged: {
        var f = (eventos && eventos.feed) || []
        if (!f.length) { if (mFeed.count) mFeed.clear(); _ultimoFeed = 0; return }
        var nuevos = f.filter(function (x) { return x.id > raiz._ultimoFeed })
        for (var k = nuevos.length - 1; k >= 0; k--)
            mFeed.insert(0, { "fid": nuevos[k].id, "icono": nuevos[k].icono, "texto": nuevos[k].texto, "hora": nuevos[k].hora })
        if (nuevos.length) _ultimoFeed = nuevos[0].id
        while (mFeed.count > 7) mFeed.remove(mFeed.count - 1)
    }
    readonly property bool conFeed: final === "" && mFeed.count > 0
    function _norm(o, campos) { var r = {}; for (var k in campos) r[k] = (o && o[k] !== undefined && o[k] !== null) ? o[k] : campos[k]; return r }
    // (2-dic, VISTO: al anunciarse el VERTICAL 1 min todas las tarjetas parpadeaban: clear() las rehacia y volvian a
    // entrar desde opacidad 0) las que ya estan se actualizan en su sitio; solo se agregan o quitan las de mas
    function _sync(m, l, campos) {
        l = l || []
        while (m.count > l.length) m.remove(m.count - 1)
        for (var j = 0; j < l.length; j++) {
            if (j < m.count) m.set(j, _norm(l[j], campos))
            else m.append(_norm(l[j], campos))
        }
    }
    onPasosChanged: _sync(mPasos, pasos, { "clave": "", "nombre": "", "estado": "pendiente", "detalle": "",
                                           "tiempo": "", "pct": -1.0, "desde": 0.0, "resta": -1.0 })
    onVersionesChanged: _sync(mVers, versiones, { "etq": "", "estado": "cola", "texto": "", "pct": 0.0, "detalle": "",
                                                  "hora": "", "ruta": false })

    readonly property color oro: "#E2B04F"
    readonly property color verde: "#FFFFFF"
    readonly property color verdeVivo: "#FFFFFF"
    readonly property color tenue: "#9DB0B6"
    // los colores de cada momento (como el media pool): maquillaje morado, iglesia verde, fiesta rosa
    readonly property var momentos: ["#9B7BF2", "#2FBF71", "#E46FA8", "#E2B04F"]

    // el paso que corre y su detalle («37 de 90», «62 %»)
    readonly property var pasoActivo: {
        for (var i = 0; i < pasos.length; i++) if (pasos[i].estado === "activo") return pasos[i]
        return null
    }
    readonly property string escena: final !== "" ? "final" : (pasoActivo ? pasoActivo.clave : "analizar")
    readonly property string detalleActivo: pasoActivo ? (pasoActivo.detalle || "") : ""
    readonly property var versionRender: {
        for (var i = 0; i < versiones.length; i++) if (versiones[i].estado === "render") return versiones[i]
        return null
    }
    readonly property var titulos: ({ "analizar": "Mirando tu material", "ia": "La IA revisa cada toma",
                                      "armar": "Armando en DaVinci", "render": "Renderizando tus videos",
                                      "master": "Audio final y comprobación", "revisar": "Revisando antes del render" })
    // (1.9.38, la persona pidio «que cada paso diga qué hace») lo que hace el paso, en una linea, bajo el titulo
    readonly property var explica: ({
        "analizar": "Ordena el día por la hora de cada toma y deja fuera lo desenfocado, quemado o movido",
        "ia": "Busca los momentos clave, las emociones y quién habla; elige la cámara lenta y la intro",
        "armar": "Arma cada versión en DaVinci: capítulos, cortes al ritmo, títulos, color y foto final",
        "render": "DaVinci exporta cada video en MOV H.265",
        "master": "Deja cada video a -14 LUFS y comprueba imagen, audio y tomas al revés del video ya hecho",
        "revisar": "Mira cada plano en DaVinci: que tenga su archivo y su imagen, nada en negro ni sin enlazar" })
    // (2-dic) sin contar los pasos que este trabajo no hace («Renderizar lo editado»: «Paso 2 de 3»)
    readonly property int numeroPaso: {
        var n = 0
        for (var i = 0; i < pasos.length; i++) {
            if (pasos[i].estado === "saltado") continue
            n++
            if (pasos[i].estado === "activo") return n
        }
        return 0
    }
    readonly property int cuantosPasos: {
        var n = 0
        for (var i = 0; i < pasos.length; i++) if (pasos[i].estado !== "saltado") n++
        return n
    }
    readonly property string queHace: final !== "" || numeroPaso === 0 ? ""
        : "Paso " + numeroPaso + " de " + cuantosPasos + "  ·  " + (editado && escena === "armar"
            ? "Abre cada video en su proyecto de DaVinci, tal como lo dejaste" : (explica[escena] || ""))
    // cuanto le falta al paso que corre: (2-dic) lo calcula progreso.py con lo mismo que el total («faltan X min»);
    // antes salia aqui del % del paso y daba mas que el total («faltan 54 min · este paso: faltan ~199 min»)
    readonly property string faltaPaso: {
        if (final !== "" || !pasoActivo || !(pasoActivo.resta >= 0)) return ""
        var resta = pasoActivo.resta / 60
        return resta < 1 ? "este paso: menos de 1 min" : "este paso: faltan ~" + Math.round(resta) + " min"
    }
    readonly property string tituloAhora: final === "ok" ? "¡Tus videos están listos!"
                                          : final === "aviso" ? "Listo, revisa los videos"
                                          : final === "error" ? (finalTexto || "Se detuvo")
                                          : (editado && escena === "armar" ? "Abriendo DaVinci"
                                             : (titulos[escena] || "Trabajando"))
    function nombreVersion(etq) {
        etq = etq || ""
        if (/\dmin$/.test(etq)) return etq.replace("min", " min").replace("VERTICAL", "Vertical")
        etq = etq.replace(/ HORIZONTAL$/, "")      // (2-dic) la fila de una plantilla horizontal: «Horizontal 3»
        return etq.charAt(0) + etq.slice(1).toLowerCase()
    }

    implicitHeight: px(1180)          // lo minimo con que se ve bien; Python la estira a toda la pagina

    // al empezar a trabajar todo aparece subiendo, por partes (Python llama entrar())
    property double entradaMs: 0
    function entrar() {
        entradaMs = Date.now()
        recienListo = ""
        raiz.opacity = 0; baja.y = quieto_ ? 0 : px(18)
        cabeza.opacity = 0; centro.opacity = 0; abajo.opacity = 0
        entra.restart()
    }
    transform: Translate { id: baja; y: 0 }
    SequentialAnimation {
        id: entra
        ParallelAnimation {
            NumberAnimation { target: raiz; property: "opacity"; to: 1; duration: 200; easing.type: Easing.OutCubic }
            NumberAnimation { target: baja; property: "y"; to: 0; duration: 320; easing.type: Easing.OutQuint }
            NumberAnimation { target: cabeza; property: "opacity"; to: 1; duration: 260; easing.type: Easing.OutCubic }
        }
        NumberAnimation { target: centro; property: "opacity"; to: 1; duration: 260; easing.type: Easing.OutCubic }
        NumberAnimation { target: abajo; property: "opacity"; to: 1; duration: 240; easing.type: Easing.OutCubic }
    }

    // (1.9.33, la persona: «no es un análisis de verdad… se siente muy lagueado y trabado») NADA corre sin fin: la
    // pantalla de trabajo ocupa casi toda la ventana y cualquier animacion infinita la hacia redibujar entera 60 veces
    // por segundo mientras el analisis usaba la maquina. Ahora todo se mueve con el AVANCE REAL (pct del paso, el % del
    // render) y con transiciones cortas; lo unico que late es este reloj, una vez por segundo.
    readonly property real t: (ahoraMs % 6000) / 6000
    // el avance del paso que corre (0-1) o -1 si no hay cuenta
    readonly property real pctActivo: pasoActivo && pasoActivo.pct !== undefined && pasoActivo.pct >= 0 ? pasoActivo.pct : -1

    // ================================================================== CABEZA: orbe, titulo, ahora, reloj, cancelar
    Item {
        id: cabeza
        width: parent.width
        height: px(250)

        // ---- el orbe con el avance de todo
        Item {
            id: orbe
            width: px(240); height: width
            anchors.verticalCenter: parent.verticalCenter
            x: px(6)
            property real visto: raiz.final === "ok" || raiz.final === "aviso" ? 1 : raiz.progreso
            Behavior on visto { NumberAnimation { duration: 900; easing.type: Easing.OutCubic } }
            readonly property color tono: raiz.final === "error" ? "#E5534B" : visto >= 0.999 ? raiz.verdeVivo : raiz.oro

            // el resplandor de dentro (late)
            Rectangle {
                anchors.centerIn: parent
                width: parent.width * 0.74; height: width; radius: width / 2
                gradient: Gradient {
                    GradientStop { position: 0; color: Qt.rgba(1, 1, 1, 0.30) }
                    GradientStop { position: 1; color: Qt.rgba(14 / 255, 15 / 255, 16 / 255, 0.85) }
                }
                border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.10)
            }
            // la pista y el arco del avance
            Shape {
                anchors.fill: parent
                ShapePath {
                    strokeColor: Qt.rgba(150 / 255, 165 / 255, 175 / 255, 0.22); strokeWidth: raiz.px(12)
                    fillColor: "transparent"; capStyle: ShapePath.RoundCap
                    PathAngleArc { centerX: orbe.width / 2; centerY: orbe.height / 2
                        radiusX: orbe.width / 2 - raiz.px(14); radiusY: radiusX; startAngle: 0; sweepAngle: 360 }
                }
                ShapePath {
                    strokeColor: orbe.tono; strokeWidth: raiz.px(12)
                    fillColor: "transparent"; capStyle: ShapePath.RoundCap
                    PathAngleArc { centerX: orbe.width / 2; centerY: orbe.height / 2
                        radiusX: orbe.width / 2 - raiz.px(14); radiusY: radiusX
                        startAngle: -90; sweepAngle: 360 * Math.max(0.004, Math.min(1, orbe.visto)) }
                }
            }
            // la chispa en la punta del arco
            Rectangle {
                readonly property real ang: (-90 + 360 * Math.max(0.004, Math.min(1, orbe.visto))) * Math.PI / 180
                readonly property real rr: orbe.width / 2 - raiz.px(14)
                width: raiz.px(22); height: width; radius: width / 2
                x: orbe.width / 2 + rr * Math.cos(ang) - width / 2
                y: orbe.height / 2 + rr * Math.sin(ang) - height / 2
                color: "#FFF4D6"
                visible: raiz.final === ""
            }
            // los puntos de fuera giran despacio
            Item {
                anchors.fill: parent
                rotation: orbe.visto * 360        // los puntos giran con el avance (no solos)
                Behavior on rotation { NumberAnimation { duration: 900; easing.type: Easing.OutCubic } }
                Repeater {
                    model: 24
                    Rectangle {
                        readonly property real a: index / 24 * 2 * Math.PI
                        width: raiz.px(index % 6 === 0 ? 7 : 4); height: width; radius: width / 2
                        x: orbe.width / 2 + (orbe.width / 2 - raiz.px(2)) * Math.cos(a) - width / 2
                        y: orbe.height / 2 + (orbe.height / 2 - raiz.px(2)) * Math.sin(a) - height / 2
                        color: index % 6 === 0 ? raiz.oro : Qt.rgba(1, 1, 1, 0.28)
                    }
                }
            }
            Text {
                anchors.centerIn: parent
                anchors.verticalCenterOffset: -raiz.px(6)
                text: Math.round(Math.min(1, orbe.visto) * 100) + "%"
                color: "#F7FAFA"
                font.family: raiz.familia; font.pixelSize: raiz.px(64); font.weight: Font.Bold
            }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                y: parent.height / 2 + raiz.px(34)
                text: raiz.final === "" ? "de todo" : raiz.final === "error" ? "detenido" : "terminado"
                color: raiz.tenue; font.family: raiz.familia; font.pixelSize: raiz.px(24)
            }
        }

        // ---- el titulo del paso, lo que hace ahora y el reloj
        Column {
            id: textos
            x: orbe.x + orbe.width + px(54)
            width: cabeza.width - x - botonCancelar.width - px(40)
            anchors.verticalCenter: parent.verticalCenter
            spacing: px(14)
            Text {
                id: titulo
                width: parent.width; elide: Text.ElideRight
                text: raiz.tituloAhora
                color: raiz.final === "error" ? "#FF8A80" : "#F7FAFA"
                font.family: raiz.familia; font.pixelSize: px(66); font.weight: Font.Bold
                onTextChanged: if (!raiz.quieto_) cambiaTitulo.restart()
                transform: Translate { id: tituloY; y: 0 }
                ParallelAnimation {
                    id: cambiaTitulo
                    NumberAnimation { target: titulo; property: "opacity"; from: 0; to: 1; duration: 320; easing.type: Easing.OutCubic }
                    NumberAnimation { target: tituloY; property: "y"; from: raiz.px(16); to: 0; duration: 380; easing.type: Easing.OutQuint }
                }
            }
            Text {
                id: queHace
                visible: text !== ""
                width: parent.width; elide: Text.ElideRight
                text: raiz.queHace
                color: raiz.tenue; font.family: raiz.familia; font.pixelSize: px(28)
                onTextChanged: if (!raiz.quieto_) entraQue.restart()
                NumberAnimation on opacity { id: entraQue; running: false; from: 0; to: 1; duration: 320; easing.type: Easing.OutCubic }
            }
            Row {
                spacing: px(16)
                opacity: raiz.ahora && raiz.final === "" ? 1 : 0
                Behavior on opacity { NumberAnimation { duration: 250; easing.type: Easing.OutCubic } }
                Rectangle {
                    id: latido
                    anchors.verticalCenter: parent.verticalCenter
                    width: px(14); height: width; radius: width / 2
                    color: raiz.oro
                }
                Text {
                    width: Math.min(implicitWidth, textos.width - px(40)); elide: Text.ElideRight
                    text: raiz.ahora
                    color: "#DDE6E8"; font.family: raiz.familia; font.pixelSize: px(32)
                    onTextChanged: if (!raiz.quieto_) entraAhora.restart()
                    NumberAnimation on opacity { id: entraAhora; running: false; from: 0.3; to: 1; duration: 260
                                                 easing.type: Easing.OutCubic }
                }
            }
            Row {
                spacing: px(16)
                Image {
                    anchors.verticalCenter: parent.verticalCenter
                    width: px(40); height: width
                    source: "image://icono/reloj/E2B04F/" + width
                    sourceSize: Qt.size(width * 4, height * 4)
                }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    width: Math.min(implicitWidth, textos.width - px(60)); elide: Text.ElideRight
                    // «Lleva 12:34 · Listo a las 21:05 · 8,8 GB»: el reloj cuenta cada segundo
                    text: (raiz.inicio > 0 ? "Lleva <b>" + raiz.reloj(raiz.ahoraMs - raiz.inicio) + "</b>"
                           + (raiz.eta ? "  ·  " : "") : "") + raiz.eta
                           + (raiz.faltaPaso ? "  ·  " + raiz.faltaPaso : "")
                    textFormat: Text.RichText
                    color: "#F1F5F6"; font.family: raiz.familia; font.pixelSize: px(32)
                }
            }
        }

        // ---- «Cancelar»; (2-dic) al terminar, «Volver al inicio» (la pantalla final se queda: doble clic en cada video)
        Rectangle {
            id: botonCancelar
            readonly property bool alFinal: raiz.final !== ""
            readonly property bool usable: alFinal || raiz.cancelarActivo
            anchors.right: parent.right; anchors.rightMargin: px(6)
            anchors.verticalCenter: parent.verticalCenter
            width: textoCancelar.implicitWidth + px(80); height: px(84)
            Behavior on width { NumberAnimation { duration: 280; easing.type: Easing.OutCubic } }
            radius: height / 2
            color: alFinal ? Qt.rgba(1, 1, 1, zonaC.containsMouse ? 1 : 0.94) : "transparent"
            Behavior on color { ColorAnimation { duration: 220 } }
            Vidrio { anchors.fill: parent; radio: parent.radius; tinteA: 0.07; visible: !botonCancelar.alFinal
                encima: zonaC.containsMouse && raiz.cancelarActivo; apretado: zonaC.pressed }
            opacity: usable ? 1 : 0.55
            Behavior on opacity { NumberAnimation { duration: 200 } }
            scale: zonaC.pressed ? 0.96 : zonaC.containsMouse && usable ? 1.03 : 1
            Behavior on scale { NumberAnimation { duration: zonaC.pressed ? 90 : 300; easing.type: zonaC.pressed || raiz.quieto_ ? Easing.OutQuad : Easing.OutBack; easing.overshoot: 2.2 } }
            Text { id: textoCancelar; anchors.centerIn: parent
                text: botonCancelar.alFinal ? "Volver al inicio" : raiz.cancelarTexto
                color: botonCancelar.alFinal ? "#101214" : "#F1F5F6"
                font.family: raiz.familia; font.pixelSize: px(32); font.weight: Font.DemiBold
                onTextChanged: if (!raiz.quieto_) cambiaBoton.restart()
                NumberAnimation on opacity { id: cambiaBoton; running: false; from: 0; to: 1; duration: 260; easing.type: Easing.OutCubic } }
            MouseArea { id: zonaC; anchors.fill: parent; hoverEnabled: true
                enabled: botonCancelar.usable; cursorShape: Qt.PointingHandCursor
                onClicked: botonCancelar.alFinal ? salida.restart() : raiz.cancelarClic() }
        }
        // «Volver al inicio»: la pantalla se funde y baja un poco; despues Python vuelve al Inicio
        SequentialAnimation {
            id: salida
            ParallelAnimation {
                NumberAnimation { target: raiz; property: "opacity"; to: 0; duration: raiz.quieto_ ? 0 : 200; easing.type: Easing.InCubic }
                NumberAnimation { target: baja; property: "y"; to: raiz.quieto_ ? 0 : raiz.px(14); duration: raiz.quieto_ ? 0 : 220; easing.type: Easing.InCubic }
            }
            ScriptAction { script: { raiz.volverClic(); restaurar.restart() } }
        }
        Timer { id: restaurar; interval: 400; onTriggered: { raiz.opacity = 1; baja.y = 0 } }
    }

    // ================================================================== ABAJO: los pasos y las versiones
    Item {
        id: abajo
        width: parent.width
        anchors.bottom: parent.bottom
        height: filaPasos.height + px(24) + rejilla.height

        // ---- la fila de pasos (compacta)
        Item {
            id: filaPasos
            width: parent.width
            height: px(176)
            readonly property int n: raiz.pasos.length
            readonly property real margen: px(90)
            readonly property real r: px(23)
            function xDe(i) { return margen + (width - 2 * margen) * i / Math.max(1, n - 1) }
            Repeater {
                model: Math.max(0, filaPasos.n - 1)
                Item {
                    readonly property string a: raiz.pasos[index].estado
                    readonly property string b: raiz.pasos[index + 1].estado
                    x: filaPasos.xDe(index) + filaPasos.r
                    y: filaPasos.r + px(4) - height / 2
                    width: filaPasos.xDe(index + 1) - filaPasos.xDe(index) - 2 * filaPasos.r
                    height: px(4)
                    Rectangle {
                        anchors.fill: parent; radius: height / 2
                        color: a === "hecho" ? raiz.verde : Qt.rgba(150 / 255, 165 / 255, 175 / 255, 0.43)
                        gradient: (a === "hecho" && b === "activo") ? haciaOro : null
                        Behavior on color { ColorAnimation { duration: 400 } }
                    }
                    Gradient { id: haciaOro; orientation: Gradient.Horizontal
                        GradientStop { position: 0; color: raiz.verde }
                        GradientStop { position: 1; color: raiz.oro } }
                    Rectangle {               // una luz corre por la linea hacia el paso activo (por fraccion del tramo)
                        visible: a === "hecho" && b === "activo"
                        width: px(30); height: width; radius: width / 2
                        y: (parent.height - height) / 2
                        gradient: Gradient { orientation: Gradient.Horizontal
                            GradientStop { position: 0; color: Qt.rgba(1, 0.95, 0.8, 0) }
                            GradientStop { position: 0.5; color: Qt.rgba(1, 0.95, 0.8, 0.95) }
                            GradientStop { position: 1; color: Qt.rgba(1, 0.95, 0.8, 0) } }
                        // (1.9.33) quieta, en la punta del tramo: llega al paso que corre
                        x: parent.width - px(15)
                    }
                }
            }
            Repeater {
                model: mPasos
                Item {
                    id: paso
                    readonly property string e: model.estado
                    x: filaPasos.xDe(index) - width / 2
                    width: px(220); height: filaPasos.height
                    Rectangle {
                        id: halo
                        width: filaPasos.r * 3.4; height: width; radius: width / 2
                        x: (paso.width - width) / 2; y: filaPasos.r + px(4) - height / 2
                        color: paso.e === "activo" ? raiz.oro : paso.e === "hecho" ? raiz.verde : "transparent"
                        Behavior on color { ColorAnimation { duration: 300; easing.type: Easing.OutCubic } }
                        opacity: paso.e === "activo" ? 0.22 : paso.e === "hecho" ? 0.14 : 0
                        Behavior on opacity { NumberAnimation { duration: 300; easing.type: Easing.OutCubic } }
                        scale: paso.e === "activo" ? 1.08 : 1
                        Behavior on scale { NumberAnimation { duration: 300; easing.type: Easing.OutCubic } }
                    }
                    Rectangle {
                        id: onda
                        width: filaPasos.r * 2; height: width; radius: width / 2
                        x: (paso.width - width) / 2; y: filaPasos.r + px(4) - height / 2
                        color: "transparent"; border.color: "#FFFFFF"; border.width: px(4)
                        opacity: 0
                        ParallelAnimation {
                            id: ondaAnim
                            NumberAnimation { target: onda; property: "scale"; from: 1; to: 2.3; duration: 700; easing.type: Easing.OutCubic }
                            NumberAnimation { target: onda; property: "opacity"; from: 0.85; to: 0; duration: 700; easing.type: Easing.OutQuad }
                        }
                    }
                    onEChanged: if (e === "hecho" && !raiz.quieto_) { ondaAnim.restart(); pop.restart() }
                    Rectangle {
                        id: circulo
                        width: filaPasos.r * 2; height: width; radius: width / 2
                        x: (paso.width - width) / 2; y: px(4)
                        color: paso.e === "hecho" ? raiz.verde : paso.e === "activo" ? "#1C180C"
                             : paso.e === "error" ? "#3A1414" : "transparent"
                        border.width: paso.e === "hecho" ? 0 : px(4)
                        border.color: paso.e === "activo" ? (model.pct >= 0 ? Qt.rgba(0.886, 0.69, 0.31, 0.34) : raiz.oro)
                                    : paso.e === "error" ? "#E5534B"
                                    : Qt.rgba(150 / 255, 165 / 255, 175 / 255, paso.e === "saltado" ? 0.25 : 0.55)
                        Behavior on color { ColorAnimation { duration: 300 } }
                        SequentialAnimation on scale {
                            id: pop; running: false
                            NumberAnimation { to: 1.25; duration: 160; easing.type: Easing.OutQuad }
                            NumberAnimation { to: 1.0; duration: 260; easing.type: Easing.OutBack; easing.overshoot: 1.6 }
                        }
                        Image {
                            anchors.centerIn: parent
                            visible: paso.e === "hecho"
                            width: parent.width * 0.62; height: width
                            source: "image://icono/check/FFFFFF/" + Math.round(width)
                            sourceSize: Qt.size(width * 4, height * 4)
                        }
                        Text {
                            anchors.centerIn: parent
                            visible: paso.e === "error"
                            text: "!"; color: "#FF8A80"; font.family: raiz.familia; font.pixelSize: px(30); font.bold: true
                        }
                    }
                    Shape {                   // el arco alrededor del activo (sin cuenta); quieto
                        opacity: paso.e === "activo" && model.pct < 0 ? 1 : 0
                        Behavior on opacity { NumberAnimation { duration: 200; easing.type: Easing.OutCubic } }
                        visible: opacity > 0.01
                        width: filaPasos.r * 2.8; height: width
                        x: (paso.width - width) / 2; y: filaPasos.r + px(4) - height / 2
                        rotation: -40
                        ShapePath {
                            strokeColor: Qt.rgba(1, 0.92, 0.7, 0.9); strokeWidth: px(3); fillColor: "transparent"
                            capStyle: ShapePath.RoundCap
                            PathAngleArc { centerX: filaPasos.r * 1.4; centerY: filaPasos.r * 1.4
                                radiusX: filaPasos.r * 1.36; radiusY: filaPasos.r * 1.36; startAngle: 0; sweepAngle: 80 }
                        }
                    }
                    Shape {                   // el avance del paso que corre: un aro que se llena (si hay cuenta)
                        id: aro
                        readonly property real meta: paso.e === "activo" && model.pct >= 0 ? model.pct : 0
                        property real visto: meta
                        Behavior on visto { NumberAnimation { duration: 700; easing.type: Easing.OutCubic } }
                        opacity: paso.e === "activo" && model.pct >= 0 ? 1 : 0
                        Behavior on opacity { NumberAnimation { duration: 250; easing.type: Easing.OutCubic } }
                        visible: opacity > 0.01
                        width: filaPasos.r * 2; height: width
                        x: (paso.width - width) / 2; y: px(4)
                        ShapePath {
                            strokeColor: "#FFE3A0"; strokeWidth: px(4); fillColor: "transparent"
                            capStyle: ShapePath.RoundCap
                            PathAngleArc { centerX: filaPasos.r; centerY: filaPasos.r
                                radiusX: filaPasos.r - px(2); radiusY: filaPasos.r - px(2)
                                startAngle: -90; sweepAngle: 360 * Math.max(0.002, Math.min(1, aro.visto)) }
                        }
                    }
                    Text {
                        id: nombrePaso
                        anchors.horizontalCenter: parent.horizontalCenter
                        y: filaPasos.r * 2 + px(20)
                        text: model.nombre
                        font.family: raiz.familia; font.pixelSize: px(30); font.weight: Font.Medium
                        color: paso.e === "activo" ? "#F3D58C" : paso.e === "hecho" ? "#E6EEF0"
                             : paso.e === "error" ? "#FF8A80" : raiz.tenue
                        Behavior on color { ColorAnimation { duration: 300 } }
                    }
                    Text {
                        id: detallePaso
                        anchors.horizontalCenter: parent.horizontalCenter
                        width: paso.width - px(8); horizontalAlignment: Text.AlignHCenter; elide: Text.ElideRight
                        y: nombrePaso.y + px(40)
                        text: model.detalle
                        font.family: raiz.familia; font.pixelSize: px(24); font.weight: Font.DemiBold
                        color: paso.e === "activo" ? "#E9C77A" : paso.e === "error" ? "#FF8A80" : "#B9C6C9"
                        opacity: text ? 1 : 0
                        Behavior on opacity { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
                    }
                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        y: detallePaso.y + px(32)
                        text: paso.e === "activo" && model.desde > 0 ? raiz.reloj(raiz.ahoraMs - model.desde) : model.tiempo
                        font.family: raiz.familia; font.pixelSize: px(22)
                        color: raiz.tenue
                        opacity: text ? 0.95 : 0
                        Behavior on opacity { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
                    }
                }
            }
        }

        // ---- cada version en su tarjeta (columnas segun cuantas: nunca se salen de la pagina)
        Grid {
            id: rejilla
            y: filaPasos.height + px(24)
            width: parent.width
            readonly property int n: Math.max(1, mVers.count)
            columns: n <= 4 ? n : n <= 6 ? 3 : n <= 8 ? 4 : n <= 12 ? 6 : 7
            readonly property real altoT: n > 8 ? px(112) : px(132)
            readonly property real hueco: n > 8 ? px(14) : px(20)
            readonly property real anchoT: (width - (columns - 1) * hueco) / columns
            columnSpacing: hueco; rowSpacing: hueco
            Repeater {
                model: mVers
                TarjetaVersion { width: rejilla.anchoT; height: rejilla.altoT; dato: model; orden: index; compacta: rejilla.n > 8 }
            }
        }
    }

    // ================================================================== CENTRO: el escenario del paso que corre
    Rectangle {
        id: centro
        y: cabeza.height + px(24)
        width: parent.width
        height: Math.max(px(200), abajo.y - y - px(30))
        radius: px(34)
        clip: true
        border.width: 1
        border.color: Qt.rgba(1, 1, 1, 0.10)
        gradient: Gradient {
            GradientStop { position: 0; color: Qt.rgba(20 / 255, 21 / 255, 22 / 255, 0.80) }
            GradientStop { position: 1; color: Qt.rgba(10 / 255, 11 / 255, 12 / 255, 0.88) }
        }
        // el nombre de la escena y su detalle, abajo a la izquierda
        Text {
            z: 5
            x: px(36); anchors.bottom: parent.bottom; anchors.bottomMargin: px(26)
            text: raiz.final !== "" || raiz.escena === "render" ? "" : raiz.detalleActivo
            color: "#F3D58C"; font.family: raiz.familia; font.pixelSize: px(30); font.weight: Font.DemiBold
            style: Text.Outline; styleColor: Qt.rgba(0, 0, 0, 0.35)
        }

        property real anchoFeed: raiz.conFeed ? Math.min(raiz.px(560), width * 0.32) : 0
        Behavior on anchoFeed { NumberAnimation { duration: 520; easing.type: Easing.OutQuint } }
        Item {
            id: escenario
            width: parent.width - centro.anchoFeed; height: parent.height
            EscenaTomas { anchors.fill: parent; clave: "analizar" }
            EscenaIA { anchors.fill: parent; clave: "ia" }
            EscenaArmar { anchors.fill: parent; clave: "armar" }
            EscenaRender { anchors.fill: parent; clave: "render" }
            EscenaMaster { anchors.fill: parent; clave: "master" }
            EscenaRevisar { anchors.fill: parent; clave: "revisar" }
        }
        EscenaFinal { anchors.fill: parent; clave: "final" }
        FeedVivo {
            x: escenario.width; width: centro.anchoFeed; height: parent.height
            opacity: raiz.conFeed ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: 400 } }
        }
        // (2-dic, la persona: «más animaciones al terminar un render») cada video que queda listo se anuncia arriba del
        // escenario: baja, se queda 3 s y se va (una vez por video; nada infinito)
        Rectangle {
            id: avisoListo
            z: 8
            property real baja: -raiz.px(24)
            anchors.horizontalCenter: escenario.horizontalCenter
            y: raiz.px(26) + baja
            height: raiz.px(78); width: filaAviso.implicitWidth + raiz.px(60); radius: height / 2
            color: Qt.rgba(1, 1, 1, 0.96)
            opacity: 0
            visible: opacity > 0.01 && raiz.final === ""
            Row {
                id: filaAviso
                anchors.centerIn: parent
                spacing: raiz.px(18)
                Rectangle {
                    anchors.verticalCenter: parent.verticalCenter
                    width: raiz.px(46); height: width; radius: width / 2; color: "#101214"
                    Image { anchors.centerIn: parent; width: parent.width * 0.6; height: width
                        source: "image://icono/check/FFFFFF/" + Math.round(width); sourceSize: Qt.size(width * 4, height * 4) }
                }
                Text { anchors.verticalCenter: parent.verticalCenter
                    text: raiz.nombreVersion(raiz.recienListo) + " está listo"
                    color: "#101214"; font.family: raiz.familia; font.pixelSize: raiz.px(32); font.weight: Font.Bold }
                Text { anchors.verticalCenter: parent.verticalCenter
                    text: "doble clic en su tarjeta para verlo"
                    color: "#5C666B"; font.family: raiz.familia; font.pixelSize: raiz.px(27) }
            }
            Connections {
                target: raiz
                function onVecesListoChanged() { if (raiz.final === "" && !raiz.quieto_) anunciar.restart() }
            }
            SequentialAnimation {
                id: anunciar
                ParallelAnimation {
                    NumberAnimation { target: avisoListo; property: "opacity"; from: 0; to: 1; duration: 260; easing.type: Easing.OutCubic }
                    NumberAnimation { target: avisoListo; property: "baja"; from: -raiz.px(24); to: 0; duration: 420; easing.type: Easing.OutBack; easing.overshoot: 1.6 }
                }
                PauseAnimation { duration: 3200 }
                ParallelAnimation {
                    NumberAnimation { target: avisoListo; property: "opacity"; to: 0; duration: 320; easing.type: Easing.InCubic }
                    NumberAnimation { target: avisoListo; property: "baja"; to: -raiz.px(14); duration: 320; easing.type: Easing.InCubic }
                }
            }
        }
    }

    // ------------------------------------------------------------------ «Lo que hace ahora» (1.9.43)
    component FeedVivo: Item {
        id: fv
        clip: true
        Rectangle { x: 0; y: raiz.px(30); width: 1; height: parent.height - raiz.px(60); color: Qt.rgba(1, 1, 1, 0.08) }
        Row {
            x: raiz.px(30); y: raiz.px(32); spacing: raiz.px(12)
            Rectangle {                          // el punto que late: esta trabajando
                anchors.verticalCenter: parent.verticalCenter
                width: raiz.px(12); height: width; radius: width / 2; color: raiz.oro
                SequentialAnimation on opacity { running: raiz.vivo && raiz.conFeed; loops: Animation.Infinite
                    NumberAnimation { to: 0.25; duration: 700; easing.type: Easing.InOutSine }
                    NumberAnimation { to: 1; duration: 700; easing.type: Easing.InOutSine } }
            }
            Text { text: "LO QUE HACE AHORA"; color: raiz.oro; font.family: raiz.familia; font.pixelSize: raiz.px(21)
                font.weight: Font.Bold; font.letterSpacing: raiz.px(4) }
        }
        ListView {
            id: lista
            x: raiz.px(24); y: raiz.px(84); width: parent.width - raiz.px(48); height: parent.height - raiz.px(110)
            model: mFeed
            spacing: raiz.px(12)
            interactive: false
            add: Transition { ParallelAnimation {
                NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 380; easing.type: Easing.OutCubic }
                NumberAnimation { property: "x"; from: raiz.px(60); to: 0; duration: 480; easing.type: Easing.OutQuint } } }
            addDisplaced: Transition { NumberAnimation { properties: "y"; duration: 420; easing.type: Easing.OutCubic } }
            removeDisplaced: Transition { NumberAnimation { properties: "y"; duration: 300 } }
            delegate: Rectangle {
                width: lista.width
                height: filaF.implicitHeight + raiz.px(28)
                radius: raiz.px(18)
                readonly property bool primero: index === 0
                color: primero ? Qt.rgba(0.89, 0.69, 0.31, 0.12) : Qt.rgba(1, 1, 1, 0.035)
                border.width: 1; border.color: primero ? Qt.rgba(0.89, 0.69, 0.31, 0.55) : Qt.rgba(1, 1, 1, 0.07)
                opacity: 1 - Math.min(0.55, index * 0.09)
                Behavior on color { ColorAnimation { duration: 400 } }
                Behavior on border.color { ColorAnimation { duration: 400 } }
                Row {
                    id: filaF
                    x: raiz.px(16); anchors.verticalCenter: parent.verticalCenter
                    spacing: raiz.px(14)
                    Rectangle {
                        anchors.verticalCenter: parent.verticalCenter
                        width: raiz.px(46); height: width; radius: width / 2
                        color: primero ? raiz.oro : Qt.rgba(1, 1, 1, 0.08)
                        Behavior on color { ColorAnimation { duration: 400 } }
                        Image { anchors.centerIn: parent; width: parent.width * 0.56; height: width; smooth: true
                            source: "image://icono/" + model.icono + "/" + (primero ? "1A1407" : "E2B04F") + "/" + Math.round(width)
                            sourceSize: Qt.size(width * 3, height * 3) }
                    }
                    Text {
                        anchors.verticalCenter: parent.verticalCenter
                        width: lista.width - raiz.px(16) * 2 - raiz.px(46) - raiz.px(14) - horaF.width - raiz.px(10)
                        text: model.texto; wrapMode: Text.WordWrap; maximumLineCount: 3; elide: Text.ElideRight
                        color: primero ? "#FFFFFF" : "#D9D4CA"; font.family: raiz.familia; font.pixelSize: raiz.px(25)
                        font.weight: primero ? Font.DemiBold : Font.Normal
                    }
                    Text { id: horaF; anchors.verticalCenter: parent.verticalCenter; text: model.hora
                        color: "#8C877E"; font.family: raiz.familia; font.pixelSize: raiz.px(20) }
                }
            }
        }
    }

    // ------------------------------------------------------------------ piezas de las escenas
    // cada escena entra fundiendose y subiendo cuando es la del paso que corre; fuera de ella no corre nada
    component Escena: Item {
        property string clave: ""
        readonly property bool activa: raiz.escena === clave
        readonly property bool corre: activa && raiz.vivo
        opacity: activa ? 1 : 0
        visible: opacity > 0.01
        Behavior on opacity { NumberAnimation { duration: 450; easing.type: Easing.OutCubic } }
        transform: Translate { y: activa ? 0 : raiz.px(26)
            Behavior on y { NumberAnimation { duration: 520; easing.type: Easing.OutQuint } } }
    }

    // una toma: la miniatura real (o una tarjeta del color de su momento)
    component Toma: Rectangle {
        property int i: 0
        radius: raiz.px(14)
        clip: true
        color: "#1A1C1E"
        border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.10)
        Rectangle {
            anchors.fill: parent; visible: !foto.visible
            gradient: Gradient {
                GradientStop { position: 0; color: Qt.rgba(1, 1, 1, 0.10) }
                GradientStop { position: 1; color: Qt.rgba(0, 0, 0, 0.25) }
            }
        }
        Image {
            id: foto
            anchors.fill: parent
            visible: raiz.fotos.length > 0 && status === Image.Ready
            source: raiz.fotos.length > 0 ? raiz.fotos[parent.i % raiz.fotos.length] : ""
            fillMode: Image.PreserveAspectCrop
            asynchronous: true; cache: true
            sourceSize.width: raiz.px(320)
        }
    }

    // ---- ANALIZAR: TU material (miniaturas reales de lo soltado, en Python _fotos_trabajo); lo ya revisado queda
    // palomeado segun el avance REAL del paso («37 de 90»), y la franja de luz se queda donde va el analisis
    component EscenaTomas: Escena {
        id: es
        readonly property int cols: raiz.conFeed ? 6 : 8
        // (1.9.43) tu día por momentos, cuando el análisis lo cuenta («MAQUILLAJE 48 fotos | 8 videos…»)
        readonly property var mo: raiz.eventos.momentos || null
        property real arriba: mo ? raiz.px(190) : 0
        Behavior on arriba { NumberAnimation { duration: 520; easing.type: Easing.OutQuint } }
        readonly property int filas: Math.max(1, Math.min(3, Math.floor((height - raiz.px(110) - arriba) / raiz.px(170))))
        readonly property int n: cols * filas
        readonly property real hueco: raiz.px(16)
        readonly property real tw: (width - raiz.px(72) - (cols - 1) * hueco) / cols
        readonly property real th: Math.min(tw * 9 / 16, (height - raiz.px(110) - arriba - (filas - 1) * hueco) / filas)
        // cuantas van: el avance real (sin cuenta: ninguna palomeada; con el día ya contado, todas)
        readonly property real hechas: mo ? n : (raiz.eventos.analiza ? raiz.eventos.analiza.n / Math.max(1, raiz.eventos.analiza.total) * n
                                                 : raiz.pctActivo >= 0 ? raiz.pctActivo * n : 0)
        Row {
            id: dia
            x: raiz.px(36); y: raiz.px(30)
            width: es.width - raiz.px(72)
            spacing: raiz.px(18)
            visible: !!es.mo
            opacity: es.mo ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: 500 } }
            readonly property var claves: ["MAQUILLAJE", "IGLESIA", "FIESTA"].filter(function (k) { return es.mo && es.mo[k] })
            readonly property real totalMin: claves.reduce(function (a, k) { return a + (es.mo[k].min || 0) }, 0)
            Repeater {
                model: dia.claves
                Rectangle {
                    id: tm
                    readonly property var d: es.mo[modelData]
                    readonly property color tono: ({ "MAQUILLAJE": "#B48CF2", "IGLESIA": "#4FD39A", "FIESTA": "#F28CB8" })[modelData]
                    readonly property string hora: (raiz.eventos.horas || {})[modelData] || ""
                    width: (dia.width - dia.spacing * (dia.claves.length - 1)) / Math.max(1, dia.claves.length)
                    height: raiz.px(150); radius: raiz.px(20)
                    color: Qt.rgba(1, 1, 1, 0.04); border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.09)
                    // entra escalonada y los números cuentan hasta lo real
                    property real k: 0
                    Component.onCompleted: entraTm.start()
                    SequentialAnimation { id: entraTm
                        PauseAnimation { duration: index * 140 }
                        NumberAnimation { target: tm; property: "k"; from: 0; to: 1; duration: 900; easing.type: Easing.OutCubic } }
                    opacity: Math.min(1, k * 2)
                    transform: Translate { y: (1 - Math.min(1, tm.k * 1.6)) * raiz.px(24) }
                    Row {
                        x: raiz.px(22); y: raiz.px(20); spacing: raiz.px(12)
                        Rectangle { anchors.verticalCenter: parent.verticalCenter; width: raiz.px(14); height: width; radius: width / 2; color: tm.tono }
                        Text { text: modelData.charAt(0) + modelData.slice(1).toLowerCase(); color: "#FFFFFF"
                            font.family: raiz.familia; font.pixelSize: raiz.px(28); font.weight: Font.Bold }
                        Text { anchors.verticalCenter: parent.verticalCenter; visible: tm.hora !== ""; text: "desde " + tm.hora
                            color: "#9C978E"; font.family: raiz.familia; font.pixelSize: raiz.px(21) }
                    }
                    Text {
                        x: raiz.px(22); y: raiz.px(62)
                        text: Math.round(tm.d.fotos * tm.k) + " fotos  ·  " + Math.round(tm.d.videos * tm.k) + " videos" +
                              (tm.d.dron ? "  ·  " + tm.d.dron + " dron" : "")
                        color: "#D9D4CA"; font.family: raiz.familia; font.pixelSize: raiz.px(24)
                    }
                    // cuánto video tiene ese momento, comparado con todo el día
                    Rectangle {
                        x: raiz.px(22); y: tm.height - raiz.px(36); width: tm.width - raiz.px(44); height: raiz.px(8)
                        radius: height / 2; color: Qt.rgba(1, 1, 1, 0.08)
                        Rectangle { height: parent.height; radius: height / 2; color: tm.tono
                            width: parent.width * tm.k * (dia.totalMin > 0 ? tm.d.min / dia.totalMin : 0) }
                    }
                    Text { anchors.right: parent.right; anchors.rightMargin: raiz.px(22); y: tm.height - raiz.px(66)
                        text: (tm.d.min * tm.k).toFixed(1).replace(".", ",") + " min de video"
                        color: "#9C978E"; font.family: raiz.familia; font.pixelSize: raiz.px(20) }
                }
            }
        }
        // (2-dic) el archivo que el análisis revisa de verdad, con su cuenta; entra con un pequeño salto al cambiar
        readonly property var an: raiz.eventos.analiza || null
        Row {
            z: 3
            visible: !!es.an
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.bottom: parent.bottom; anchors.bottomMargin: raiz.px(24)
            spacing: raiz.px(14)
            Rectangle { anchors.verticalCenter: parent.verticalCenter; width: raiz.px(14); height: width; radius: width / 2
                color: raiz.oro }
            Text {
                id: archivoAn
                text: es.an ? "Revisando " + es.an.archivo + "  ·  " + es.an.n + " de " + es.an.total : ""
                color: "#F1F5F6"; font.family: raiz.familia; font.pixelSize: raiz.px(28); font.weight: Font.DemiBold
                onTextChanged: if (!raiz.quieto_) saltoAn.restart()
                transform: Translate { id: anY; y: 0 }
                NumberAnimation { id: saltoAn; target: anY; property: "y"; from: raiz.px(8); to: 0; duration: 260; easing.type: Easing.OutCubic }
            }
        }
        Item {
            id: rej
            x: raiz.px(36); y: es.arriba + (es.height - es.arriba - height) / 2 - raiz.px(20)
            width: es.width - raiz.px(72); height: es.filas * es.th + (es.filas - 1) * es.hueco
            Repeater {
                model: es.n
                Toma {
                    i: index
                    readonly property bool vista: index < Math.floor(es.hechas)
                    readonly property bool ahora: raiz.pctActivo >= 0 && index === Math.floor(es.hechas)
                    x: (index % es.cols) * (es.tw + es.hueco); y: Math.floor(index / es.cols) * (es.th + es.hueco)
                    width: es.tw; height: es.th
                    border.width: ahora ? raiz.px(3) : (vista ? raiz.px(2) : 1)
                    border.color: ahora ? raiz.oro : (vista ? Qt.rgba(1, 1, 1, 0.75) : Qt.rgba(1, 1, 1, 0.10))
                    scale: ahora ? 1.04 : (vista ? 1 : 0.96)
                    opacity: vista || ahora ? 1 : 0.5
                    Behavior on scale { NumberAnimation { duration: 320; easing.type: Easing.OutCubic } }
                    Behavior on opacity { NumberAnimation { duration: 320; easing.type: Easing.OutCubic } }
                    z: ahora ? 2 : 1
                    Rectangle {
                        anchors.right: parent.right; anchors.top: parent.top; anchors.margins: raiz.px(8)
                        width: raiz.px(30); height: width; radius: width / 2
                        color: "#F4F5F5"
                        scale: parent.vista ? 1 : 0
                        Behavior on scale { NumberAnimation { duration: 260; easing.type: Easing.OutBack; easing.overshoot: 1.8 } }
                        Image { anchors.centerIn: parent; width: parent.width * 0.64; height: width
                            source: "image://icono/check/0B0D0E/" + Math.round(width); sourceSize: Qt.size(width * 4, height * 4) }
                    }
                }
            }
        }
    }

    // ---- LA IA: (1.9.36, la persona: «incoherencias y no datos reales») la toma que la IA está mirando DE VERDAD (la
    // línea «IA 10/57 X.MP4: lo que vio» del análisis) con lo que dijo, y cuántas van; sin la IA en el análisis
    // (material ya visto), lo que hace ahora (personas, oído) sobre la tira de tus tomas. Nada se mueve solo.
    component EscenaIA: Escena {
        id: ei
        readonly property var ia: raiz.eventos.ia || null
        // la miniatura de esa toma si está en la muestra; si no, la que toca por su número
        readonly property string foto: ia ? (raiz.fotoDe(ia.archivo) || (raiz.fotos.length ? raiz.fotos[ia.n % raiz.fotos.length] : "")) : ""
        // (2-dic, la persona: «que tenga animación de lo que realmente está haciendo por cada material») cada archivo
        // que la IA termina de mirar baja a una tira con lo que vio (las 6 últimas; entra desde la izquierda y las demás
        // se corren). Sale de las líneas reales «IA n/N ARCHIVO: …» / «IA detalle n/N …»: nada inventado
        ListModel { id: historial }
        property string _ultimoArchivo: ""
        onIaChanged: {
            if (!ia || !ia.archivo || ia.archivo === _ultimoArchivo) return
            _ultimoArchivo = ia.archivo
            historial.insert(0, { "foto": ei.foto, "archivo": ia.archivo, "texto": ia.texto || "" })
            while (historial.count > 6) historial.remove(historial.count - 1)
        }
        // lo que ocupa la tira abajo (con la ventana baja, la foto se achica para que nada se tape)
        readonly property real altoTira: historial.count ? tira.height + raiz.px(40) : 0
        Row {
            anchors.centerIn: parent
            anchors.verticalCenterOffset: -ei.altoTira / 2 - raiz.px(10)
            Behavior on anchors.verticalCenterOffset { NumberAnimation { duration: 420; easing.type: Easing.OutCubic } }
            spacing: raiz.px(48)
            Rectangle {
                id: marcoIA
                width: Math.max(raiz.px(200), Math.min(raiz.px(620), ei.width * 0.46, (ei.height - ei.altoTira - raiz.px(60)) * 16 / 9))
                height: Math.round(width * 9 / 16)
                Behavior on width { NumberAnimation { duration: 420; easing.type: Easing.OutCubic } }
                radius: raiz.px(20); clip: true; color: "#141516"
                border.width: raiz.px(3); border.color: raiz.oro
                Image { id: imgIA; anchors.fill: parent; anchors.margins: raiz.px(3); fillMode: Image.PreserveAspectCrop
                    asynchronous: true; sourceSize.width: 640; source: ei.foto || (raiz.fotos.length ? raiz.fotos[0] : "")
                    opacity: status === Image.Ready ? 1 : 0
                    Behavior on opacity { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } } }
                // las esquinas del visor
                Repeater {
                    model: 4
                    Item {
                        readonly property bool der: index % 2 === 1
                        readonly property bool baj: index > 1
                        x: der ? marcoIA.width - width - raiz.px(14) : raiz.px(14); y: baj ? marcoIA.height - height - raiz.px(14) : raiz.px(14)
                        width: raiz.px(34); height: width
                        Rectangle { x: parent.der ? parent.width - width : 0; y: parent.baj ? parent.height - height : 0
                            width: parent.width; height: raiz.px(4); radius: height / 2; color: "#FFFFFF" }
                        Rectangle { x: parent.der ? parent.width - width : 0; y: parent.baj ? parent.height - height : 0
                            width: raiz.px(4); height: parent.height; radius: width / 2; color: "#FFFFFF" }
                    }
                }
                // cada toma nueva entra con un pequeño destello (solo cuando cambia de verdad)
                Rectangle { id: flashIA; anchors.fill: parent; color: "white"; opacity: 0; radius: parent.radius }
                // el barrido: una luz baja por la toma nueva una vez (la IA «la lee»), por fraccion del alto
                property real barre: 0
                Rectangle {
                    visible: marcoIA.barre > 0.001 && marcoIA.barre < 0.999
                    width: parent.width; height: Math.max(raiz.px(40), parent.height * 0.22)
                    y: -height + marcoIA.barre * (parent.height + height)
                    gradient: Gradient {
                        GradientStop { position: 0; color: Qt.rgba(226 / 255, 176 / 255, 79 / 255, 0) }
                        GradientStop { position: 0.85; color: Qt.rgba(246 / 255, 210 / 255, 122 / 255, 0.30) }
                        GradientStop { position: 1; color: Qt.rgba(1, 1, 1, 0.85) } }
                }
                NumberAnimation { id: barrido; target: marcoIA; property: "barre"; from: 0; to: 1; duration: 650; easing.type: Easing.InOutCubic }
                Connections { target: ei; function onFotoChanged() { if (!raiz.quieto_) { pulsoIA.restart(); barrido.restart() } } }
                NumberAnimation { id: pulsoIA; target: flashIA; property: "opacity"; from: 0.25; to: 0; duration: 420; easing.type: Easing.OutCubic }
            }
            Column {
                anchors.verticalCenter: parent.verticalCenter
                width: Math.min(raiz.px(640), ei.width * 0.42)
                spacing: raiz.px(14)
                Text { text: ei.ia ? "La IA mira · " + ei.ia.n + " de " + ei.ia.total : "Revisando tus tomas"
                    color: raiz.oro; font.family: raiz.familia; font.pixelSize: raiz.px(26); font.weight: Font.DemiBold
                    font.letterSpacing: raiz.px(2) }
                Text { width: parent.width; elide: Text.ElideMiddle
                    text: ei.ia ? ei.ia.archivo : (raiz.ahora || "")
                    color: "#F7FAFA"; font.family: raiz.familia; font.pixelSize: raiz.px(40); font.weight: Font.Bold }
                Text { width: parent.width; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight
                    visible: !!ei.ia && !!ei.ia.texto
                    text: ei.ia ? "«" + ei.ia.texto + "»" : ""
                    color: "#C9D2D5"; font.family: raiz.familia; font.pixelSize: raiz.px(30); font.italic: true }
                // la barra de cuántas van (real)
                Rectangle {
                    visible: !!ei.ia
                    width: parent.width; height: raiz.px(8); radius: height / 2; color: Qt.rgba(1, 1, 1, 0.12)
                    Rectangle { height: parent.height; radius: height / 2; color: "#F4F5F5"
                        width: ei.ia ? parent.width * Math.min(1, ei.ia.n / Math.max(1, ei.ia.total)) : 0
                        Behavior on width { NumberAnimation { duration: 500; easing.type: Easing.OutCubic } } }
                }
            }
        }
        // la tira de lo ya mirado
        ListView {
            id: tira
            anchors.bottom: parent.bottom; anchors.bottomMargin: raiz.px(64)
            anchors.horizontalCenter: parent.horizontalCenter
            readonly property real anchoT: ei.height < raiz.px(560) ? raiz.px(170) : raiz.px(230)
            width: Math.min(ei.width - raiz.px(72), 6 * anchoT + 5 * raiz.px(16))
            height: Math.round(anchoT * 9 / 16) + raiz.px(34)
            orientation: ListView.Horizontal
            spacing: raiz.px(16)
            interactive: false
            clip: true
            model: historial
            add: Transition { ParallelAnimation {
                NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 320; easing.type: Easing.OutCubic }
                NumberAnimation { property: "scale"; from: 0.85; to: 1; duration: 380; easing.type: Easing.OutBack; easing.overshoot: 1.6 } } }
            displaced: Transition { NumberAnimation { property: "x"; duration: 380; easing.type: Easing.OutCubic } }
            remove: Transition { NumberAnimation { property: "opacity"; to: 0; duration: 200 } }
            delegate: Column {
                width: tira.anchoT
                spacing: raiz.px(8)
                Rectangle {
                    width: parent.width; height: Math.round(width * 9 / 16); radius: raiz.px(12); clip: true
                    color: "#141516"; border.width: 1; border.color: index === 0 ? raiz.oro : Qt.rgba(1, 1, 1, 0.14)
                    Image { anchors.fill: parent; anchors.margins: 1; fillMode: Image.PreserveAspectCrop; asynchronous: true
                        sourceSize.width: 320; source: model.foto }
                    Rectangle {               // la palomita: ya la miró
                        anchors.right: parent.right; anchors.top: parent.top; anchors.margins: raiz.px(6)
                        width: raiz.px(26); height: width; radius: width / 2; color: "#F4F5F5"
                        Image { anchors.centerIn: parent; width: parent.width * 0.64; height: width
                            source: "image://icono/check/0B0D0E/" + Math.round(width); sourceSize: Qt.size(width * 4, height * 4) }
                    }
                }
                Text { width: parent.width; elide: Text.ElideRight; text: model.texto || model.archivo
                    color: index === 0 ? "#F3D58C" : "#9DB0B6"; font.family: raiz.familia; font.pixelSize: raiz.px(19) }
            }
        }
    }

    // ---- ARMAR: (1.9.36) tus tomas entran en la línea al ritmo del avance REAL del paso; a la derecha, cada versión ya
    // armada con sus clips de verdad («15 min · 217 clips») y la que se arma ahora
    component EscenaArmar: Escena {
        id: ea
        readonly property int n: Math.max(1, Math.min(12, raiz.fotos.length || 12))
        property real f: raiz.pctActivo >= 0 ? raiz.pctActivo : 0
        Behavior on f { NumberAnimation { duration: 900; easing.type: Easing.OutCubic } }
        readonly property real anchoLinea: ea.width * 0.58
        Item {
            id: lineaA
            x: raiz.px(40); anchors.verticalCenter: parent.verticalCenter
            width: ea.anchoLinea; height: raiz.px(170)
            Rectangle { anchors.fill: parent; radius: raiz.px(16); color: Qt.rgba(1, 1, 1, 0.03); border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.07) }
            Row {
                x: raiz.px(12); anchors.verticalCenter: parent.verticalCenter
                spacing: raiz.px(6)
                Repeater {
                    model: ea.n
                    Toma {
                        i: index
                        readonly property bool dentro: index < Math.round(ea.f * ea.n)
                        width: (lineaA.width - raiz.px(24) - (ea.n - 1) * raiz.px(6)) / ea.n; height: lineaA.height - raiz.px(40)
                        radius: raiz.px(8)
                        opacity: dentro ? 1 : 0.12
                        scale: dentro ? 1 : 0.92
                        Behavior on opacity { NumberAnimation { duration: 380; easing.type: Easing.OutCubic } }
                        Behavior on scale { NumberAnimation { duration: 380; easing.type: Easing.OutBack; easing.overshoot: 1.4 } }
                    }
                }
            }
            // el cabezal, donde va el armado de verdad
            Rectangle {
                x: raiz.px(12) + Math.min(1, ea.f) * (lineaA.width - raiz.px(24)); y: -raiz.px(16)
                width: raiz.px(3); height: lineaA.height + raiz.px(32); color: "#FF5F57"
                Rectangle { anchors.horizontalCenter: parent.horizontalCenter; width: raiz.px(18); height: raiz.px(14); radius: raiz.px(4); color: "#FF5F57" }
            }
        }
        Column {
            x: lineaA.x + lineaA.width + raiz.px(44); anchors.verticalCenter: parent.verticalCenter
            width: ea.width - x - raiz.px(40)
            spacing: raiz.px(12)
            Text { width: parent.width; elide: Text.ElideRight; text: raiz.ahora || "Armando en DaVinci"
                color: "#F7FAFA"; font.family: raiz.familia; font.pixelSize: raiz.px(32); font.weight: Font.DemiBold }
            Repeater {
                model: raiz.eventos.armadas || []
                Row {
                    spacing: raiz.px(12)
                    Rectangle { anchors.verticalCenter: parent.verticalCenter; width: raiz.px(30); height: width; radius: width / 2; color: "#F4F5F5"
                        Image { anchors.centerIn: parent; width: parent.width * 0.62; height: width
                            source: "image://icono/check/0B0D0E/" + Math.round(width); sourceSize: Qt.size(width * 4, height * 4) } }
                    Text { anchors.verticalCenter: parent.verticalCenter; text: modelData.nombre + "  ·  " + modelData.clips + " clips"
                        color: "#C9D2D5"; font.family: raiz.familia; font.pixelSize: raiz.px(28) }
                }
            }
        }
    }

    // ---- RENDERIZAR: la pelicula pasa por la lente; a la derecha, el video que sale y su %
    component EscenaRender: Escena {
        id: er
        readonly property real cuadro: Math.min(raiz.px(250), (height - raiz.px(120)) * 16 / 9 * 0.55)
        readonly property real alto: cuadro * 9 / 16
        // la cinta corre lo que avanza el render (un cuadro por cada 4 %)
        property real f: (raiz.versionRender ? (raiz.versionRender.pct || 0) : 0) * 25
        Behavior on f { NumberAnimation { duration: 900; easing.type: Easing.OutCubic } }
        Item {
            id: cinta
            x: raiz.px(36); width: er.width * 0.62 - raiz.px(36)
            anchors.verticalCenter: parent.verticalCenter
            height: er.alto + raiz.px(56)
            clip: true
            Rectangle { anchors.fill: parent; radius: raiz.px(14); color: Qt.rgba(0, 0, 0, 0.45) }
            // perforaciones
            Repeater {
                model: 2
                Row {
                    y: index === 0 ? raiz.px(8) : cinta.height - raiz.px(20)
                    x: -(er.f % 1) * raiz.px(44)
                    spacing: raiz.px(22)
                    Repeater { model: Math.ceil(cinta.width / raiz.px(44)) + 2
                        Rectangle { width: raiz.px(22); height: raiz.px(12); radius: raiz.px(3); color: Qt.rgba(1, 1, 1, 0.22) } }
                }
            }
            Row {
                y: raiz.px(28)
                x: -(er.f % 1) * (er.cuadro + raiz.px(14))
                spacing: raiz.px(14)
                Repeater {
                    model: Math.ceil(cinta.width / (er.cuadro + raiz.px(14))) + 2
                    Toma { i: index * 2 + 1; width: er.cuadro; height: er.alto; radius: raiz.px(6) }
                }
            }
            // la lente: lo que pasa por ella sale terminado (mas brillo)
            Rectangle {
                anchors.horizontalCenter: parent.horizontalCenter
                y: raiz.px(18); width: er.cuadro + raiz.px(24); height: er.alto + raiz.px(20)
                color: "transparent"; radius: raiz.px(10)
                border.width: raiz.px(4); border.color: raiz.verdeVivo
                Rectangle { anchors.fill: parent; anchors.margins: raiz.px(4); radius: parent.radius
                    color: Qt.rgba(1, 1, 1, 0.12) }
            }
        }
        Column {
            x: er.width * 0.64; width: er.width * 0.34
            anchors.verticalCenter: parent.verticalCenter
            spacing: raiz.px(10)
            // (2-dic, VISTO: entre un video y el siguiente salia «Preparando el r…» cortado y 0 %) el que acaba de salir
            Text { text: raiz.versionRender ? raiz.nombreVersion(raiz.versionRender.etq)
                         : raiz.recienListo ? raiz.nombreVersion(raiz.recienListo) + " listo" : "Preparando…"
                width: parent.width; elide: Text.ElideRight
                color: "#F1F5F6"; font.family: raiz.familia; font.pixelSize: Math.min(raiz.px(44), er.height * 0.14); font.weight: Font.Bold }
            Text {
                property real visto: raiz.versionRender ? (raiz.versionRender.pct || 0) : raiz.recienListo ? 1 : 0
                Behavior on visto { NumberAnimation { duration: 900; easing.type: Easing.OutCubic } }
                text: Math.round(visto * 100) + "%"
                color: raiz.verdeVivo; font.family: raiz.familia; font.pixelSize: Math.min(raiz.px(110), er.height * 0.34); font.weight: Font.Bold
            }
            Text { text: raiz.versionRender && raiz.versionRender.detalle ? raiz.versionRender.detalle : "H.265 · audio a -14 LUFS"
                width: parent.width; elide: Text.ElideRight
                color: raiz.tenue; font.family: raiz.familia; font.pixelSize: Math.min(raiz.px(28), er.height * 0.1) }
        }
    }

    // ---- MASTERIZAR: (1.9.36) el audio de VERDAD: la aguja va del volumen que traía el video al de la entrega
    // («antes -18,1 LUFS -> ahora -14,0»), una vez, cuando llega la medida
    component EscenaMaster: Escena {
        id: em
        readonly property var m: raiz.eventos.master || null
        Item {
            id: medidor
            anchors.centerIn: parent; anchors.verticalCenterOffset: -raiz.px(20)
            width: Math.min(raiz.px(640), em.width * 0.6, (em.height - raiz.px(60)) / 0.8); height: width * 0.8
            readonly property real cy: width * 0.52
            property real aguja: em.m ? em.m.ahora : -24
            NumberAnimation { id: agujaAnim; target: medidor; property: "aguja"; duration: 1400; easing.type: Easing.OutCubic }
            Connections { target: em; function onMChanged() { if (em.m && !raiz.quieto_) {
                agujaAnim.from = em.m.antes; agujaAnim.to = em.m.ahora; agujaAnim.restart() } } }
            readonly property real ang: 180 + (Math.max(-30, Math.min(0, aguja)) + 30) / 30 * 180
            Shape {
                anchors.fill: parent
                ShapePath { strokeColor: Qt.rgba(1, 1, 1, 0.14); strokeWidth: raiz.px(18); fillColor: "transparent"; capStyle: ShapePath.RoundCap
                    PathAngleArc { centerX: medidor.width / 2; centerY: medidor.cy; radiusX: medidor.width / 2 - raiz.px(20); radiusY: radiusX; startAngle: 180; sweepAngle: 180 } }
                ShapePath { strokeColor: "#F4F5F5"; strokeWidth: raiz.px(18); fillColor: "transparent"; capStyle: ShapePath.RoundCap
                    PathAngleArc { centerX: medidor.width / 2; centerY: medidor.cy; radiusX: medidor.width / 2 - raiz.px(20); radiusY: radiusX; startAngle: 180 + 15 / 30 * 180; sweepAngle: 2 / 30 * 180 } }
            }
            Rectangle {
                x: medidor.width / 2 - width / 2; y: medidor.cy - height
                width: raiz.px(6); height: medidor.width / 2 - raiz.px(40); radius: width / 2; color: "#F7FAFA"
                transformOrigin: Item.Bottom; rotation: medidor.ang - 270
            }
            Rectangle { x: medidor.width / 2 - width / 2; y: medidor.cy - height / 2; width: raiz.px(26); height: width; radius: width / 2; color: raiz.oro }
            Text { id: lufs; anchors.horizontalCenter: parent.horizontalCenter; y: medidor.cy + raiz.px(24)
                text: em.m ? (em.m.antes.toFixed(1) + "  →  " + em.m.ahora.toFixed(1) + " LUFS").replace(/\./g, ",") : "Midiendo el audio…"
                color: "#F7FAFA"; font.family: raiz.familia; font.pixelSize: Math.min(raiz.px(46), medidor.width * 0.08); font.weight: Font.Bold }
            Text { anchors.horizontalCenter: parent.horizontalCenter; y: lufs.y + lufs.height + raiz.px(6)
                width: medidor.width; horizontalAlignment: Text.AlignHCenter; elide: Text.ElideMiddle
                text: em.m ? em.m.archivo + "  ·  meta -14 (YouTube e Instagram)" : "meta: -14 LUFS (YouTube e Instagram)"
                color: raiz.tenue; font.family: raiz.familia; font.pixelSize: raiz.px(24) }
        }
    }

    // ---- REVISAR: (1.9.36) cada revisión que de verdad se hizo al video terminado, en renglones que entran al llegar:
    // la imagen, el audio, las tomas al revés, la IA y «listo en su carpeta»
    component EscenaRevisar: Escena {
        id: ev
        Column {
            anchors.centerIn: parent
            width: Math.min(raiz.px(1200), ev.width - raiz.px(80))
            spacing: raiz.px(14)
            Text { visible: !(raiz.eventos.revisiones || []).length; text: "Revisando el video terminado…"
                anchors.horizontalCenter: parent.horizontalCenter
                color: "#C9D2D5"; font.family: raiz.familia; font.pixelSize: raiz.px(32) }
            Repeater {
                model: raiz.eventos.revisiones || []
                Row {
                    id: filaR
                    spacing: raiz.px(18)
                    opacity: 0
                    Component.onCompleted: entraR.start()
                    NumberAnimation { id: entraR; target: filaR; property: "opacity"; to: 1; duration: 320; easing.type: Easing.OutCubic }
                    Rectangle { anchors.verticalCenter: parent.verticalCenter; width: raiz.px(36); height: width; radius: width / 2
                        color: modelData.ok ? "#F4F5F5" : Qt.rgba(226 / 255, 176 / 255, 79 / 255, 0.9)
                        Image { anchors.centerIn: parent; width: parent.width * 0.6; height: width
                            source: modelData.ok ? "image://icono/check/0B0D0E/" + Math.round(width) : "image://icono/aviso/1B1405/" + Math.round(width)
                            sourceSize: Qt.size(width * 4, height * 4) } }
                    Text { anchors.verticalCenter: parent.verticalCenter; width: ev.width * 0.8; elide: Text.ElideRight
                        text: modelData.texto; color: modelData.ok ? "#E6EEF0" : "#F3D58C"
                        font.family: raiz.familia; font.pixelSize: raiz.px(28) }
                }
            }
            HojasRevisar { anchors.horizontalCenter: parent.horizontalCenter; alto: Math.min(raiz.px(240), ev.height * 0.3) }
        }
    }

    // ---- EL FINAL: la palomita con ondas (o la cruz si se detuvo)
    component EscenaFinal: Escena {
        id: ef
        readonly property bool bien: raiz.final === "ok" || raiz.final === "aviso"
        readonly property color tono: raiz.final === "ok" ? raiz.verdeVivo : raiz.final === "aviso" ? raiz.oro : "#E5534B"
        Repeater {
            model: 3
            Rectangle {
                anchors.centerIn: sello
                width: sello.width; height: width; radius: width / 2
                color: "transparent"; border.width: raiz.px(4); border.color: ef.tono
                property real s: 0
                // (2-dic, VISTO: las ondas crecian hasta tapar el texto de abajo) mas cortas
                scale: 1 + s * 1.15
                opacity: (1 - s) * 0.7
                visible: s > 0.001 && s < 0.999
                SequentialAnimation on s { running: ef.corre; loops: 1
                    PauseAnimation { duration: index * 600 }
                    NumberAnimation { from: 0; to: 1; duration: 1800; easing.type: Easing.OutCubic } }
            }
        }
        // (2-dic, la persona: «más animaciones al terminar un render») chispas que salen del sello una vez
        Item {
            id: chispas
            anchors.centerIn: sello
            width: 1; height: 1
            visible: ef.bien && s > 0.001 && s < 0.999
            property real s: 0
            SequentialAnimation on s { running: ef.corre && ef.bien; loops: 1
                PauseAnimation { duration: 180 }
                NumberAnimation { from: 0; to: 1; duration: 1300; easing.type: Easing.OutCubic } }
            Repeater {
                model: 16
                Rectangle {
                    readonly property real a: index / 16 * 2 * Math.PI + (index % 2) * 0.18
                    readonly property real r: sello.width * (0.55 + (index % 3) * 0.16) * (0.6 + chispas.s * 0.9)
                    width: raiz.px(index % 4 === 0 ? 12 : 7); height: width; radius: width / 2
                    x: r * Math.cos(a) - width / 2
                    y: r * Math.sin(a) - height / 2
                    color: index % 3 === 0 ? raiz.oro : "#FFFFFF"
                    opacity: (1 - chispas.s) * (index % 2 ? 0.75 : 1)
                    scale: 1 - chispas.s * 0.5
                }
            }
        }
        Rectangle {
            id: sello
            anchors.centerIn: parent
            anchors.verticalCenterOffset: -raiz.px(46)
            width: Math.min(raiz.px(190), ef.height * 0.42); height: width; radius: width / 2
            color: ef.tono
            scale: ef.activa ? 1 : 0.3
            Behavior on scale { NumberAnimation { duration: 520; easing.type: Easing.OutBack; easing.overshoot: 1.7 } }
            rotation: ef.activa ? 0 : -90
            Behavior on rotation { NumberAnimation { duration: 620; easing.type: Easing.OutBack; easing.overshoot: 1.4 } }
            Image {
                anchors.centerIn: parent
                width: parent.width * 0.56; height: width
                source: ef.bien ? "image://icono/check/04150D/" + Math.round(width) : "image://icono/x/FFFFFF/" + Math.round(width)
                sourceSize: Qt.size(width * 4, height * 4)
            }
        }
        Column {
            id: pieFinal
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.top: sello.bottom; anchors.topMargin: Math.min(raiz.px(34), ef.height * 0.05)
            spacing: Math.min(raiz.px(20), ef.height * 0.03)
            opacity: ef.activa ? 1 : 0
            Behavior on opacity { SequentialAnimation { PauseAnimation { duration: 300 }
                NumberAnimation { duration: 420; easing.type: Easing.OutCubic } } }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: raiz.final === "ok" ? "Con audio a -14 LUFS, en tu carpeta del evento" : raiz.finalTexto
                width: Math.min(implicitWidth, ef.width - raiz.px(80)); horizontalAlignment: Text.AlignHCenter; elide: Text.ElideRight
                color: "#DDE6E8"; font.family: raiz.familia; font.pixelSize: raiz.px(32)
            }
            // (2-dic) como verlos: doble clic en la tarjeta de cada video, o la carpeta entera
            Row {
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: raiz.px(22)
                visible: ef.bien
                Rectangle {
                    id: pildoraCarpeta
                    anchors.verticalCenter: parent.verticalCenter
                    width: filaCarpeta.implicitWidth + raiz.px(52); height: raiz.px(64); radius: height / 2
                    color: zonaCarpeta.containsMouse ? Qt.rgba(1, 1, 1, 0.16) : Qt.rgba(1, 1, 1, 0.08)
                    border.width: 1; border.color: Qt.rgba(1, 1, 1, zonaCarpeta.containsMouse ? 0.55 : 0.22)
                    Behavior on color { ColorAnimation { duration: 180 } }
                    Behavior on border.color { ColorAnimation { duration: 180 } }
                    scale: zonaCarpeta.pressed ? 0.95 : zonaCarpeta.containsMouse ? 1.04 : 1
                    Behavior on scale { NumberAnimation { duration: zonaCarpeta.pressed ? 90 : 260; easing.type: zonaCarpeta.pressed ? Easing.OutQuad : Easing.OutBack; easing.overshoot: 2.2 } }
                    Row {
                        id: filaCarpeta
                        anchors.centerIn: parent
                        spacing: raiz.px(12)
                        Image { anchors.verticalCenter: parent.verticalCenter; width: raiz.px(32); height: width
                            source: "image://icono/carpeta/F1F5F6/" + Math.round(width); sourceSize: Qt.size(width * 4, height * 4) }
                        Text { anchors.verticalCenter: parent.verticalCenter; text: "Abrir carpeta"
                            color: "#F1F5F6"; font.family: raiz.familia; font.pixelSize: raiz.px(28); font.weight: Font.DemiBold }
                    }
                    MouseArea { id: zonaCarpeta; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                        onClicked: raiz.abrirCarpeta() }
                }
                Text { anchors.verticalCenter: parent.verticalCenter
                    text: "o doble clic en un video para verlo"
                    color: raiz.tenue; font.family: raiz.familia; font.pixelSize: raiz.px(27) }
            }
        }
        HojasRevisar { anchors.horizontalCenter: parent.horizontalCenter; anchors.bottom: parent.bottom
            anchors.bottomMargin: raiz.px(28); alto: Math.min(raiz.px(200), ef.height * 0.24) }
    }

    // (1.9.38, «revisión final más estricta») la hoja con el cuadro de cada aviso de la IA (revision_ia.hoja_revisar),
    // por video: se abre con un clic. Solo si la IA encontró algo.
    component HojasRevisar: Row {
        id: hr
        property real alto: raiz.px(220)
        readonly property var hojas: raiz.eventos.hojas || []
        visible: hojas.length > 0
        spacing: raiz.px(24)
        Repeater {
            model: hr.hojas
            Column {
                id: hoja
                spacing: raiz.px(8)
                opacity: 0
                Component.onCompleted: entraH.start()
                NumberAnimation { id: entraH; target: hoja; property: "opacity"; to: 1; duration: 360; easing.type: Easing.OutCubic }
                Rectangle {
                    width: Math.round(hr.alto * 16 / 9); height: hr.alto; radius: raiz.px(14); clip: true
                    color: "#141516"; border.width: raiz.px(2)
                    border.color: zonaH.containsMouse ? "#F4F5F5" : Qt.rgba(226 / 255, 176 / 255, 79 / 255, 0.85)
                    Image { anchors.fill: parent; anchors.margins: raiz.px(6); fillMode: Image.PreserveAspectFit
                        source: modelData.url; asynchronous: true; sourceSize.width: 960 }
                    MouseArea { id: zonaH; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                        onClicked: raiz.abrirArchivo(modelData.ruta) }
                }
                Text { width: Math.round(hr.alto * 16 / 9); elide: Text.ElideRight; horizontalAlignment: Text.AlignHCenter
                    text: modelData.n + (modelData.n === 1 ? " cosa para revisar" : " cosas para revisar") + "  ·  clic para ver"
                    color: "#F3D58C"; font.family: raiz.familia; font.pixelSize: raiz.px(24); font.weight: Font.DemiBold }
                Text { width: Math.round(hr.alto * 16 / 9); elide: Text.ElideMiddle; horizontalAlignment: Text.AlignHCenter
                    text: modelData.video; color: raiz.tenue; font.family: raiz.familia; font.pixelSize: raiz.px(22) }
            }
        }
    }

    // ------------------------------------------------------------------ una version en su tarjeta
    component TarjetaVersion: Rectangle {
        id: tv
        property var dato: ({})
        property int orden: 0
        property bool compacta: false          // con muchas versiones (6 columnas): sin el icono, el nombre entero
        readonly property string e: dato.estado || "cola"
        readonly property bool listo: e === "listo"
        readonly property real meta: (e === "listo" || e === "armada") ? 1.0 : (e === "render" || e === "armando") ? (dato.pct || 0) : 0
        property real visto: meta
        Behavior on visto { NumberAnimation { duration: 900; easing.type: Easing.OutCubic } }
        readonly property bool corriendo: e === "render" || e === "armando"
        // (2-dic, la persona: «más animaciones al terminar un render… doble clic para ver el render que terminó») al
        // quedar LISTO la tarjeta lo celebra una vez (luz que la cruza, borde que se enciende, palomita que gira y su
        // onda; ~1 s, por tiempo, nada infinito) y desde ahi se abre con doble clic; el raton la levanta y la ilumina
        property string _antes: ""
        property real brillo: 0                // 0-1: la luz que cruza la tarjeta
        property real halo: 0                  // el borde encendido
        property real pulso: 1                 // el «pop» de la tarjeta
        property real onda: 0                  // la onda de la palomita
        property bool abriendo: false
        readonly property bool encima: zonaT.containsMouse && listo
        onEChanged: {               // (e directo: «listo» puede no haberse recalculado aun dentro de este aviso)
            if (e === "listo" && _antes !== "" && _antes !== "listo" && Date.now() - raiz.entradaMs > 1200) {
                celebrar(0)
                raiz.anunciarListo(dato.etq || "")
            }
            _antes = e
        }
        function celebrar(espera) {
            if (raiz.quieto_ || !raiz.visible) return
            fiesta.stop()
            brillo = 0; halo = 0; pulso = 1; onda = 0
            esperaF.duration = espera
            fiesta.start()
        }
        Connections {                          // el final: todas las listas se encienden en cascada
            target: raiz
            function onFinalChanged() {
                if ((raiz.final === "ok" || raiz.final === "aviso") && tv.listo) tv.celebrar(450 + 150 * tv.orden)
            }
        }
        SequentialAnimation {
            id: fiesta
            PauseAnimation { id: esperaF; duration: 0 }
            ParallelAnimation {
                NumberAnimation { target: tv; property: "brillo"; from: 0; to: 1; duration: 950; easing.type: Easing.InOutCubic }
                SequentialAnimation {
                    NumberAnimation { target: tv; property: "halo"; from: 0; to: 1; duration: 200; easing.type: Easing.OutCubic }
                    NumberAnimation { target: tv; property: "halo"; to: 0; duration: 1100; easing.type: Easing.InOutQuad }
                }
                SequentialAnimation {
                    NumberAnimation { target: tv; property: "pulso"; from: 1; to: 1.035; duration: 170; easing.type: Easing.OutCubic }
                    NumberAnimation { target: tv; property: "pulso"; to: 1; duration: 480; easing.type: Easing.OutBack; easing.overshoot: 2.4 }
                }
                NumberAnimation { target: tv; property: "onda"; from: 0; to: 1; duration: 820; easing.type: Easing.OutCubic }
            }
        }
        radius: raiz.px(24)
        scale: pulso * (zonaT.pressed && listo ? 0.985 : 1)
        transform: Translate { y: tv.encima ? -raiz.px(5) : 0
            Behavior on y { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } } }
        border.width: corriendo || encima ? raiz.px(2) : 1
        border.color: corriendo ? Qt.rgba(226 / 255, 176 / 255, 79 / 255, 0.55)
                      : encima ? "#FFFFFF"
                      : (e === "listo" || e === "armada") ? Qt.rgba(1, 1, 1, 0.45)
                      : e === "error" ? Qt.rgba(229 / 255, 83 / 255, 75 / 255, 0.6) : Qt.rgba(1, 1, 1, 0.10)
        Behavior on border.color { ColorAnimation { duration: 220 } }
        gradient: Gradient {
            GradientStop { position: 0; color: tv.encima ? Qt.rgba(34 / 255, 36 / 255, 38 / 255, 0.92) : Qt.rgba(20 / 255, 21 / 255, 22 / 255, 0.88) }
            GradientStop { position: 1; color: Qt.rgba(11 / 255, 12 / 255, 13 / 255, 0.90) }
        }
        // entra con su turno
        opacity: 0
        Component.onCompleted: { _antes = e; entraT.start() }
        SequentialAnimation { id: entraT
            PauseAnimation { duration: raiz.quieto_ ? 0 : 60 * tv.orden }
            NumberAnimation { target: tv; property: "opacity"; to: 1; duration: 260; easing.type: Easing.OutCubic } }
        // el borde que se enciende al terminar (y su resplandor por fuera)
        Rectangle {
            anchors.fill: parent; anchors.margins: -raiz.px(7)
            radius: tv.radius + raiz.px(7); color: "transparent"
            border.width: raiz.px(6); border.color: Qt.rgba(1, 1, 1, 0.22)
            opacity: tv.halo; visible: tv.halo > 0.01
        }
        Rectangle {
            anchors.fill: parent
            radius: tv.radius; color: "transparent"
            border.width: raiz.px(3); border.color: "#FFFFFF"
            opacity: tv.halo; visible: tv.halo > 0.01
        }
        // la luz que cruza (por fraccion del ancho)
        Item {
            anchors.fill: parent; anchors.margins: raiz.px(2)
            clip: true
            visible: tv.brillo > 0.001 && tv.brillo < 0.999
            Rectangle {
                width: tv.width * 0.42; height: parent.height * 1.6
                y: -parent.height * 0.3
                rotation: 18
                x: -width + tv.brillo * (parent.width + width * 1.4)
                gradient: Gradient { orientation: Gradient.Horizontal
                    GradientStop { position: 0; color: Qt.rgba(1, 1, 1, 0) }
                    GradientStop { position: 0.5; color: Qt.rgba(1, 1, 1, 0.22) }
                    GradientStop { position: 1; color: Qt.rgba(1, 1, 1, 0) } }
            }
        }
        Image {
            x: raiz.px(26); y: raiz.px(24)
            visible: !tv.compacta
            width: raiz.px(40); height: width
            source: "image://icono/claqueta/" + (tv.corriendo ? "E2B04F" : "C9D6DA") + "/" + width
            sourceSize: Qt.size(width * 4, height * 4)
        }
        Text {
            x: tv.compacta ? raiz.px(24) : raiz.px(82); y: raiz.px(20)
            width: tv.width - x - raiz.px(64); elide: Text.ElideRight
            text: raiz.nombreVersion(tv.dato.etq)
            color: "#F1F5F6"; font.family: raiz.familia; font.pixelSize: raiz.px(34); font.weight: Font.DemiBold
        }
        Text {
            id: linea
            x: raiz.px(26); y: tv.height * 0.5
            width: tv.width - raiz.px(52); elide: Text.ElideRight
            textFormat: Text.StyledText
            readonly property string colorEstado: (tv.e === "listo" || tv.e === "armada") ? "#FFFFFF" : tv.e === "error" ? "#FF8A80"
                                                  : tv.e === "armando" ? "#E2B04F" : tv.e === "render" ? "#FFFFFF" : "#9DA9AD"
            function contar(s) { return (s || "").replace(/(\d+)(\s*%)/, function(m, n, sp) { return Math.round(tv.visto * 100) + sp }) }
            // listo: con el raton encima (o al final) dice como verlo
            readonly property bool pista: tv.listo && (tv.encima || raiz.final !== "")
            text: tv.abriendo ? "<font color='#FFFFFF'><b>Abriendo…</b></font>"
                  : "<font color='" + colorEstado + "'>" + (tv.e === "render" ? "<b>" + contar(tv.dato.texto) + "</b>" : (tv.dato.texto || ""))
                  + "</font>" + (tv.e === "render" && tv.dato.detalle ? "  ·  <font color='#8FB3C4'>" + tv.dato.detalle + "</font>" : "")
                  + (pista ? "  ·  <font color='" + (tv.encima ? "#FFFFFF" : "#9DB0B6") + "'>doble clic para verlo</font>"
                     : tv.dato.hora ? "  ·  <font color='#9DB0B6'>" + tv.dato.hora + "</font>" : "")
            font.family: raiz.familia; font.pixelSize: raiz.px(26)
        }
        // la barra
        Rectangle {
            id: barra
            x: raiz.px(26); anchors.bottom: parent.bottom; anchors.bottomMargin: tv.height * 0.12
            width: tv.width - raiz.px(52); height: raiz.px(10); radius: height / 2
            color: Qt.rgba(120 / 255, 140 / 255, 150 / 255, 0.27)
            clip: true
            Rectangle {
                id: llena
                visible: tv.visto > 0.001
                height: parent.height; radius: height / 2
                width: Math.max(height, parent.width * tv.visto)
                readonly property bool oro: tv.e === "armando"
                gradient: Gradient { orientation: Gradient.Horizontal
                    GradientStop { position: 0; color: llena.oro ? "#C9952E" : "#C9D2D5" }
                    GradientStop { position: 1; color: llena.oro ? "#F6D27A" : "#FFFFFF" } }
                Rectangle {
                    visible: tv.corriendo
                    width: Math.max(parent.height * 4, parent.width * 0.25); height: parent.height
                    gradient: Gradient { orientation: Gradient.Horizontal
                        GradientStop { position: 0; color: Qt.rgba(1, 1, 1, 0) }
                        GradientStop { position: 0.5; color: Qt.rgba(1, 1, 1, 0.5) }
                        GradientStop { position: 1; color: Qt.rgba(1, 1, 1, 0) } }
                    x: llena.width - width        // (1.9.33) quieta, en la punta de lo hecho
                }
            }
            Rectangle {               // «Armando…» sin porcentaje: una luz dorada que va y viene
                visible: tv.e === "armando" && (tv.dato.pct || 0) <= 0.001
                width: parent.width * 0.26; height: parent.height; radius: height / 2
                gradient: Gradient { orientation: Gradient.Horizontal
                    GradientStop { position: 0; color: Qt.rgba(226 / 255, 176 / 255, 79 / 255, 0) }
                    GradientStop { position: 0.5; color: Qt.rgba(246 / 255, 210 / 255, 122 / 255, 0.9) }
                    GradientStop { position: 1; color: Qt.rgba(226 / 255, 176 / 255, 79 / 255, 0) } }
                x: 0                          // (1.9.33) quieta
            }
        }
        // la palomita con rebote (gira al llegar y deja su onda); con el raton encima de un video listo, «ver»; el
        // error, una cruz roja. (2-dic, VISTO: la palomita era blanca sobre circulo blanco: no se veia)
        Item {
            anchors.right: parent.right; anchors.rightMargin: raiz.px(22); y: raiz.px(20)
            width: raiz.px(42); height: width
            Rectangle {
                anchors.centerIn: parent
                width: parent.width; height: width; radius: width / 2
                color: "transparent"; border.width: raiz.px(3); border.color: "#FFFFFF"
                scale: 1 + tv.onda * 1.4; opacity: (1 - tv.onda) * 0.8
                visible: tv.onda > 0.001 && tv.onda < 0.999
            }
            Rectangle {
                anchors.fill: parent; radius: width / 2
                color: tv.e === "error" ? "#5A1E1E" : raiz.verde
                scale: (tv.e === "listo" || tv.e === "error" || tv.e === "armada") ? (tv.encima ? 1.12 : 1) : 0
                Behavior on scale { NumberAnimation { duration: 260; easing.type: Easing.OutBack; easing.overshoot: 1.8 } }
                rotation: tv.onda > 0 && tv.onda < 1 ? -140 * (1 - Math.min(1, tv.onda * 1.6)) : 0
                Image { anchors.centerIn: parent; width: parent.width * 0.62; height: width
                    opacity: tv.encima ? 0 : 1
                    Behavior on opacity { NumberAnimation { duration: 180 } }
                    source: tv.e === "error" ? "image://icono/x/FF8A80/" + Math.round(width) : "image://icono/check/101214/" + Math.round(width)
                    sourceSize: Qt.size(width * 4, height * 4) }
                Image { anchors.centerIn: parent; anchors.horizontalCenterOffset: raiz.px(1)
                    width: parent.width * 0.56; height: width
                    opacity: tv.encima ? 1 : 0
                    visible: tv.listo
                    Behavior on opacity { NumberAnimation { duration: 180 } }
                    source: "image://icono/play/101214/" + Math.round(width)
                    sourceSize: Qt.size(width * 4, height * 4) }
            }
        }
        MouseArea {
            id: zonaT
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: tv.listo ? Qt.PointingHandCursor : Qt.ArrowCursor
            onDoubleClicked: {
                if (!tv.listo) return
                tv.abriendo = true
                quitaAbriendo.restart()
                tv.celebrar(0)
                raiz.abrirVideo(tv.dato.etq || "")
            }
        }
        Timer { id: quitaAbriendo; interval: 1600; onTriggered: tv.abriendo = false }
    }
}
