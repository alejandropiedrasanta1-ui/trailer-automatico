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
import QtQuick.Effects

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
        if (final !== "" || !pasoActivo) return ""
        // (3-dic, la persona: «elimina eso») pasado lo estimado (-2) no se dice nada: ni número inventado ni aviso
        if (pasoActivo.resta === -2) return ""
        if (!(pasoActivo.resta >= 0)) return ""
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
            // la pista y el arco del avance (4-dic: Arco, en la tarjeta de video; con Shape cada paso del avance pedia
            // un cuadro de mas: ~120 c/s)
            Arco {
                anchors.fill: parent
                radio: orbe.width / 2 - raiz.px(14); grosor: raiz.px(12)
                color: Qt.rgba(150 / 255, 165 / 255, 175 / 255, 0.22)
            }
            Arco {
                anchors.fill: parent
                radio: orbe.width / 2 - raiz.px(14); grosor: raiz.px(12)
                color: orbe.tono
                inicio: -90; barrido: 360 * Math.max(0.004, Math.min(1, orbe.visto))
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
                    Arco {                    // el avance del paso que corre: un aro que se llena (si hay cuenta)
                        id: aro
                        readonly property real meta: paso.e === "activo" && model.pct >= 0 ? model.pct : 0
                        property real visto: meta
                        Behavior on visto { NumberAnimation { duration: 700; easing.type: Easing.OutCubic } }
                        opacity: paso.e === "activo" && model.pct >= 0 ? 1 : 0
                        Behavior on opacity { NumberAnimation { duration: 250; easing.type: Easing.OutCubic } }
                        visible: opacity > 0.01
                        width: filaPasos.r * 2; height: width
                        x: (paso.width - width) / 2; y: px(4)
                        radio: filaPasos.r - px(2); grosor: px(4); color: "#FFE3A0"
                        inicio: -90; barrido: 360 * Math.max(0.002, Math.min(1, aro.visto))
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

        // (4-dic, MEDIDO con el espía de pulido: al terminar, 92 c/s; el panel se encogía de ~512 a 0 y CADA cuadro
        // re-acomodaba las filas de sus avisos (una con -51 de ancho) y las Row de las escenas ya escondidas, lo que en
        // un QQuickWidget pide otro cuadro) el panel entra y sale deslizándose con su ancho de siempre, y al terminar el
        // escenario se queda como estaba: sus escenas ya no se ven (el final ocupa todo el centro)
        readonly property real anchoAbierto: Math.min(raiz.px(560), width * 0.32)
        property real anchoFeed: raiz.conFeed ? anchoAbierto : 0
        Behavior on anchoFeed { NumberAnimation { duration: 520; easing.type: Easing.OutQuint } }
        property real reservado: 0
        Binding on reservado { value: centro.anchoFeed; when: raiz.final === ""; restoreMode: Binding.RestoreNone }
        Item {
            id: escenario
            width: parent.width - centro.reservado; height: parent.height
            EscenaTomas { anchors.fill: parent; clave: "analizar" }
            EscenaIA { anchors.fill: parent; clave: "ia" }
            EscenaArmar { anchors.fill: parent; clave: "armar" }
            EscenaRender { anchors.fill: parent; clave: "render" }
            EscenaMaster { anchors.fill: parent; clave: "master" }
            EscenaRevisar { anchors.fill: parent; clave: "revisar" }
        }
        EscenaFinal { anchors.fill: parent; clave: "final" }
        FeedVivo {
            x: centro.width - centro.anchoFeed; width: centro.anchoAbierto; height: parent.height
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
        property string propia: ""        // (3-dic) la miniatura de ESA toma (veredicto del armado)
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
            source: parent.propia !== "" ? parent.propia : (raiz.fotos.length > 0 ? raiz.fotos[parent.i % raiz.fotos.length] : "")
            fillMode: Image.PreserveAspectCrop
            asynchronous: true; cache: true
            sourceSize.width: raiz.px(320)
        }
    }

    // ---- ANALIZAR: TU material (miniaturas reales de lo soltado, en Python _fotos_trabajo); lo ya revisado queda
    // palomeado segun el avance REAL del paso («37 de 90»), y la franja de luz se queda donde va el analisis
    component EscenaTomas: Escena {
        id: es
        readonly property int cols: raiz.conFeed ? 5 : 6      // (3-dic) más grandes: se ve qué toma es
        // (1.9.43) tu día por momentos, cuando el análisis lo cuenta («MAQUILLAJE 48 fotos | 8 videos…»)
        readonly property var mo: raiz.eventos.momentos || null
        property real arriba: mo ? raiz.px(190) : 0
        Behavior on arriba { NumberAnimation { duration: 520; easing.type: Easing.OutQuint } }
        readonly property int filas: Math.max(1, Math.min(3, Math.floor((height - raiz.px(100) - arriba) / (tw * 9 / 16 + raiz.px(76)))))
        readonly property int n: cols * filas
        readonly property real hueco: raiz.px(16)
        readonly property real tw: (width - raiz.px(72) - (cols - 1) * hueco) / cols
        readonly property real th: Math.min(tw * 9 / 16, (height - raiz.px(100) - arriba) / filas - raiz.px(76))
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
        // (3-dic, la persona: «animaciones reales: lo que de verdad analiza y los metadatos de las tomas»; antes la
        // cuadrícula palomeaba miniaturas al azar según el %) cada archivo que el análisis TERMINA entra arriba a la
        // izquierda con SU miniatura (trailer_xv._miniatura_de), su nombre y su ficha medida («1920x1080 · 30p · 0:12 ·
        // iPhone · nítida 73 % · firme»); los demás se corren. Material ya analizado: tus tomas, todas palomeadas.
        ListModel { id: mVistos }
        property int _ultimoVisto: 0
        function _syncVistos() {
            var l = raiz.eventos.vistos || []
            for (var k = l.length - 1; k >= 0; k--) {
                if (l[k].id <= es._ultimoVisto) continue
                mVistos.insert(0, { "archivo": l[k].archivo, "ficha": l[k].ficha || "" })
                es._ultimoVisto = l[k].id
            }
            while (mVistos.count > es.n) mVistos.remove(mVistos.count - 1)
        }
        Connections { target: raiz; function onEventosChanged() { es._syncVistos() } }
        Component.onCompleted: es._syncVistos()
        readonly property bool conocidas: mVistos.count === 0
        GridView {
            id: rej
            x: raiz.px(36); y: es.arriba + raiz.px(10)
            width: es.width - raiz.px(72) + es.hueco; height: es.height - y - raiz.px(90)
            cellWidth: es.tw + es.hueco; cellHeight: es.th + raiz.px(70)
            interactive: false; clip: true
            model: es.conocidas ? Math.min(es.n, raiz.fotos.length) : mVistos
            add: Transition { ParallelAnimation {
                NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 300; easing.type: Easing.OutCubic }
                NumberAnimation { property: "scale"; from: 0.82; to: 1; duration: 420; easing.type: Easing.OutBack; easing.overshoot: 1.5 } } }
            displaced: Transition { NumberAnimation { properties: "x,y"; duration: 420; easing.type: Easing.OutCubic } }
            remove: Transition { NumberAnimation { property: "opacity"; to: 0; duration: 160 } }
            delegate: Item {
                id: celdaT
                width: es.tw; height: es.th + raiz.px(60)
                readonly property string archivo: es.conocidas ? (raiz.fotosNombres[index] || "") : model.archivo
                readonly property string foto: es.conocidas ? (raiz.fotos[index] || "") : raiz.fotoDe(model.archivo)
                readonly property bool nueva: !es.conocidas && index === 0 && raiz.pctActivo >= 0
                Rectangle {
                    id: marcoT
                    width: parent.width; height: es.th; radius: raiz.px(14); clip: true; color: "#17191B"
                    border.width: celdaT.nueva ? raiz.px(3) : 1
                    border.color: celdaT.nueva ? raiz.oro : Qt.rgba(1, 1, 1, 0.14)
                    Image { anchors.fill: parent; anchors.margins: marcoT.border.width; fillMode: Image.PreserveAspectCrop
                        asynchronous: true; sourceSize.width: 360; source: celdaT.foto
                        opacity: status === Image.Ready ? 1 : 0
                        Behavior on opacity { NumberAnimation { duration: 300 } } }
                    Text { anchors.centerIn: parent; visible: !celdaT.foto; text: "leyendo…"
                        color: "#6F7A7E"; font.family: raiz.familia; font.pixelSize: raiz.px(20) }
                    Rectangle {
                        anchors.right: parent.right; anchors.top: parent.top; anchors.margins: raiz.px(8)
                        width: raiz.px(30); height: width; radius: width / 2; color: "#F4F5F5"
                        Image { anchors.centerIn: parent; width: parent.width * 0.64; height: width
                            source: "image://icono/check/0B0D0E/" + Math.round(width); sourceSize: Qt.size(width * 4, height * 4) }
                    }
                }
                Text { y: es.th + raiz.px(6); width: parent.width; elide: Text.ElideMiddle; text: celdaT.archivo
                    color: celdaT.nueva ? "#F3D58C" : "#E3E7E8"; font.family: raiz.familia; font.pixelSize: raiz.px(19)
                    font.weight: Font.DemiBold }
                Text { y: es.th + raiz.px(32); width: parent.width; elide: Text.ElideRight
                    text: es.conocidas ? "ya analizada" : (model.ficha || "")
                    color: "#8E9A9E"; font.family: raiz.familia; font.pixelSize: raiz.px(17) }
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
        // (3-dic) solo la miniatura de ESE archivo (antes, sin ella, la de otra toma: una novia quieta con el texto de otra)
        readonly property string foto: ia ? raiz.fotoDe(ia.archivo) : ""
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
                    asynchronous: true; sourceSize.width: 640; source: ei.foto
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
                        sourceSize.width: 320; source: raiz.fotoDe(model.archivo) }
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
        // (3-dic, la persona: «cómo decide qué toma es buena o mala, todo en tiempo real») el veredicto REAL de cada toma
        // («toma X | sirve: … / fuera: motivo», trailer_xv._evento_trabajo) y (3-dic, propuesta 5) los capítulos del
        // video que se arma. (4-dic, la persona: «aún sigues mostrando la animación del armado viejo, ahora el armado es
        // más moderno») SIEMPRE la mesa de edición: antes de los capítulos (DaVinci abre, el plan elige) es la misma
        // mesa eligiendo tomas (HistoriaCaps.prepara); la línea de miniaturas de antes ya no existe
        readonly property var caps: raiz.eventos.capitulos || null
        HistoriaCaps {
            anchors.fill: parent
            caps: ea.caps && ea.caps.lista && ea.caps.lista.length > 0 ? ea.caps : null
            juicio: raiz.eventos.juicio || null
            corre: ea.corre
        }
    }

    // ---- ARMAR por capítulos (4-dic, la persona eligió «la 1 con un poco de la 5»: LA MESA DE EDICIÓN con la franja
    // del día). Arriba, el visor con el capítulo que DaVinci llena (su portada REAL con un zoom que sigue al avance), a
    // la izquierda lo puesto (capítulos y planos) y a la derecha la lista de capítulos; abajo, la línea de tiempo como
    // la de DaVinci (V2 títulos · V1 video · A1 voz en vivo · A2 música) donde cada clip CAE en su pista cuando llega el
    // cabezal; encima, el día real (la hora de cada capítulo, build_trailers.capitulos_de «h») con un hilo de luz a su
    // lugar en el video. DaVinci avisa «capitulo k | i/n» (trailer_xv._evento_trabajo). Nada infinito: `av` alcanza por
    // tiempo al avance real
    component HistoriaCaps: Item {
        id: hc
        objectName: "historiaCaps"
        property var caps: null
        property var juicio: null
        property bool corre: false
        // (4-dic, la persona: «aún sigues mostrando la animación del armado viejo, ahora el armado es más moderno») antes
        // de los capítulos, la MISMA mesa eligiendo: por el visor pasan las tomas que sirven (sin veredictos aún, las
        // fotos del evento), a la derecha los últimos veredictos, a la izquierda cuántas sirven y la línea de tiempo
        // espera con un brillo que la recorre. Al llegar los capítulos, sus clips se abren en esa misma línea
        readonly property bool prepara: hc.n === 0
        readonly property var tomas: hc.juicio && hc.juicio.lista ? hc.juicio.lista : []
        readonly property var pasan: {           // [{u: miniatura, nombre, texto}]
            var r = []
            for (var i = 0; i < hc.tomas.length; i++) {
                var u = hc.tomas[i].veredicto !== "fuera" ? raiz.fotoDe(hc.tomas[i].archivo) : ""
                if (u) r.push({"u": u, "nombre": hc.tomas[i].archivo, "texto": hc.tomas[i].texto || ""})
            }
            if (!r.length)
                r = (raiz.fotos || []).slice(0, 12).map(function (u) { return {"u": u, "nombre": "", "texto": ""} })
            return r
        }
        property int vez: 0                      // cuál de `pasan` está en el visor: una más cada 2,4 s
        readonly property var actual: hc.pasan.length ? hc.pasan[hc.vez % hc.pasan.length] : null
        readonly property string fotoActual: hc.actual ? hc.actual.u : ""
        function corto(a) { a = String(a || ""); var p = a.lastIndexOf("."); return p > 0 ? a.slice(0, p) : a }
        function motivosTop(m) {                 // «movida 5 · oscura 3»: por qué quedaron fuera, lo más común primero
            m = m || {}
            var k = Object.keys(m).sort(function (a, b) { return m[b] - m[a] })
            return k.slice(0, 2).map(function (x) { return x + " " + m[x] }).join("  ·  ")
        }
        // la lista se fija al llegar: cada línea del armado manda eventos nuevos y la línea no se rehace
        property var lista: []
        readonly property int n: hc.lista.length
        property real av: -1                     // lo que se ve: alcanza por tiempo a lo puesto de verdad
        property int idVisto: -1
        // -1 antes de poner planos; k + lo puesto de ese capítulo; n con todo en la línea. Se lee de `caps` aquí
        // mismo (un binding podría seguir con el valor del video anterior al cambiar de video)
        function meta() {
            var c = hc.caps
            if (!c) return -1
            var n = c.lista ? c.lista.length : 0
            return c.puestos ? n : (c.k < 0 ? -1 : Math.min(n, c.k + Math.min(0.999, c.f || 0)))
        }
        function seguir() {
            var c = hc.caps, id = c ? (c.id || 0) : 0, m = hc.meta()
            if (id !== hc.idVisto) {             // otro video: sus capítulos, desde el principio
                // (4-dic) de «eligiendo» a los capítulos la mesa ya está a la vista: solo se abre la línea
                var desdePrepara = hc.idVisto !== -1 && hc.n === 0
                hc.idVisto = id
                alcanza.stop()
                hc.av = m
                hc.lista = c && c.lista ? c.lista : []
                if (!raiz.quieto_)
                    (desdePrepara ? abrePista : entraMesa).restart()
                return
            }
            if (Math.abs(m - hc.av) < 0.0005 || (alcanza.running && Math.abs(alcanza.to - m) < 0.0005))
                return
            alcanza.stop()                       // sale rápido y frena al llegar: los avisos llegan por lotes
            alcanza.to = m
            alcanza.duration = raiz.quieto_ || !hc.corre ? 0 : Math.min(2400, 300 + Math.abs(m - hc.av) * 520)
            alcanza.start()
        }
        onCapsChanged: hc.seguir()
        Component.onCompleted: hc.seguir()
        NumberAnimation { id: alcanza; target: hc; property: "av"; easing.type: Easing.OutCubic }
        // (4-dic, la persona: «aunque esté haciendo el armado, que tenga animaciones, que todo tenga animaciones») dos
        // relojes para la vida entre avisos: `fase` 0 -> 1 cada 2,4 s (el brillo que recorre el clip, la chispa del hilo,
        // los halos) y `deriva` 0 <-> 1 en 7 s (el visor se mueve como un Ken Burns). Solo con la escena a la vista y sin
        // «menos movimiento»; lo demás sigue al avance real
        readonly property bool vive: hc.corre && hc.visible && !raiz.quieto_
        readonly property bool llenando: hc.vive && hc.av >= 0 && hc.av < hc.n
        readonly property bool eligiendo: hc.vive && hc.prepara
        property real fase: 0
        property real deriva: 0.5
        NumberAnimation on fase { from: 0; to: 1; duration: 2400; loops: Animation.Infinite; running: hc.llenando || hc.eligiendo }
        Timer {                                  // eligiendo: otra toma en el visor cada 2,4 s
            interval: 2400; repeat: true; running: hc.eligiendo && hc.pasan.length > 1
            onTriggered: hc.vez = (hc.vez + 1) % Math.max(1, hc.pasan.length)
        }
        SequentialAnimation {                    // (4-dic) de «eligiendo» a los capítulos: solo se abre la línea
            id: abrePista
            PropertyAction { target: pista; property: "crece"; value: 0 }
            NumberAnimation { target: pista; property: "crece"; to: 1; duration: 900; easing.type: Easing.OutQuint }
        }
        SequentialAnimation on deriva {
            running: hc.vive; loops: Animation.Infinite
            NumberAnimation { from: 0.5; to: 1; duration: 3500; easing.type: Easing.InOutSine }
            NumberAnimation { from: 1; to: 0; duration: 7000; easing.type: Easing.InOutSine }
            NumberAnimation { from: 0; to: 0.5; duration: 3500; easing.type: Easing.InOutSine }
        }
        SequentialAnimation {                    // al llegar: el visor aparece y la línea se abre de izquierda a derecha
            id: entraMesa
            PropertyAction { target: bloque; property: "opacity"; value: 0 }
            PropertyAction { target: pista; property: "crece"; value: 0 }
            NumberAnimation { target: bloque; property: "opacity"; to: 1; duration: 360; easing.type: Easing.OutCubic }
            NumberAnimation { target: pista; property: "crece"; to: 1; duration: 900; easing.type: Easing.OutQuint }
        }

        readonly property var segs: hc.lista.map(function (c) { return Math.max(0.5, Number(c.seg) || 0.5) })
        readonly property var cums: {
            var r = [], t = 0
            for (var i = 0; i < hc.segs.length; i++) { r.push(t); t += hc.segs[i] }
            r.push(t)
            return r
        }
        readonly property real total: hc.cums.length ? hc.cums[hc.cums.length - 1] : 1
        function tDe(a) {
            if (hc.n === 0 || a <= 0) return 0
            if (a >= hc.n) return hc.total
            var k = Math.floor(a)
            return hc.cums[k] + (a - k) * hc.segs[k]
        }
        function mmss(t) {
            t = Math.max(0, Math.round(t))
            var m = Math.floor(t / 60), x = t % 60
            return m + ":" + (x < 10 ? "0" : "") + x
        }
        function colorDe(z) {
            return z === "MAQUILLAJE" ? raiz.momentos[0] : z === "IGLESIA" ? raiz.momentos[1]
                 : z === "FIESTA" ? raiz.momentos[2] : z === "INTRO" ? raiz.oro : "#7FA7D9"
        }
        function cl(x) { return Math.max(0, Math.min(1, x)) }
        function rebote(x) { x = hc.cl(x); var c = 1.70158, c3 = c + 1; return 1 + c3 * Math.pow(x - 1, 3) + c * Math.pow(x - 1, 2) }
        function suave(x) { x = hc.cl(x); return 1 - Math.pow(1 - x, 3) }
        readonly property int listos: Math.max(0, Math.min(hc.n, Math.floor(hc.av + 0.001)))
        readonly property int kv: Math.max(0, Math.min(hc.n - 1, Math.floor(hc.av)))     // el del visor
        readonly property real pctK: hc.av >= hc.n ? 1 : hc.cl(hc.av - hc.kv)
        readonly property int planosTodos: { var s = 0; for (var i = 0; i < hc.n; i++) s += Number(hc.lista[i].n) || 0; return s }
        readonly property int planosPuestos: {
            var s = 0
            for (var i = 0; i < hc.n; i++) s += (Number(hc.lista[i].n) || 0) * hc.cl(hc.av - i)
            return Math.round(s)
        }

        // ---- el día: la hora de cada capítulo en minutos (pasada la medianoche sigue contando) y sus momentos
        readonly property var minutos: {
            var r = [], antes = -1, mas = 0
            for (var i = 0; i < hc.n; i++) {
                var h = String(hc.lista[i].h || "")
                if (!/^\d\d:\d\d$/.test(h)) { r.push(-1); continue }
                var m = Number(h.slice(0, 2)) * 60 + Number(h.slice(3, 5)) + mas
                if (antes >= 0 && m < antes - 180) { mas += 1440; m += 1440 }
                antes = m
                r.push(m)
            }
            return r
        }
        readonly property var conHora: hc.minutos.filter(function (m) { return m >= 0 })
        readonly property bool hayDia: hc.conHora.length >= 2 && Math.max.apply(null, hc.conHora) - Math.min.apply(null, hc.conHora) >= 20
        readonly property real d0: hc.hayDia ? Math.min.apply(null, hc.conHora) - 10 : 0
        readonly property real d1: hc.hayDia ? Math.max.apply(null, hc.conHora) + 40 : 1
        readonly property var bandas: {             // [[momento, desde, hasta]] seguidos, en el orden del día
            var r = []
            for (var i = 0; i < hc.n; i++) {
                var m = hc.minutos[i], z = hc.lista[i].z || ""
                if (m < 0 || z === "INTRO") continue
                if (r.length && r[r.length - 1][0] === z) continue
                if (r.length) r[r.length - 1][2] = Math.max(r[r.length - 1][1], m)
                r.push([z, m, hc.d1])
            }
            return r
        }
        function hhmm(m) { m = Math.round(m) % 1440; var h = Math.floor(m / 60), x = m % 60; return (h < 10 ? "0" : "") + h + ":" + (x < 10 ? "0" : "") + x }
        function nombreZ(z) { return z ? z.charAt(0) + z.slice(1).toLowerCase() : "" }

        // (4-dic) se abren con calma: de «eligiendo» a los capítulos la mesa no salta cuando aparece el día
        property real altoDia: hc.hayDia ? raiz.px(58) : 0
        property real altoHilos: hc.hayDia ? raiz.px(40) : 0
        Behavior on altoDia { enabled: !raiz.quieto_; NumberAnimation { duration: 600; easing.type: Easing.OutCubic } }
        Behavior on altoHilos { enabled: !raiz.quieto_; NumberAnimation { duration: 600; easing.type: Easing.OutCubic } }
        // mientras la línea se abre, los hilos esperan: un Shape que cambia rehace su trazo al pulir y pide OTRO cuadro
        // (MEDIDO: 98 c/s al llegar los capítulos); entran con un fundido cuando la línea ya está quieta
        readonly property bool abriendo: abrePista.running || entraMesa.running
        readonly property real altoPista: raiz.px(190)
        readonly property real altoResumen: raiz.px(46)
        readonly property real altoVisor: Math.round(Math.max(raiz.px(180), Math.min(raiz.px(420),
            hc.height - hc.altoDia - hc.altoHilos - hc.altoPista - hc.altoResumen - raiz.px(70))))

        Item {
            id: bloque
            x: raiz.px(40); width: hc.width - raiz.px(80)
            height: hc.altoVisor + raiz.px(22) + hc.altoDia + hc.altoHilos + hc.altoPista + raiz.px(10) + hc.altoResumen
            anchors.verticalCenter: parent.verticalCenter

            // ---- el visor: el capítulo que se llena
            Rectangle {
                id: visor
                width: Math.round(hc.altoVisor * 16 / 9); height: hc.altoVisor
                x: (parent.width - width) / 2
                radius: raiz.px(12); clip: true; color: "#000"
                border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.12)
                Rectangle {
                    anchors.fill: parent; anchors.margins: 1; radius: parent.radius
                    gradient: Gradient {
                        GradientStop { position: 0; color: "#22262A" }
                        GradientStop { position: 1; color: "#0E1012" }
                    }
                }
                Repeater {
                    model: hc.lista
                    Image {
                        readonly property bool cerca: Math.abs(index - hc.kv) <= 1
                        anchors.fill: parent
                        source: cerca ? raiz.fotoDe(modelData.portada || (modelData.fotos || [])[0] || "") : ""
                        fillMode: Image.PreserveAspectCrop
                        asynchronous: true; cache: true
                        sourceSize.width: raiz.px(900)
                        autoTransform: true
                        // el zoom sigue al avance real y la deriva lo mantiene vivo entre avisos
                        scale: 1.04 + 0.08 * hc.cl(hc.av - index) + (index === hc.kv ? 0.035 * hc.deriva : 0)
                        transform: Translate { x: index === hc.kv ? (hc.deriva - 0.5) * raiz.px(18) : 0
                                               y: index === hc.kv ? (0.5 - hc.deriva) * raiz.px(8) : 0 }
                        opacity: index === hc.kv && status === Image.Ready ? 1 : 0
                        visible: opacity > 0.01
                        Behavior on opacity { NumberAnimation { duration: 520; easing.type: Easing.OutCubic } }
                    }
                }
                Item {                                   // (4-dic) eligiendo: pasan las tomas que sirven
                    id: visorElige
                    anchors.fill: parent
                    opacity: hc.prepara ? 1 : 0
                    visible: opacity > 0.01
                    Behavior on opacity { NumberAnimation { duration: 420; easing.type: Easing.OutCubic } }
                    property bool usaA: true
                    function mostrar(u) {                // la nueva entra por encima cuando ya cargó (fundido cruzado)
                        if (!u || String(visorElige.usaA ? imgA.source : imgB.source) === u) return
                        if (visorElige.usaA) imgB.source = u; else imgA.source = u
                        visorElige.usaA = !visorElige.usaA
                    }
                    Connections { target: hc; function onFotoActualChanged() { visorElige.mostrar(hc.fotoActual) } }
                    Component.onCompleted: visorElige.mostrar(hc.fotoActual)
                    // la que se va espera a que la nueva cargue: nunca un visor vacío
                    Image {
                        id: imgA
                        anchors.fill: parent; fillMode: Image.PreserveAspectCrop
                        asynchronous: true; cache: true; autoTransform: true; sourceSize.width: raiz.px(900)
                        scale: 1.06 + 0.035 * hc.deriva
                        transform: Translate { x: (hc.deriva - 0.5) * raiz.px(18); y: (0.5 - hc.deriva) * raiz.px(8) }
                        opacity: status === Image.Ready && (visorElige.usaA || imgB.status !== Image.Ready) ? 1 : 0
                        visible: opacity > 0.01; z: visorElige.usaA ? 1 : 0
                        Behavior on opacity { NumberAnimation { duration: 620; easing.type: Easing.InOutQuad } }
                    }
                    Image {
                        id: imgB
                        anchors.fill: parent; fillMode: Image.PreserveAspectCrop
                        asynchronous: true; cache: true; autoTransform: true; sourceSize.width: raiz.px(900)
                        scale: 1.06 + 0.035 * hc.deriva
                        transform: Translate { x: (hc.deriva - 0.5) * raiz.px(18); y: (0.5 - hc.deriva) * raiz.px(8) }
                        opacity: status === Image.Ready && (!visorElige.usaA || imgA.status !== Image.Ready) ? 1 : 0
                        visible: opacity > 0.01; z: visorElige.usaA ? 0 : 1
                        Behavior on opacity { NumberAnimation { duration: 620; easing.type: Easing.InOutQuad } }
                    }
                }
                Rectangle {                              // antes de poner planos: aún por armar
                    anchors.fill: parent; color: "#0B0D0E"
                    opacity: hc.prepara ? 0.12 : hc.av < 0 ? 0.55 : 0
                    Behavior on opacity { NumberAnimation { duration: 500 } }
                }
                Rectangle {
                    anchors.bottom: parent.bottom; width: parent.width; height: parent.height * 0.42
                    gradient: Gradient {
                        GradientStop { position: 0; color: "transparent" }
                        GradientStop { position: 1; color: Qt.rgba(0, 0, 0, 0.82) }
                    }
                }
                Column {
                    x: raiz.px(22); anchors.bottom: parent.bottom; anchors.bottomMargin: raiz.px(20)
                    width: parent.width - raiz.px(44); spacing: raiz.px(4)
                    Text {
                        id: tituloV
                        width: parent.width; elide: Text.ElideRight
                        text: hc.n ? hc.lista[hc.kv].t || "" : (hc.juicio ? "Eligiendo las tomas" : "Preparando la historia")
                        color: "#FFFFFF"; font.family: raiz.familia; font.pixelSize: raiz.px(34); font.weight: Font.DemiBold
                        onTextChanged: if (!raiz.quieto_) entraT.restart()
                        transform: Translate { id: tY; y: 0 }
                        NumberAnimation { id: entraT; target: tY; property: "y"; from: raiz.px(10); to: 0; duration: 320; easing.type: Easing.OutCubic }
                    }
                    Row {
                        spacing: raiz.px(10)
                        Rectangle {
                            readonly property string zona: hc.n ? hc.lista[hc.kv].z || "" : ""
                            visible: zona !== "" || (hc.prepara && !!hc.actual && hc.actual.nombre !== "")
                            anchors.verticalCenter: parent.verticalCenter
                            width: raiz.px(12); height: width; radius: width / 2
                            color: hc.prepara ? "#5BE37D" : hc.colorDe(zona)       // eligiendo: la que se ve, sirve
                        }
                        Text {
                            anchors.verticalCenter: parent.verticalCenter
                            text: {
                                if (!hc.n)
                                    return hc.actual && hc.actual.nombre ? hc.corto(hc.actual.nombre) + "  ·  sirve: " + hc.actual.texto
                                         : hc.juicio ? "" : "mientras DaVinci se prepara"
                                var c = hc.lista[hc.kv], l = []
                                if (c.h) l.push("Pasó a las " + c.h)
                                if (hc.av < 0) l.push("por armar")
                                else { if (c.a) l.push(c.a); if (c.b) l.push(c.b) }
                                return l.join("  ·  ")
                            }
                            color: "#D9E1E3"; font.family: raiz.familia; font.pixelSize: raiz.px(20)
                        }
                        Item {                               // en vivo: su sonido (las barras siguen al avance)
                            visible: hc.n > 0 && !!hc.lista[hc.kv].vivo && hc.av >= 0
                            anchors.verticalCenter: parent.verticalCenter
                            width: 7 * raiz.px(7); height: raiz.px(22)
                            Repeater {
                                model: 7
                                Rectangle {
                                    x: index * raiz.px(7); width: raiz.px(4); radius: width / 2
                                    height: raiz.px(5) + raiz.px(17) * (0.5 + 0.5 * Math.sin((hc.llenando ? hc.fase * 6.2832 * 3 : 0) + hc.av * 41 + index * 1.7))
                                    anchors.verticalCenter: parent.verticalCenter
                                    color: "#5BE37D"
                                }
                            }
                        }
                    }
                }
                Rectangle {                              // el segundo del video, como el visor de DaVinci
                    visible: !hc.prepara
                    anchors.right: parent.right; anchors.top: parent.top; anchors.margins: raiz.px(14)
                    width: tcV.implicitWidth + raiz.px(22); height: raiz.px(32); radius: height / 2
                    color: Qt.rgba(0, 0, 0, 0.58)
                    Text { id: tcV; anchors.centerIn: parent; text: hc.mmss(pista.tCab); color: "#FF5F57"
                        font.family: raiz.familia; font.pixelSize: raiz.px(18); font.weight: Font.Bold }
                }
                Rectangle {                              // cuánto de este capítulo ya está en la línea
                    anchors.bottom: parent.bottom; height: raiz.px(4)
                    width: parent.width * (hc.av < 0 ? 0 : hc.pctK); color: raiz.oro
                }
            }

            // ---- a la izquierda: lo puesto (eligiendo: cuántas tomas sirven y por qué quedan fuera las otras)
            Column {
                x: 0; width: visor.x - raiz.px(36)
                anchors.verticalCenter: visor.verticalCenter
                spacing: raiz.px(6)
                opacity: hc.prepara && !hc.juicio ? 0 : 1
                Behavior on opacity { NumberAnimation { duration: 400 } }
                Text {
                    width: parent.width; elide: Text.ElideRight
                    text: hc.prepara ? String(hc.juicio ? hc.juicio.sirve : 0) : hc.listos + " de " + hc.n
                    color: raiz.oro; font.family: raiz.familia; font.pixelSize: raiz.px(60); font.weight: Font.Bold
                }
                Text {
                    width: parent.width; elide: Text.ElideRight
                    text: hc.prepara ? "tomas sirven" : "capítulos en la línea"
                    color: "#C9D2D5"; font.family: raiz.familia; font.pixelSize: raiz.px(22)
                }
                Item { width: 1; height: raiz.px(18) }
                Text {
                    width: parent.width; elide: Text.ElideRight
                    text: hc.prepara ? (hc.juicio ? hc.juicio.fuera + " fuera" : "") : hc.planosPuestos + " planos"
                    color: "#F7FAFA"; font.family: raiz.familia; font.pixelSize: raiz.px(34); font.weight: Font.DemiBold
                }
                Text {
                    width: parent.width; elide: Text.ElideRight
                    text: !hc.prepara ? "de " + hc.planosTodos + " en DaVinci"
                        : !hc.juicio ? "" : hc.juicio.fuera > 0 ? hc.motivosTop(hc.juicio.motivos) : "de " + hc.juicio.n + " revisadas"
                    color: raiz.tenue; font.family: raiz.familia; font.pixelSize: raiz.px(20)
                }
            }

            // ---- a la derecha, eligiendo: el veredicto de cada toma, la más nueva arriba (la del visor, en dorado)
            Item {
                id: listaT
                readonly property var filasT: hc.prepara ? hc.tomas.slice(-listaC.filas).reverse() : []
                readonly property int nueva: listaT.filasT.length ? listaT.filasT[0].id : -1
                property int vista: -1                   // la última que ya entró: solo la nueva se desliza
                visible: listaT.filasT.length > 0
                x: listaC.x; width: listaC.width
                y: visor.y + Math.max(0, (visor.height - listaC.filas * listaC.altoFila) / 2)
                height: listaT.filasT.length * listaC.altoFila
                clip: true
                Column {
                    Repeater {
                        model: listaT.filasT
                        Item {
                            id: ft
                            readonly property bool sirve: modelData.veredicto !== "fuera"
                            readonly property bool enVisor: hc.actual !== null && hc.actual.nombre === modelData.archivo
                            width: listaT.width; height: listaC.altoFila
                            opacity: index === 0 ? 1 : Math.max(0.35, 1 - index * 0.07)
                            transform: Translate { id: ftX; x: 0 }
                            NumberAnimation { id: entraF; target: ftX; property: "x"; from: raiz.px(26); to: 0; duration: 360; easing.type: Easing.OutCubic }
                            Component.onCompleted: {
                                if (index === 0 && modelData.id !== listaT.vista) {
                                    listaT.vista = modelData.id
                                    if (!raiz.quieto_) entraF.start()
                                }
                            }
                            Rectangle {                      // sirve: palomita · fuera: aro rojo con su x
                                id: marcaT
                                anchors.verticalCenter: parent.verticalCenter
                                width: raiz.px(26); height: width; radius: width / 2
                                color: ft.sirve ? "#F4F5F5" : "transparent"
                                border.width: ft.sirve ? 0 : raiz.px(2)
                                border.color: "#E5705F"
                                Image {
                                    anchors.centerIn: parent; width: parent.width * (ft.sirve ? 0.62 : 0.5); height: width
                                    source: ft.sirve ? "image://icono/check/0B0D0E/" + Math.round(width) : "image://icono/x/E5705F/" + Math.round(width)
                                    sourceSize: Qt.size(width * 4, height * 4)
                                }
                            }
                            Text {
                                x: marcaT.width + raiz.px(12); anchors.verticalCenter: parent.verticalCenter
                                width: parent.width - x; elide: Text.ElideRight
                                text: hc.corto(modelData.archivo) + (modelData.texto ? "  ·  " + modelData.texto : "")
                                color: ft.enVisor ? raiz.oro : ft.sirve ? "#F7FAFA" : "#E59A8F"
                                font.family: raiz.familia; font.pixelSize: raiz.px(19)
                                font.weight: ft.enVisor ? Font.DemiBold : Font.Normal
                            }
                        }
                    }
                }
            }

            // ---- a la derecha: los capítulos, con el que se llena siempre a la vista
            Item {
                id: listaC
                readonly property real altoFila: raiz.px(42)
                readonly property int filas: Math.max(3, Math.floor(visor.height / listaC.altoFila))
                readonly property int desde: Math.max(0, Math.min(hc.n - listaC.filas, hc.kv - 2))
                x: visor.x + visor.width + raiz.px(36); width: parent.width - x
                y: visor.y + (visor.height - height) / 2
                height: Math.min(hc.n, listaC.filas) * listaC.altoFila
                clip: true
                Column {
                    y: -listaC.desde * listaC.altoFila
                    Behavior on y { NumberAnimation { duration: 480; easing.type: Easing.OutCubic } }
                    Repeater {
                        model: hc.lista
                        Item {
                            id: fl
                            readonly property real p: hc.av - index
                            readonly property bool listo: fl.p >= 0.999
                            readonly property bool llena: fl.p >= 0 && !fl.listo
                            width: listaC.width; height: listaC.altoFila
                            Rectangle {                      // hecho: palomita · se llena: aro dorado · por armar: vacío
                                id: marcaF
                                anchors.verticalCenter: parent.verticalCenter
                                width: raiz.px(26); height: width; radius: width / 2
                                color: fl.listo ? "#F4F5F5" : "transparent"
                                border.width: fl.listo ? 0 : raiz.px(2)
                                border.color: fl.llena ? raiz.oro : Qt.rgba(1, 1, 1, 0.25)
                                Behavior on color { ColorAnimation { duration: 300 } }
                                Image {
                                    anchors.centerIn: parent; width: parent.width * 0.62; height: width
                                    visible: fl.listo
                                    source: "image://icono/check/0B0D0E/" + Math.round(width)
                                    sourceSize: Qt.size(width * 4, height * 4)
                                }
                                Rectangle {
                                    anchors.centerIn: parent; width: parent.width * 0.42 * (0.4 + 0.6 * hc.cl(fl.p)); height: width; radius: width / 2
                                    color: raiz.oro; visible: fl.llena
                                }
                                Rectangle {                  // su halo: late mientras DaVinci lo llena
                                    anchors.centerIn: parent; width: parent.width; height: width; radius: width / 2
                                    color: "transparent"; border.width: raiz.px(2); border.color: raiz.oro
                                    visible: fl.llena && hc.llenando
                                    scale: visible ? 1 + 0.7 * hc.fase : 1
                                    opacity: visible ? 0.8 * (1 - hc.fase) : 0
                                }
                            }
                            Text {
                                x: marcaF.width + raiz.px(12); anchors.verticalCenter: parent.verticalCenter
                                width: parent.width - x - durF.width - raiz.px(10); elide: Text.ElideRight
                                text: modelData.t || ""
                                color: fl.llena ? raiz.oro : (fl.listo ? "#F7FAFA" : Qt.rgba(1, 1, 1, 0.45))
                                font.family: raiz.familia; font.pixelSize: raiz.px(21); font.weight: fl.llena ? Font.DemiBold : Font.Normal
                                Behavior on color { ColorAnimation { duration: 300 } }
                            }
                            Text {
                                id: durF
                                anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                                text: hc.mmss(hc.segs[index] || 0)
                                color: raiz.tenue; font.family: raiz.familia; font.pixelSize: raiz.px(17)
                            }
                        }
                    }
                }
            }

            // ---- el día real: sus momentos con la hora y una marca por capítulo
            Item {
                id: dia
                visible: hc.hayDia
                opacity: hc.altoDia / raiz.px(58)
                y: visor.height + raiz.px(22)
                width: parent.width; height: hc.altoDia
                readonly property real x0: pista.x0
                readonly property real w: width - x0
                function dx(m) { return dia.x0 + (m - hc.d0) / Math.max(1, hc.d1 - hc.d0) * dia.w }
                Text {
                    y: raiz.px(20); text: "DÍA"; color: raiz.tenue
                    font.family: raiz.familia; font.pixelSize: raiz.px(14); font.weight: Font.DemiBold; font.letterSpacing: 1
                }
                Repeater {                               // las horas
                    model: {
                        if (!hc.hayDia) return []
                        var span = hc.d1 - hc.d0, paso = span <= 360 ? 60 : span <= 720 ? 120 : 180, r = []
                        for (var m = Math.ceil(hc.d0 / paso) * paso; m <= hc.d1; m += paso) r.push(m)
                        return r
                    }
                    Text {
                        x: dia.dx(modelData) - width / 2; y: 0
                        text: hc.hhmm(modelData); color: Qt.rgba(1, 1, 1, 0.42)
                        font.family: raiz.familia; font.pixelSize: raiz.px(13)
                    }
                }
                Repeater {                               // los momentos
                    model: hc.bandas
                    Rectangle {
                        x: dia.dx(modelData[1]); y: raiz.px(19)
                        width: Math.max(raiz.px(6), dia.dx(modelData[2]) - x - raiz.px(3)); height: raiz.px(22); radius: height / 2
                        color: Qt.rgba(1, 1, 1, 0.04)
                        border.width: 1; border.color: Qt.darker(hc.colorDe(modelData[0]), 1.4)
                        Rectangle { anchors.fill: parent; radius: parent.radius; color: hc.colorDe(modelData[0]); opacity: 0.38 }
                        Text {
                            anchors.centerIn: parent; visible: parent.width > implicitWidth + raiz.px(16)
                            text: hc.nombreZ(modelData[0]) + "  ·  " + hc.hhmm(modelData[1])
                            color: "#FFFFFF"; font.family: raiz.familia; font.pixelSize: raiz.px(13); font.weight: Font.DemiBold
                        }
                    }
                }
                Repeater {                               // la marca de cada capítulo a su hora
                    model: hc.lista
                    Rectangle {
                        readonly property real m: hc.minutos[index] !== undefined ? hc.minutos[index] : -1
                        visible: m >= 0
                        x: dia.dx(m) - width / 2; y: raiz.px(46)
                        width: raiz.px(12); height: width; radius: width / 2
                        color: hc.av - index >= 0 ? hc.colorDe(modelData.z || "") : "#2A2E32"
                        border.width: raiz.px(2); border.color: "#0B0D0E"
                        scale: index === hc.kv && hc.av >= 0 && hc.av < hc.n ? 1.45 : 1
                        Behavior on scale { NumberAnimation { duration: 380; easing.type: Easing.OutBack; easing.overshoot: 2 } }
                        Behavior on color { ColorAnimation { duration: 300 } }
                        Rectangle {                          // su halo, mientras se llena
                            anchors.centerIn: parent; width: parent.width; height: width; radius: width / 2
                            color: "transparent"; border.width: raiz.px(1.5); border.color: parent.color
                            visible: index === hc.kv && hc.llenando
                            scale: visible ? 1 + 1.6 * hc.fase : 1
                            opacity: visible ? 0.9 * (1 - hc.fase) : 0
                        }
                    }
                }
            }
            Item {                                       // los hilos: de la hora del día a su lugar en el video
                id: hilos
                visible: hc.hayDia && !hc.abriendo
                onVisibleChanged: if (visible && !raiz.quieto_) entraHilos.restart()
                NumberAnimation { id: entraHilos; target: hilos; property: "opacity"; from: 0; to: 1; duration: 450; easing.type: Easing.OutCubic }
                y: dia.y; width: parent.width; height: dia.height + hc.altoHilos + pista.yV2
                Repeater {
                    model: hc.lista
                    Shape {
                        id: hilo
                        readonly property real m: hc.minutos[index] !== undefined ? hc.minutos[index] : -1
                        readonly property real ax: dia.dx(hilo.m)
                        readonly property real ay: raiz.px(56)
                        readonly property real bx: pista.x0 + (hc.cums[index] + hc.segs[index] / 2) / hc.total * pista.w * pista.crece
                        readonly property real by: dia.height + hc.altoHilos + pista.yV2 - raiz.px(2)
                        readonly property bool actual: index === hc.kv && hc.av >= 0 && hc.av < hc.n
                        visible: hilo.m >= 0
                        anchors.fill: parent
                        opacity: hilo.actual ? 1 : (hc.av - index >= 0 ? 0.5 : 0.10)
                        Behavior on opacity { NumberAnimation { duration: 400; easing.type: Easing.OutCubic } }
                        ShapePath {
                            strokeWidth: hilo.actual ? raiz.px(2.5) : raiz.px(1.5)
                            strokeColor: hc.colorDe(hc.lista[index] ? hc.lista[index].z || "" : "")
                            fillColor: "transparent"
                            startX: hilo.ax; startY: hilo.ay
                            PathCubic {
                                x: hilo.bx; y: hilo.by
                                control1X: hilo.ax; control1Y: hilo.ay + (hilo.by - hilo.ay) * 0.6
                                control2X: hilo.bx; control2Y: hilo.by - (hilo.by - hilo.ay) * 0.6
                            }
                        }
                    }
                }
            }

            Rectangle {                                  // la chispa: baja por el hilo del capítulo que se llena
                readonly property real m: hc.minutos[hc.kv] !== undefined ? hc.minutos[hc.kv] : -1
                readonly property real ax: dia.dx(m)
                readonly property real ay: dia.y + raiz.px(56)
                readonly property real bx: pista.x0 + (hc.cums[hc.kv] + hc.segs[hc.kv] / 2) / hc.total * pista.w * pista.crece
                readonly property real by: pista.y + pista.yV2 - raiz.px(2)
                readonly property real u: hc.cl(hc.fase * 1.25)
                function bz(a, b, c, d, s) { var q = 1 - s; return q * q * q * a + 3 * q * q * s * b + 3 * q * s * s * c + s * s * s * d }
                visible: hc.hayDia && hc.llenando && m >= 0 && u < 1
                width: raiz.px(9); height: width; radius: width / 2; color: "#FFFFFF"
                x: bz(ax, ax, bx, bx, u) - width / 2
                y: bz(ay, ay + (by - ay) * 0.6, by - (by - ay) * 0.6, by, u) - height / 2
                opacity: 1 - 0.6 * u
                Rectangle { anchors.centerIn: parent; width: parent.width * 2.4; height: width; radius: width / 2
                    color: raiz.oro; opacity: 0.28 }
            }

            // ---- la línea de tiempo, como la de DaVinci
            Item {
                id: pista
                property real crece: 1                 // 0 -> 1 al llegar: los clips se abren de izquierda a derecha
                y: visor.height + raiz.px(22) + hc.altoDia + hc.altoHilos
                width: parent.width; height: hc.altoPista
                readonly property real x0: raiz.px(46)                  // la columna V2 / V1 / A1 / A2
                readonly property real w: width - x0
                readonly property real altoRegla: raiz.px(24)
                readonly property real yV2: pista.altoRegla + raiz.px(6)
                readonly property real altoV2: raiz.px(26)
                readonly property real yV: pista.yV2 + pista.altoV2 + raiz.px(5)
                readonly property real altoV: raiz.px(62)
                readonly property real yA: pista.yV + pista.altoV + raiz.px(5)
                readonly property real altoA: raiz.px(30)
                readonly property real yA2: pista.yA + pista.altoA + raiz.px(5)
                readonly property real altoA2: raiz.px(24)
                readonly property real tCab: hc.tDe(hc.av)
                Repeater {
                    model: [["V2", pista.yV2, pista.altoV2], ["V1", pista.yV, pista.altoV],
                            ["A1", pista.yA, pista.altoA], ["A2", pista.yA2, pista.altoA2]]
                    Item {
                        y: modelData[1]; width: pista.width; height: modelData[2]
                        Rectangle {
                            width: pista.x0 - raiz.px(8); height: parent.height; radius: raiz.px(6)
                            color: Qt.rgba(1, 1, 1, 0.06)
                            Text { anchors.centerIn: parent; text: modelData[0]; color: raiz.tenue
                                font.family: raiz.familia; font.pixelSize: raiz.px(15); font.weight: Font.DemiBold }
                        }
                        Rectangle { x: pista.x0; width: pista.w; height: parent.height; radius: raiz.px(6); color: Qt.rgba(1, 1, 1, 0.03) }
                    }
                }
                Repeater {                             // la regla: marcas cada 5 s ... 10 min, unas 8
                    model: {
                        if (hc.prepara) return []            // eligiendo: aún no hay duración
                        var pasos = [5, 10, 15, 30, 60, 120, 300, 600], d = 600
                        for (var i = 0; i < pasos.length; i++) if (hc.total / pasos[i] <= 9) { d = pasos[i]; break }
                        var r = []
                        for (var t = 0; t <= hc.total + 0.01; t += d) r.push(t)
                        return r
                    }
                    Item {
                        x: pista.x0 + modelData / hc.total * pista.w; height: pista.altoRegla
                        Rectangle { width: 1; height: raiz.px(8); y: pista.altoRegla - height; color: Qt.rgba(1, 1, 1, 0.3) }
                        Text {
                            x: modelData / hc.total > 0.97 ? -width - raiz.px(4) : raiz.px(4); y: 0
                            text: hc.mmss(modelData); color: Qt.rgba(1, 1, 1, 0.45)
                            font.family: raiz.familia; font.pixelSize: raiz.px(15)
                        }
                    }
                }
                Repeater {                             // los clips: caen a su pista cuando llega el cabezal
                    model: hc.lista
                    Item {
                        id: cl
                        readonly property var c: modelData
                        readonly property int i: index
                        readonly property real lleno: hc.cl(hc.av - index)                // 0 por armar · 1 en la línea
                        readonly property real cae: hc.cl((hc.av - index) * 3)           // 0 -> 1: cae a su pista
                        readonly property bool llena: hc.av - index >= 0 && hc.av - index < 0.999
                        readonly property var imgs: [cl.c.portada || ""].concat(cl.c.fotos || []).filter(function (x) { return !!x })
                        readonly property color tono: hc.colorDe(cl.c.z || "")
                        x: pista.x0 + hc.cums[index] / hc.total * pista.w * pista.crece
                        width: Math.max(raiz.px(8), hc.segs[index] / hc.total * pista.w * pista.crece - raiz.px(2))
                        height: pista.height
                        Rectangle {                        // su hueco, antes de que caiga
                            y: pista.yV; width: parent.width; height: pista.altoV; radius: raiz.px(5)
                            color: "transparent"; border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.10)
                        }
                        Rectangle {                        // V2: el título del capítulo
                            y: pista.yV2 - raiz.px(30) * (1 - hc.rebote(cl.cae))
                            width: Math.min(parent.width, raiz.px(220)); height: pista.altoV2; radius: raiz.px(5)
                            color: "#6C4BC2"; opacity: hc.cl(cl.cae * 2)
                            visible: opacity > 0.01
                            Text {
                                x: raiz.px(7); anchors.verticalCenter: parent.verticalCenter; width: parent.width - raiz.px(10)
                                visible: parent.width > raiz.px(36); elide: Text.ElideRight
                                text: cl.c.t || ""; color: "#FFFFFF"
                                font.family: raiz.familia; font.pixelSize: raiz.px(13); font.weight: Font.DemiBold
                            }
                        }
                        Rectangle {                        // V1: la tira de miniaturas del capítulo
                            id: clipV
                            y: pista.yV - raiz.px(40) * (1 - hc.rebote(cl.cae))
                            width: parent.width; height: pista.altoV
                            radius: raiz.px(5); clip: true
                            color: Qt.darker(cl.tono, 2.2)
                            opacity: hc.cl(cl.cae * 2)
                            visible: opacity > 0.01
                            Row {
                                Repeater {
                                    model: cl.imgs.length ? Math.min(10, Math.max(1, Math.ceil(clipV.width / (pista.altoV * 1.6)))) : 0
                                    Image {
                                        width: pista.altoV * 1.6; height: pista.altoV
                                        source: raiz.fotoDe(cl.imgs[index % cl.imgs.length])
                                        fillMode: Image.PreserveAspectCrop
                                        asynchronous: true; cache: true
                                        sourceSize.width: raiz.px(180)
                                        opacity: status === Image.Ready ? 0.92 : 0
                                        Behavior on opacity { NumberAnimation { duration: 400 } }
                                    }
                                }
                            }
                            Rectangle { width: parent.width; height: raiz.px(5); color: cl.tono }     // su momento
                            Rectangle {                    // lo que DaVinci aún no llena, en sombra
                                x: parent.width * cl.lleno; width: parent.width - x; height: parent.height
                                color: "#0B0D0E"; opacity: 0.7
                            }
                            Rectangle {                    // el brillo que recorre lo ya puesto del que se llena
                                visible: cl.llena && hc.llenando
                                readonly property real ancho: Math.max(raiz.px(20), clipV.width * cl.lleno)
                                x: -width + (ancho + width) * (visible ? hc.fase : 0); width: raiz.px(70); height: parent.height
                                opacity: 0.5
                                gradient: Gradient {
                                    orientation: Gradient.Horizontal
                                    GradientStop { position: 0; color: "transparent" }
                                    GradientStop { position: 0.5; color: Qt.rgba(1, 0.9, 0.65, 0.55) }
                                    GradientStop { position: 1; color: "transparent" }
                                }
                            }
                            Rectangle {                    // el destello al quedar completo
                                id: destello
                                anchors.fill: parent; color: raiz.oro; opacity: 0
                            }
                        }
                        readonly property bool completo: cl.lleno >= 0.999
                        onCompletoChanged: if (completo && hc.vive) destelloA.restart()
                        NumberAnimation { id: destelloA; target: destello; property: "opacity"; from: 0.55; to: 0; duration: 650; easing.type: Easing.OutCubic }
                        Rectangle {                        // A1 en vivo, su voz (verde) · A2 la música (azul)
                            id: clipA
                            y: (cl.c.vivo ? pista.yA : pista.yA2) + raiz.px(24) * (1 - hc.suave(cl.cae))
                            width: parent.width; height: cl.c.vivo ? pista.altoA : pista.altoA2
                            radius: raiz.px(5); clip: true
                            color: cl.c.vivo ? "#1C4A33" : "#1E3150"
                            opacity: hc.cl(cl.cae * 2)
                            visible: opacity > 0.01
                            Repeater {
                                model: Math.max(1, Math.floor(clipA.width / raiz.px(5)))
                                Rectangle {
                                    readonly property real r: Math.abs(Math.sin((index + 1) * 12.9898 + cl.i * 78.233))
                                    x: index * raiz.px(5) + raiz.px(1); width: raiz.px(2); radius: width / 2
                                    height: clipA.height * (cl.c.vivo ? 0.2 + 0.7 * r : 0.35 + 0.35 * r)
                                            * (cl.llena && hc.llenando ? 0.75 + 0.25 * Math.sin(hc.fase * 6.2832 * 2 + index * 0.9) : 1)
                                    anchors.verticalCenter: parent.verticalCenter
                                    color: cl.c.vivo ? "#5BE37D" : "#6FA2EA"; opacity: 0.85
                                }
                            }
                            Rectangle {
                                x: parent.width * cl.lleno; width: parent.width - x; height: parent.height
                                color: "#0B0D0E"; opacity: 0.7
                            }
                        }
                        Rectangle {                        // el que se llena: su marco dorado
                            y: pista.yV2 - raiz.px(2); width: parent.width; height: pista.yA2 + pista.altoA2 - pista.yV2 + raiz.px(4)
                            radius: raiz.px(6); color: "transparent"
                            border.width: raiz.px(2); border.color: raiz.oro
                            opacity: cl.llena ? 1 : 0
                            visible: opacity > 0.01
                            Behavior on opacity { NumberAnimation { duration: 300; easing.type: Easing.OutCubic } }
                        }
                    }
                }
                Item {                                 // (4-dic) eligiendo: la línea espera y un brillo la recorre
                    x: pista.x0; y: pista.yV; width: pista.w; height: pista.altoV
                    clip: true
                    opacity: hc.prepara ? 1 : 0
                    visible: opacity > 0.01
                    Behavior on opacity { NumberAnimation { duration: 400 } }
                    Rectangle {
                        readonly property real ancho: raiz.px(260)
                        x: -ancho + (parent.width + ancho) * hc.fase
                        width: ancho; height: parent.height; radius: raiz.px(5)
                        gradient: Gradient {
                            orientation: Gradient.Horizontal
                            GradientStop { position: 0; color: "transparent" }
                            GradientStop { position: 0.5; color: Qt.rgba(0.886, 0.69, 0.31, 0.22) }
                            GradientStop { position: 1; color: "transparent" }
                        }
                    }
                    Text {
                        anchors.centerIn: parent
                        text: hc.juicio ? "La línea se arma con las tomas que sirven" : "La línea se arma en cuanto DaVinci esté listo"
                        color: Qt.rgba(1, 1, 1, 0.38); font.family: raiz.familia; font.pixelSize: raiz.px(18)
                    }
                }
                Item {                                 // el cabezal rojo, en el segundo que DaVinci ya llenó
                    id: cabezal
                    visible: !hc.prepara
                    x: pista.x0 + (hc.total > 0 ? pista.tCab / hc.total : 0) * pista.w * pista.crece
                    height: pista.height
                    Rectangle {                            // su resplandor respira mientras DaVinci trabaja
                        x: -width / 2; y: pista.altoRegla - raiz.px(2); width: raiz.px(12); height: pista.height - y; radius: width / 2
                        color: "#FF5F57"; visible: hc.llenando
                        opacity: 0.10 + 0.14 * Math.sin(hc.fase * 6.2832)
                    }
                    Rectangle { x: -width / 2; y: pista.altoRegla - raiz.px(2); width: raiz.px(2); height: pista.height - y; color: "#FF5F57" }
                    Rectangle {                            // su tiempo: centrado, sin salirse de la pista
                        x: Math.max(pista.x0 - cabezal.x, Math.min(pista.width - cabezal.x - width, -width / 2))
                        y: -raiz.px(4); width: tCab.implicitWidth + raiz.px(14); height: raiz.px(26); radius: raiz.px(6)
                        color: "#FF5F57"
                        Text { id: tCab; anchors.centerIn: parent; text: hc.mmss(pista.tCab) + " / " + hc.mmss(hc.total)
                            color: "#FFFFFF"; font.family: raiz.familia; font.pixelSize: raiz.px(15); font.weight: Font.DemiBold }
                    }
                }
            }
            Text {                                   // «La historia del 1 min · 4 de 6 capítulos listos»
                id: resumenC
                x: 0; y: pista.y + pista.height + raiz.px(12)
                width: parent.width - filaChips.width - raiz.px(16); elide: Text.ElideRight
                textFormat: Text.StyledText
                text: {
                    if (hc.prepara)
                        return hc.juicio ? "Eligiendo las tomas  ·  <font color='#E2B04F'><b>" + hc.juicio.sirve
                                           + "</b></font> sirven de " + hc.juicio.n + " revisadas"
                                         : "Preparando la historia del video"
                    var ver = hc.caps ? hc.caps.version || "" : ""
                    var v = "La historia " + (/min/.test(ver) ? "del" : "de") + " <b>" + ver + "</b>"
                    if (hc.av < 0)
                        return v + "  ·  " + hc.n + " capítulos  ·  en el orden real del día"
                    if (hc.listos >= hc.n)
                        return v + "  ·  <font color='#E2B04F'><b>sus " + hc.n + " capítulos</b></font> ya están en DaVinci"
                    return v + "  ·  <font color='#E2B04F'><b>" + hc.listos + " de " + hc.n
                           + "</b></font> capítulos listos  ·  en el orden real del día"
                }
                color: "#DDE4E6"; font.family: raiz.familia; font.pixelSize: raiz.px(26)
            }
            Row {                                    // lo que ya se sabe: tomas que sirven y videos armados
                id: filaChips
                anchors.right: parent.right; y: resumenC.y - raiz.px(4)
                spacing: raiz.px(10)
                Rectangle {
                    visible: !!hc.juicio && !hc.prepara      // eligiendo ya lo dice el resumen
                    height: raiz.px(42); width: tj.implicitWidth + raiz.px(32); radius: height / 2
                    color: Qt.rgba(1, 1, 1, 0.06); border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.10)
                    Text {
                        id: tj
                        anchors.centerIn: parent
                        text: hc.juicio ? hc.juicio.sirve + " tomas sirven  ·  " + hc.juicio.fuera + " fuera" : ""
                        color: "#C9D2D5"; font.family: raiz.familia; font.pixelSize: raiz.px(21)
                    }
                }
                Repeater {
                    model: (raiz.eventos.armadas || []).length
                    Rectangle {
                        id: chipA
                        readonly property var a: (raiz.eventos.armadas || [])[index] || null
                        height: raiz.px(42); width: filaA.implicitWidth + raiz.px(30); radius: height / 2
                        color: Qt.rgba(1, 1, 1, 0.06); border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.10)
                        scale: raiz.quieto_ ? 1 : 0.7
                        opacity: raiz.quieto_ ? 1 : 0
                        Component.onCompleted: if (!raiz.quieto_) { chipA.scale = 1; chipA.opacity = 1 }
                        Behavior on scale { NumberAnimation { duration: 380; easing.type: Easing.OutBack; easing.overshoot: 1.8 } }
                        Behavior on opacity { NumberAnimation { duration: 300; easing.type: Easing.OutCubic } }
                        Row {
                            id: filaA
                            anchors.centerIn: parent
                            spacing: raiz.px(8)
                            Rectangle {
                                anchors.verticalCenter: parent.verticalCenter
                                width: raiz.px(26); height: width; radius: width / 2; color: "#F4F5F5"
                                Image { anchors.centerIn: parent; width: parent.width * 0.62; height: width
                                    source: "image://icono/check/0B0D0E/" + Math.round(width); sourceSize: Qt.size(width * 4, height * 4) }
                            }
                            Text {
                                anchors.verticalCenter: parent.verticalCenter
                                text: chipA.a ? chipA.a.nombre + "  ·  " + chipA.a.clips + " clips" : ""
                                color: "#C9D2D5"; font.family: raiz.familia; font.pixelSize: raiz.px(21)
                            }
                        }
                    }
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
                    visible: !hojasFin.visible
                    text: "o doble clic en un video para verlo"
                    color: raiz.tenue; font.family: raiz.familia; font.pixelSize: raiz.px(27) }
                // (3-dic, VISTO en la captura de la persona: la hoja de «cosas para revisar» iba anclada abajo y, con la
                // ventana baja, tapaba el texto y el botón) va en la fila del botón, chica, en vez del «doble clic»
                HojasRevisar { id: hojasFin; anchors.verticalCenter: parent.verticalCenter; alto: raiz.px(64); enFila: true }
            }
        }
    }

    // (1.9.38, «revisión final más estricta») la hoja con el cuadro de cada aviso de la IA (revision_ia.hoja_revisar),
    // por video: se abre con un clic. Solo si la IA encontró algo.
    component HojasRevisar: Row {
        id: hr
        property real alto: raiz.px(220)
        property bool enFila: false            // (3-dic) chica, junto a «Abrir carpeta»: miniatura y texto al lado
        readonly property var hojas: raiz.eventos.hojas || []
        visible: hojas.length > 0
        spacing: raiz.px(24)
        Repeater {
            model: hr.hojas
            Grid {
                id: hoja
                columns: hr.enFila ? 2 : 1
                spacing: raiz.px(hr.enFila ? 14 : 8)
                verticalItemAlignment: Grid.AlignVCenter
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
                Column {
                    spacing: raiz.px(4)
                    Text { width: hr.enFila ? implicitWidth : Math.round(hr.alto * 16 / 9); elide: Text.ElideRight
                        horizontalAlignment: hr.enFila ? Text.AlignLeft : Text.AlignHCenter
                        text: modelData.n + (modelData.n === 1 ? " cosa para revisar" : " cosas para revisar") + "  ·  clic para ver"
                        color: "#F3D58C"; font.family: raiz.familia; font.pixelSize: raiz.px(24); font.weight: Font.DemiBold
                        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: raiz.abrirArchivo(modelData.ruta) } }
                    Text { visible: !hr.enFila; width: Math.round(hr.alto * 16 / 9); elide: Text.ElideMiddle; horizontalAlignment: Text.AlignHCenter
                        text: modelData.video; color: raiz.tenue; font.family: raiz.familia; font.pixelSize: raiz.px(22) }
                }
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
