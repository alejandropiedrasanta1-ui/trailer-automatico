// (1.7, la persona: «QML por partes: los popups») El popup de la ventana en QML: lo de atras borroso (una foto de la
// ventana que pone Python), la tarjeta de vidrio con filo dorado que respira, el emblema con su aro de luz, el titulo,
// el texto, una forma (trailer / nombre / videos) y los botones en pastilla (verde el principal, con su brillo).
// Python (barra_qml.PopupQML) llama abrir(...) y espera la señal respuesta(boton, json de la forma).
import QtQuick
import QtQuick.Shapes
import QtQuick.Effects

Item {
    id: raiz
    property real escala: 0.6
    property string familia: "Segoe UI"
    property string fondo: ""
    property string titulo: ""
    property string texto: ""
    property var botones: ["Entendido"]
    property string tipo: "info"
    property int primario: 0
    property int esc: 0
    property string forma: ""
    property var datos: ({})
    property bool cerrando: false
    // (25-dic) el estilo «Isla» de la ventana (isla.py lo pone): la misma tarjeta, negra y lisa sobre fondo claro, y el blanco donde va el oro
    property bool isla: false
    readonly property color oro: isla ? "#FFFFFF" : "#E2B04F"
    readonly property string oroHex: isla ? "FFFFFF" : "E2B04F"
    readonly property color rojo: isla ? "#FF7A7F" : "#E5534B"
    readonly property string tinta: isla ? "#000000" : "#1A1407"                    // la letra sobre lo elegido
    function gris(c) { return isla ? "#A9A9B0" : c }                                // los grises azulados de siempre, neutros en Isla
    function campoC(activo) { return isla ? (activo ? "#242428" : "#1E1E21") : Qt.rgba(1, 1, 1, activo ? 0.06 : 0.04) }      // un cuadro para escribir
    function campoB(activo) { return activo ? (isla ? "#8E8E95" : oro) : isla ? "#1E1E21" : Qt.rgba(1, 1, 1, 0.18) }         // y su borde
    // los botones con aire hasta la esquina, que en Isla es más redonda; si en fila no caben, uno debajo de otro
    FontMetrics { id: letraB; font.family: raiz.familia; font.pixelSize: px(34); font.weight: Font.DemiBold }
    readonly property real filaAncho: { var a = 0, l = botonesVistos || []; for (var i = 0; i < l.length; i++) a += Math.max(px(250), letraB.advanceWidth(esLic ? qsTr(l[i]) : l[i]) + px(54) * 2); return a + px(18) * Math.max(0, l.length - 1) }
    readonly property bool partidos: isla && filaAncho > Math.min(width - px(48), px(1500)) - px(230)
    readonly property real botonAncho: { var a = px(560), l = botonesVistos || []; for (var i = 0; i < l.length; i++) a = Math.max(a, letraB.advanceWidth(esLic ? qsTr(l[i]) : l[i]) + px(54) * 2); return a }
    signal respuesta(int boton, string json)
    function px(v) { return Math.round(v * escala) }

    readonly property var colorTipo: ({ "aviso": "F2B84B", "pregunta": oroHex, "info": "FFFFFF", "error": isla ? "FF7A7F" : "E5534B", "ok": isla ? "FFFFFF" : "5CD69A" })
    // (21-dic, la persona: «mejora todos los pop ups emergentes») un aviso de que algo SALIÓ BIEN («Listo…», «Videos
    // listos», «Hecho…») lleva la palomita verde y no la «i»: se reconoce de un vistazo
    readonly property string tipoVisto: tipo === "info" && /^\s*(listo|lista|hecho|terminad|guardad|videos? listos?|prueba enviada)/i.test(titulo) ? "ok" : tipo
    readonly property string colorEmblema: colorTipo[tipoVisto] || "FFFFFF"
    // el aro del emblema, del color de lo que pasa: rojo un fallo, ámbar un aviso, verde lo que salió bien; dorado lo demás
    readonly property color colorAro: isla ? (tipoVisto === "error" ? "#E5484D" : tipoVisto === "aviso" ? "#F2B84B" : "#4A4A50") : tipoVisto === "error" ? "#E5534B" : tipoVisto === "aviso" ? "#F2B84B"
                                    : tipoVisto === "ok" ? "#5CD69A" : "#C9A267"
    // el título sin el punto final («DaVinci no contestó.» -> «DaVinci no contestó»); los puntos suspensivos se quedan
    readonly property string tituloVisto: /[^.]\.$/.test(titulo) ? titulo.slice(0, -1) : titulo

    // (24-dic, la persona: «menos texto es mejor, en vez de texto motion graphics») de qué va el aviso, dibujado en el emblema
    // (datos.icono, con su gesto), cuánto (datos.aro, 0-1: el aro) y lo largo (datos.mas), guardado tras la flecha
    readonly property string icono: !esLic && datos && datos.icono ? datos.icono : ""
    readonly property real aro: datos && datos.aro !== undefined && datos.aro !== null ? Number(datos.aro) : -1
    readonly property string mas: datos && datos.mas ? String(datos.mas) : ""
    property bool masAbierto: false
    property real aroVisto: 0
    NumberAnimation { id: llenaAro; target: raiz; property: "aroVisto"; from: 0; to: Math.max(0, raiz.aro); duration: raiz._quieto ? 0 : 900; easing.type: Easing.OutCubic }

    // el resultado de la forma (lo llenan los formularios)
    property var resultado: ({})

    // ---- (24-dic, la persona: «3 días de prueba gratis y luego la licencia o que lo compren» y «menos texto, motion graphics») la
    // forma «licencia»: el anillo (LicenciaAro) en vez del emblema, dos palabras y los botones. Va de la prueba a la clave SIN cerrar el
    // aviso: datos.modo dice por dónde empieza y resultado.modo por dónde va. Los tres botones son siempre lo principal, lo otro y salir
    readonly property bool esLic: forma === "licencia"
    readonly property bool esNombre: forma === "nombre"
    readonly property string modoL: esLic ? (resultado.modo || datos.modo || "clave") : ""
    readonly property var licencias: ({
        "ofrecer": ["Prueba gratis", ["Empezar", "Tengo una clave", "Ahora no"]],
        "prueba": ["Prueba gratis", ["Comprar", "Tengo una clave", "Cerrar"]],
        "terminada": ["Tu prueba terminó", ["Comprar", "Tengo una clave", "Ahora no"]],
        "reloj": ["Corrige la fecha", ["Ya está", "Tengo una clave", "Ahora no"]],
        "clave": ["Tu clave", ["Activar", "Comprar", "Ahora no"]] })
    readonly property var licencia: licencias[modoL] || licencias["clave"]
    readonly property var botonesVistos: esLic ? licencia[1] : botones
    readonly property string claveL: String(resultado.clave || "").replace(/\s+/g, "").toUpperCase()
    function pulsar(i) {
        if (esLic && i === 1 && modoL !== "clave") { var r = Object.assign({}, resultado); r.modo = "clave"; resultado = r; return }
        cerrar(i)
    }

    // (1.8.4, auditoria) las animaciones que respiran (resplandor, aro, destello) solo con el aviso ABIERTO: el
    // QQuickWidget escondido sigue «visible» para QML y corrian 60 veces por segundo desde que arrancaba el programa
    property bool abierto: false
    readonly property bool _quieto: typeof quieto !== "undefined" && quieto
    // (7-dic, MEDIDO con medir_fluidez reposo: un aviso abierto y quieto pintaba 77-90 cuadros por segundo —el
    // resplandor, el aro y el destello— y la ventana gastaba 26 % de procesador; VISTO en el registro de la persona: el de
    // «El armado quedó a medias» se quedó abierto horas, con 9 trabones de 1-3 s) a los 20 s sin mover el ratón encima
    // lo que respira se queda quieto; al moverlo vuelve
    property bool _dormido: false
    readonly property bool _vivo: abierto && !_quieto && !_dormido
    Timer { id: sueno; interval: 20000; running: raiz.abierto && !raiz._dormido; onTriggered: raiz._dormido = true }
    function despertar() { if (_dormido) _dormido = false; sueno.restart() }
    HoverHandler { onPointChanged: raiz.despertar() }
    function abrir() {
        cerrando = false
        _dormido = false
        abierto = true
        resultado = JSON.parse(JSON.stringify(datos || {}))
        velo.opacity = 0; tarjeta.opacity = 0; baja.y = _quieto ? 0 : px(24)
        heroe.opacity = 1
        if (esLic) heroe.entra()
        masAbierto = false; aroVisto = 0
        if (aro >= 0) llenaAro.restart()
        tarjeta.scale = _quieto ? 1 : 0.96            // (1.8.4) entra creciendo un poco, como los avisos de Apple
        simbolo.scale = _quieto ? 1 : 0.45
        sacude.x = 0
        sale.stop()                 // (1.7.8) si aun se estaba cerrando, no pelean por las mismas propiedades
        saleIsla.stop()
        respingo.stop()
        tarjeta.abre = 1; contenido.opacity = 1; contenido.scale = 1; pieza.opacity = 1
        if (isla) {                 // (25-dic) la pieza nace chica en el centro y se abre; lo de dentro llega cuando ya le hizo sitio
            baja.y = 0; tarjeta.scale = 1; simbolo.scale = 1
            if (!_quieto) { tarjeta.opacity = 1; tarjeta.abre = 0; contenido.opacity = 0; contenido.scale = 0.97; pieza.opacity = 0 }
            entraIsla.restart()
        } else entra.restart()
        foco.forceActiveFocus()
    }
    function cerrar(i) {
        if (cerrando) return
        cerrando = true
        elegido = i
        entra.stop()                // (1.7.8) Esc a media entrada: sale desde donde estaba
        entraIsla.stop()
        respingo.stop()             // (mejora 1113) no pelean por la escala de la tarjeta
        if (modoL === "ofrecer" && i === 0 && !_quieto && (isla || (datos.destino || []).length === 3)) {
            var p = heroe.mapToItem(raiz, 0, 0), q = heroe.mapToItem(raiz, heroe.width, 0)
            aroVuela.de = [p.x, p.y, q.x - p.x]; heroe.opacity = 0; vuelo.restart()
        } else if (isla) saleIsla.restart()
        else sale.restart()
    }
    property int elegido: -1
    // (24-dic) la prueba empieza: el anillo sale de la tarjeta y vuela a su sitio, arriba, junto a minimizar (datos.destino: x, y, lado)
    LicenciaAro {
        id: aroVuela; objectName: "aroVuela"
        tono: raiz.oro; isla: raiz.isla
        property real marcha: 0
        chico: k
        property var de: [0, 0, 100]
        // (25-dic) en Isla lo que queda de la prueba vive en Ajustes: vuela a su icono, en el menú de abajo (Isla.qml, menu), y ahí se funde
        readonly property real ki: Math.max(0.36, Math.min(raiz.width / 1600, raiz.height / 900))
        readonly property var a: raiz.isla ? [raiz.width / 2 + 89 * ki, raiz.height / 2 + 350 * ki, 44 * ki] : raiz.datos.destino || de
        opacity: raiz.isla ? Math.min(1, (1 - marcha) / 0.14) : 1
        readonly property real k: marcha < 0.5 ? 4 * marcha * marcha * marcha : 1 - Math.pow(-2 * marcha + 2, 3) / 2
        z: 20; visible: vuelo.running
        width: de[2] + (a[2] - de[2]) * k; height: width
        x: de[0] + (a[0] - de[0]) * k; y: de[1] + (a[1] - de[1]) * k + Math.sin(Math.PI * k) * raiz.px(60)
        modo: "ofrecer"; dibuja: 1; vivo: false; letra: raiz.familia
    }
    SequentialAnimation {
        id: vuelo
        ParallelAnimation {
            NumberAnimation { target: tarjeta; property: "opacity"; to: 0; duration: 170; easing.type: Easing.OutQuad }
            NumberAnimation { target: tarjeta; property: "scale"; to: 0.97; duration: 200; easing.type: Easing.OutCubic }
            NumberAnimation { target: velo; property: "opacity"; to: 0; duration: 430; easing.type: Easing.InOutQuad }
            NumberAnimation { target: aroVuela; property: "marcha"; from: 0; to: 1; duration: 640 }
        }
        ScriptAction { script: { raiz.abierto = false; raiz.respuesta(raiz.elegido, JSON.stringify(raiz.resultado)) } }
    }

    // (25-dic) Isla: la pieza se abre en 420 ms, con la salida larga y sin rebote, y se cierra en 200
    ParallelAnimation {
        id: entraIsla
        NumberAnimation { target: velo; property: "opacity"; to: 1; duration: 260; easing.type: Easing.OutCubic }
        NumberAnimation { target: tarjeta; property: "opacity"; to: 1; duration: 240; easing.type: Easing.OutCubic }
        NumberAnimation { target: pieza; property: "opacity"; to: 1; duration: 60 }
        NumberAnimation { target: tarjeta; property: "abre"; to: 1; duration: 420; easing.type: Easing.BezierSpline; easing.bezierCurve: [0.2, 0.9, 0.24, 1, 1, 1] }
        SequentialAnimation {
            PauseAnimation { duration: raiz._quieto ? 0 : 100 }
            ParallelAnimation {
                NumberAnimation { target: contenido; property: "opacity"; to: 1; duration: 220; easing.type: Easing.OutCubic }
                NumberAnimation { target: contenido; property: "scale"; to: 1; duration: 320; easing.type: Easing.OutQuint }
            }
        }
    }
    SequentialAnimation {
        id: saleIsla
        ParallelAnimation {
            NumberAnimation { target: contenido; property: "opacity"; to: 0; duration: 70; easing.type: Easing.OutQuad }
            SequentialAnimation {       // (la pieza espera a que lo de dentro se apague: encogiéndose a la vez, lo blanco se salía de ella)
                PauseAnimation { duration: 40 }
                NumberAnimation { target: tarjeta; property: "abre"; to: raiz._quieto ? 1 : 0; duration: 160; easing.type: Easing.InOutQuad }
            }
            SequentialAnimation {
                PauseAnimation { duration: 110 }
                NumberAnimation { target: tarjeta; property: "opacity"; to: 0; duration: 90; easing.type: Easing.OutQuad }
            }
            NumberAnimation { target: velo; property: "opacity"; to: 0; duration: 200; easing.type: Easing.OutQuad }
        }
        ScriptAction { script: { raiz.abierto = false; raiz.respuesta(raiz.elegido, JSON.stringify(raiz.resultado)) } }
    }

    ParallelAnimation {
        id: entra
        NumberAnimation { target: velo; property: "opacity"; to: 1; duration: 240; easing.type: Easing.OutCubic }
        NumberAnimation { target: tarjeta; property: "opacity"; to: 1; duration: 240; easing.type: Easing.OutCubic }
        NumberAnimation { target: baja; property: "y"; to: 0; duration: 260; easing.type: Easing.OutQuint }
        NumberAnimation { target: tarjeta; property: "scale"; to: 1; duration: 260; easing.type: Easing.OutQuint }
        // (21-dic) el emblema entra con un salto corto (antes crecía junto con la tarjeta, sin vida)
        SequentialAnimation {
            PauseAnimation { duration: 90 }
            NumberAnimation { target: simbolo; property: "scale"; to: 1; duration: 420; easing.type: Easing.OutBack; easing.overshoot: 2.4 }
        }
        // (21-dic) un fallo se nota: la tarjeta tiembla una vez, corto (nunca con la ventana quieta de las pruebas)
        SequentialAnimation {
            PauseAnimation { duration: 220 }
            NumberAnimation { target: sacude; property: "x"; to: raiz.tipoVisto === "error" && !raiz._quieto ? px(14) : 0; duration: 55; easing.type: Easing.OutQuad }
            NumberAnimation { target: sacude; property: "x"; to: raiz.tipoVisto === "error" && !raiz._quieto ? -px(10) : 0; duration: 80; easing.type: Easing.InOutQuad }
            NumberAnimation { target: sacude; property: "x"; to: raiz.tipoVisto === "error" && !raiz._quieto ? px(5) : 0; duration: 70; easing.type: Easing.InOutQuad }
            NumberAnimation { target: sacude; property: "x"; to: 0; duration: 90; easing.type: Easing.OutQuad }
        }
    }
    SequentialAnimation {
        id: sale
        ParallelAnimation {
            NumberAnimation { target: velo; property: "opacity"; to: 0; duration: 160; easing.type: Easing.OutQuad }
            NumberAnimation { target: tarjeta; property: "opacity"; to: 0; duration: 140; easing.type: Easing.OutQuad }
            NumberAnimation { target: baja; property: "y"; to: raiz._quieto ? 0 : px(24); duration: 140; easing.type: Easing.OutCubic }
            NumberAnimation { target: tarjeta; property: "scale"; to: raiz._quieto ? 1 : 0.98; duration: 140; easing.type: Easing.OutCubic }
            NumberAnimation { target: sacude; property: "x"; to: 0; duration: 100 }
        }
        ScriptAction { script: { raiz.abierto = false; raiz.respuesta(raiz.elegido, JSON.stringify(raiz.resultado)) } }
    }

    // lo de atras: la ventana borrosa y oscura
    Item {
        id: velo
        anchors.fill: parent
        Image { anchors.fill: parent; source: raiz.fondo; smooth: true; cache: false }
        Rectangle { anchors.fill: parent; color: raiz.isla ? Qt.rgba(0.93, 0.93, 0.945, 0.74) : Qt.rgba(0, 0, 0, 0.62) }
        // lo de atras no recibe clics. (15-dic, mejora 1113) un clic FUERA de la tarjeta: el aviso de un solo botón y sin
        // formulario se cierra como con Esc; si hay que elegir, la tarjeta da un respingo corto («elige un botón»)
        MouseArea {
            anchors.fill: parent; hoverEnabled: true
            onClicked: (m) => {
                if (!raiz._p113 || raiz.cerrando || !raiz.abierto || entra.running || entraIsla.running) return
                var q = tarjeta.mapFromItem(velo, m.x, m.y)
                if (q.x >= 0 && q.y >= 0 && q.x <= tarjeta.width && q.y <= tarjeta.height) return
                if ((raiz.botones || []).length <= 1 && raiz.forma === "" && raiz.tipo !== "pregunta") raiz.cerrar(raiz.esc)
                else if (raiz.esLic && raiz.modoL === "prueba") raiz.cerrar(raiz.esc)      // (solo se estaba mirando)
                else if (!raiz._quieto) respingo.restart()
            }
        }
    }
    readonly property bool _p113: typeof pulido !== "undefined" && !!pulido.m1113
    SequentialAnimation { id: respingo
        NumberAnimation { target: tarjeta; property: "scale"; to: raiz.isla ? 1.012 : 1.018; duration: 90; easing.type: Easing.OutQuad }
        NumberAnimation { target: tarjeta; property: "scale"; to: 1; duration: 320; easing.type: raiz.isla ? Easing.OutQuint : Easing.OutBack; easing.overshoot: 2.2 } }

    Item {
        id: foco
        anchors.fill: parent
        focus: true
        Keys.onEscapePressed: raiz.cerrar(raiz.esc)
        Keys.onReturnPressed: raiz.cerrar(raiz.primario)
        Keys.onEnterPressed: raiz.cerrar(raiz.primario)
    }

    // ------------------------------------------------------------------ la tarjeta
    Item {
        id: tarjeta
        anchors.centerIn: parent
        // (1.9.96, la persona: «tiene problemas visuales» —captura de «¿Qué tráiler horizontal sale?» con 5 plantillas:
        // las tarjetas se salían del filo dorado y el aviso, más alto que la ventana, quedaba cortado arriba y abajo) con
        // plantillas de tráiler la tarjeta se ensancha hasta 5 por fila; y si aun así no cabe de alto, se achica entera
        // (encaje) para que siempre se vean el emblema y los botones
        readonly property int nPl: raiz.forma === "trailer" ? (raiz.datos.plantillas || []).length : 0
        readonly property real encaje: Math.min(1, (raiz.height - px(40)) / Math.max(1, height))
        transform: [
            Translate { id: baja; y: 0 },
            Translate { id: sacude; x: 0 },
            Scale { origin.x: tarjeta.width / 2; origin.y: tarjeta.height / 2; xScale: tarjeta.encaje; yScale: tarjeta.encaje }
        ]
        width: raiz.forma === "portadas" ? Math.min(raiz.width - px(48), px(1560))
             : raiz.forma === "preparando" ? Math.min(raiz.width - px(48), px(1260))
             : nPl > 0 ? Math.min(raiz.width - px(48), px(140) + Math.max(px(1040), Math.min(nPl, 5) * px(316) - px(16)))
             : raiz.isla ? Math.min(raiz.width - px(48), Math.max(px(raiz.forma === "" ? 900 : 1000), (raiz.partidos ? raiz.botonAncho : raiz.filaAncho) + px(230)))
             : Math.min(raiz.width - px(48), Math.max(px(820), Math.min(px(1180), filaBotones.implicitWidth + px(140))))
        height: contenido.height + (raiz.isla ? px(68) + px(76) : px(50) + px(58))
        property real abre: 1           // Isla: 0 = chica, en el centro; 1 = del todo abierta

        // el resplandor dorado que respira alrededor
        Repeater {
            model: raiz.isla ? 0 : 5
            Rectangle {
                anchors.fill: parent
                anchors.margins: -(px(6) + index * px(7))
                radius: px(64) + index * px(7)
                color: "transparent"
                border.width: px(6)
                border.color: "#E2B04F"
                opacity: (0.09 - index * 0.016) * respira.v
            }
        }
        QtObject { id: respira; property real v: 1.0
            SequentialAnimation on v { running: raiz._vivo; loops: Animation.Infinite
                NumberAnimation { to: 1.6; duration: 1600; easing.type: Easing.InOutSine }
                NumberAnimation { to: 0.8; duration: 1600; easing.type: Easing.InOutSine } } }

        IslaForma {
            id: pieza
            visible: raiz.isla
            readonly property real an: Math.min(px(190), tarjeta.width) * (1 - tarjeta.abre) + tarjeta.width * tarjeta.abre
            readonly property real al: Math.min(px(66), tarjeta.height) * (1 - tarjeta.abre) + tarjeta.height * tarjeta.abre
            caja: Qt.rect((tarjeta.width - an) / 2, (tarjeta.height - al) / 2, an, al)
            radio: Math.min(al / 2, px(104)); sombra: px(130) * (0.35 + 0.65 * tarjeta.abre)
        }
        Rectangle {
            visible: !raiz.isla
            anchors.fill: parent
            radius: px(64)
            border.width: Math.max(1, px(3))
            border.color: "#D9B15C"
            gradient: Gradient {
                // (1.9.33) negro neutro, como el resto (antes verde azulado)
                GradientStop { position: 0.0; color: Qt.rgba(26 / 255, 27 / 255, 28 / 255, 0.98) }
                GradientStop { position: 0.45; color: Qt.rgba(16 / 255, 17 / 255, 18 / 255, 0.98) }
                GradientStop { position: 1.0; color: Qt.rgba(11 / 255, 12 / 255, 13 / 255, 0.99) }
            }
        }

        Column {
            id: contenido
            x: px(raiz.isla ? 88 : 70); y: px(raiz.isla ? 68 : 50)
            width: tarjeta.width - (raiz.isla ? 2 * x : px(140))
            spacing: px(20)

            LicenciaAro {
                id: heroe; objectName: "heroe"
                tono: raiz.oro; isla: raiz.isla
                visible: raiz.esLic
                mal: raiz.modoL === "clave" && raiz.texto !== "" && raiz.claveL !== "" && raiz.claveL === String(raiz.datos.clave || "").replace(/\s+/g, "").toUpperCase()
                anchors.horizontalCenter: parent.horizontalCenter
                width: px(raiz.modoL === "clave" ? 210 : 300); height: width
                // (a sabiendas: una pieza, en una tarjeta quieta; la columna la acompaña mientras el anillo se encoge)
                Behavior on width { enabled: raiz.abierto && !raiz._quieto; NumberAnimation { duration: 320; easing.type: Easing.OutCubic } }  // revisar_qml: ok
                modo: raiz.modoL || "clave"; letra: raiz.familia; vivo: raiz._vivo && raiz.esLic
                parte: raiz.datos.parte || 0; n: raiz.datos.n || 0; que: raiz.datos.que || "días"
                grupos: { var g = raiz.claveL.replace(/^TA-?/, "").match(/[A-Z2-9]{4}/g); return Math.min(4, g ? g.length : 0) }
            }
            // (24-dic) el nombre, en vivo, donde va a salir
            PortadaNombre {
                visible: raiz.esNombre; isla: raiz.isla
                anchors.horizontalCenter: parent.horizontalCenter
                width: visible ? Math.min(parent.width, px(700)) : 0
                nombre: String(raiz.resultado.nombre === undefined ? raiz.datos.nombre || "" : raiz.resultado.nombre)
                iso: raiz.resultado.fecha_mala ? "" : String(raiz.resultado.fecha === undefined ? raiz.datos.fecha || "" : raiz.resultado.fecha)
                tipo: raiz.esNombre ? (raiz.datos.claves || ["xv", "boda"])[raiz.resultado.tipo_i || 0] || "xv" : "boda"
                sin: ({ "boda": "Ana & Luis", "otro": "Tu video" })[tipo] || "Valeria"
                fondo: raiz.datos.portada || ""; letraNombre: raiz.datos.letra || ""; familia: raiz.familia; vivo: raiz._vivo && raiz.esNombre
            }
            // el emblema: circulo con aro dorado y una luz que lo recorre
            // (25-dic) en Isla, un círculo gris liso y su dibujo; elegir algo no lleva la «i» ni la «?»: lo que se elige ya está ahí
            Item {
                visible: !raiz.esLic && !raiz.esNombre && !(raiz.isla && raiz.forma !== "" && raiz.icono === "" && (raiz.tipoVisto === "info" || raiz.tipoVisto === "pregunta"))
                anchors.horizontalCenter: parent.horizontalCenter
                width: px(raiz.isla ? 136 : 150); height: width
                Rectangle {
                    anchors.fill: parent; radius: width / 2
                    color: raiz.isla ? "#1E1E21" : Qt.rgba(0, 0, 0, 0.35)
                    border.width: raiz.isla ? 0 : px(4); border.color: raiz.colorAro
                }
                Rectangle {     // (21-dic) un velo del color del aviso dentro del aro: el tipo se lee antes que el texto
                    visible: !raiz.isla
                    anchors.fill: parent; anchors.margins: px(4); radius: width / 2
                    color: raiz.colorAro; opacity: raiz.tipoVisto === "info" || raiz.tipoVisto === "pregunta" ? 0.06 : 0.13
                }
                Arco { anchors.fill: parent; visible: raiz.isla && raiz.aro >= 0; grosor: px(9); color: "#3A3A3F"; barrido: 360 }
                Arco { anchors.fill: parent; visible: raiz.aro >= 0; grosor: px(9); color: raiz.colorAro; inicio: -90; barrido: 360 * raiz.aroVisto }
                Shape {
                    anchors.fill: parent
                    visible: raiz.aro < 0 && !raiz.isla
                    RotationAnimation on rotation { running: raiz._vivo && raiz.aro < 0 && !raiz.isla; loops: Animation.Infinite; from: 0; to: 360; duration: 2600 }
                    ShapePath {
                        strokeColor: Qt.lighter(raiz.colorAro, 1.35); strokeWidth: px(4); fillColor: "transparent"
                        capStyle: ShapePath.RoundCap
                        PathAngleArc { centerX: px(75); centerY: px(75); radiusX: px(73); radiusY: px(73)
                            startAngle: 0; sweepAngle: 70 }
                    }
                }
                // el simbolo (como el emblema de siempre): ! en triangulo, ? , i, cruz o palomita; entra creciendo
                Item {
                    id: simbolo
                    anchors.fill: parent
                    scale: 1
                    readonly property color col: "#" + raiz.colorEmblema
                    readonly property real s: width
                    Image {     // de qué va, con su gesto: cada 2 s, y solo mientras el aviso está vivo
                        id: dibujo
                        property real f: 0
                        visible: raiz.icono !== ""
                        anchors.centerIn: parent; width: Math.round(simbolo.s * 0.48); height: width
                        source: raiz.icono === "" ? "" : "image://icono/" + raiz.icono + "/" + raiz.colorEmblema + "/" + Math.max(8, width)
                        sourceSize: Qt.size(width * 2, height * 2); smooth: true
                        readonly property bool gira: raiz.icono === "refrescar" || raiz.icono === "reloj" || raiz.icono === "engrane"
                        readonly property bool vibra: raiz.icono === "celular"
                        readonly property bool baja: raiz.icono === "descarga"
                        rotation: gira ? 360 * f : vibra ? 13 * Math.sin(f * Math.PI * 8) * (1 - f) : 0
                        scale: gira || vibra || baja ? 1 : 1 + 0.11 * Math.sin(f * Math.PI)
                        transform: Translate { y: dibujo.baja ? simbolo.s * 0.07 * Math.sin(dibujo.f * Math.PI) : 0 }
                        SequentialAnimation on f { running: raiz._vivo && raiz.icono !== ""; loops: Animation.Infinite
                            PauseAnimation { duration: 700 }
                            NumberAnimation { from: 0; to: 1; duration: 850; easing.type: Easing.InOutCubic }
                            PauseAnimation { duration: 500 } }
                    }
                    Text {
                        anchors.centerIn: parent
                        visible: raiz.icono === "" && (raiz.tipoVisto === "pregunta" || raiz.tipoVisto === "info")
                        text: raiz.tipoVisto === "pregunta" ? "?" : "i"
                        color: simbolo.col
                        font.family: raiz.familia; font.pixelSize: simbolo.s * (raiz.isla ? 0.46 : 0.56); font.weight: raiz.isla ? Font.DemiBold : Font.Bold
                    }
                    Shape {
                        anchors.fill: parent
                        visible: raiz.icono === "" && (raiz.tipoVisto === "aviso" || raiz.tipoVisto === "error")
                        ShapePath {
                            strokeColor: simbolo.col; strokeWidth: Math.max(2, px(7)); fillColor: "transparent"
                            capStyle: ShapePath.RoundCap; joinStyle: ShapePath.RoundJoin
                            startX: raiz.tipoVisto === "aviso" ? simbolo.s * 0.5 : simbolo.s * 0.35
                            startY: raiz.tipoVisto === "aviso" ? simbolo.s * 0.26 : simbolo.s * 0.35
                            PathLine { x: raiz.tipoVisto === "aviso" ? simbolo.s * 0.76 : simbolo.s * 0.65
                                       y: raiz.tipoVisto === "aviso" ? simbolo.s * 0.69 : simbolo.s * 0.65 }
                            PathMove { x: raiz.tipoVisto === "aviso" ? simbolo.s * 0.76 : simbolo.s * 0.65
                                       y: raiz.tipoVisto === "aviso" ? simbolo.s * 0.69 : simbolo.s * 0.35 }
                            PathLine { x: raiz.tipoVisto === "aviso" ? simbolo.s * 0.24 : simbolo.s * 0.35
                                       y: raiz.tipoVisto === "aviso" ? simbolo.s * 0.69 : simbolo.s * 0.65 }
                            PathLine { x: raiz.tipoVisto === "aviso" ? simbolo.s * 0.5 : simbolo.s * 0.35
                                       y: raiz.tipoVisto === "aviso" ? simbolo.s * 0.26 : simbolo.s * 0.65 }
                            PathMove { x: simbolo.s * 0.5; y: raiz.tipoVisto === "aviso" ? simbolo.s * 0.42 : simbolo.s * 0.5 }
                            PathLine { x: simbolo.s * 0.5; y: raiz.tipoVisto === "aviso" ? simbolo.s * 0.54 : simbolo.s * 0.5 }
                        }
                    }
                    Rectangle {     // el punto del !
                        visible: raiz.icono === "" && raiz.tipoVisto === "aviso"
                        width: Math.max(3, px(8)); height: width; radius: width / 2
                        color: simbolo.col
                        x: simbolo.s * 0.5 - width / 2; y: simbolo.s * 0.62 - height / 2
                    }
                    Shape {     // (21-dic) la palomita grande, del trazo del ! y la cruz (antes un icono chico con su aro)
                        anchors.fill: parent
                        visible: raiz.icono === "" && raiz.tipoVisto === "ok"
                        ShapePath {
                            strokeColor: simbolo.col; strokeWidth: Math.max(2, px(8)); fillColor: "transparent"
                            capStyle: ShapePath.RoundCap; joinStyle: ShapePath.RoundJoin
                            startX: simbolo.s * 0.31; startY: simbolo.s * 0.52
                            PathLine { x: simbolo.s * 0.45; y: simbolo.s * 0.66 }
                            PathLine { x: simbolo.s * 0.70; y: simbolo.s * 0.38 }
                        }
                    }
                }
            }
            Text {
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.WordWrap
                text: raiz.esLic ? qsTr(raiz.licencia[0]) : raiz.tituloVisto
                color: "white"
                font.family: raiz.familia; font.pixelSize: px(raiz.isla ? 58 : 64); font.weight: raiz.isla ? Font.DemiBold : Font.ExtraBold; font.letterSpacing: raiz.isla ? -px(1.4) : 0
            }
            Text {
                visible: raiz.texto !== "" && (!raiz.esLic || raiz.modoL !== "clave" || heroe.mal || !raiz.datos.clave)
                width: parent.width
                horizontalAlignment: raiz.texto.indexOf("•") >= 0 ? Text.AlignLeft : Text.AlignHCenter
                wrapMode: Text.WordWrap
                text: raiz.texto.replace(/(\d+) (min|s|%|MB|GB)/g, "$1\u00a0$2")      // (1.7.9) «3 min» no se parte
                color: raiz.isla ? "#A9A9B0" : "#C8D1D3"           // (21-dic) un poco más claro y con más aire entre líneas: se lee mejor
                font.family: raiz.familia; font.pixelSize: px(35)
                lineHeight: 1.22
            }

            // lo largo, guardado: la flecha lo abre y lo cierra
            Item {
                visible: raiz.mas !== ""
                width: parent.width
                height: botonMas.height + (raiz.masAbierto ? textoMas.implicitHeight + px(20) : 0)
                clip: true
                // (a sabiendas: la tarjeta crece con lo que se despliega, una vez y solo al tocar la flecha)
                Behavior on height { enabled: raiz.abierto && !raiz._quieto; NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }  // revisar_qml: ok
                Rectangle {
                    id: botonMas
                    anchors.horizontalCenter: parent.horizontalCenter
                    width: px(76); height: px(48); radius: height / 2
                    color: raiz.isla ? (zMas.containsMouse ? "#2A2A2E" : "#1E1E21") : Qt.rgba(1, 1, 1, zMas.containsMouse ? 0.13 : 0.06)
                    Behavior on color { ColorAnimation { duration: 150 } }
                    scale: zMas.pressed ? 0.94 : 1
                    Accessible.role: Accessible.Button; Accessible.name: qsTr("Más")
                    Image { anchors.centerIn: parent; width: px(30); height: width; opacity: 0.8; rotation: raiz.masAbierto ? -90 : 90
                        source: "image://icono/flecha/FFFFFF/" + Math.max(8, width); sourceSize: Qt.size(width * 2, height * 2); smooth: true
                        Behavior on rotation { NumberAnimation { duration: raiz._quieto ? 0 : 260; easing.type: Easing.OutCubic } } }
                    MouseArea { id: zMas; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: raiz.masAbierto = !raiz.masAbierto }
                }
                Text {
                    id: textoMas
                    anchors.top: botonMas.bottom; anchors.topMargin: px(16)
                    width: parent.width; wrapMode: Text.WordWrap
                    horizontalAlignment: text.indexOf("•") >= 0 || text.indexOf("·  ") >= 0 ? Text.AlignLeft : Text.AlignHCenter
                    text: raiz.mas; color: raiz.gris("#AEB9BC"); lineHeight: 1.2
                    font.family: raiz.familia; font.pixelSize: px(29)
                    opacity: raiz.masAbierto ? 1 : 0
                    Behavior on opacity { NumberAnimation { duration: 200 } }
                }
            }

            // la forma (si la hay)
            Loader {
                width: parent.width
                active: raiz.forma !== ""
                visible: active
                sourceComponent: raiz.forma === "trailer" ? formaTrailer : raiz.forma === "nombre" ? formaNombre
                               : raiz.forma === "videos" ? formaVideos
                               : raiz.forma === "portadas" ? formaPortadas
                               : raiz.forma === "preparando" ? formaPreparando
                               : raiz.forma === "licencia" ? formaLicencia : null
            }

            Item { width: 1; height: px(22) }
            Column {                    // (25-dic) en Isla, los que no caben en fila: uno debajo de otro, del mismo ancho
                visible: raiz.partidos
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: px(14)
                Repeater {
                    model: raiz.partidos ? raiz.botonesVistos : []
                    Pastilla {
                        width: Math.min(contenido.width, raiz.botonAncho)
                        texto: raiz.esLic ? qsTr(modelData) : modelData
                        principal: index === raiz.primario
                        onClic: raiz.pulsar(index)
                    }
                }
            }
            Row {
                id: filaBotones
                visible: !raiz.partidos
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: px(raiz.isla ? 18 : 34)
                Repeater {
                    model: raiz.partidos ? [] : raiz.botonesVistos
                    Pastilla {
                        texto: raiz.esLic ? qsTr(modelData) : modelData
                        principal: index === raiz.primario
                        onClic: raiz.pulsar(index)
                    }
                }
            }
        }
    }

    // (3-dic, la persona: «que cuando le dé clic salga un calendario para escoger más rápido la fecha») el calendario de
    // la fecha del evento: se abre bajo el cuadro (o encima si no cabe), lunes primero, el día elegido en dorado y hoy
    // con aro; flechas o la rueda cambian de mes; clic en un día lo pone y se cierra; Esc o clic fuera lo cierran.
    Item {
        id: cal
        objectName: "calendario"
        anchors.fill: parent
        z: 50
        visible: abierta || panelCal.opacity > 0.01
        property bool abierta: false
        property Item ancla: null
        property var alElegir: null
        property int anio: 2026
        property int mes: 0                 // 0-11
        property string iso: ""             // el elegido (AAAA-MM-DD)
        readonly property var meses: ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto",
                                      "Septiembre", "Octubre", "Noviembre", "Diciembre"]
        readonly property string hoy: { var d = new Date(); return cal.isoDe(d.getFullYear(), d.getMonth(), d.getDate()) }
        function isoDe(a, m, d) { return a + "-" + (m < 9 ? "0" : "") + (m + 1) + "-" + (d < 10 ? "0" : "") + d }
        function abrir(item, isoActual, fn) {
            ancla = item; alElegir = fn; iso = isoActual || ""
            var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso)
            var d = m ? new Date(parseInt(m[1], 10), parseInt(m[2], 10) - 1, 1) : new Date()
            anio = d.getFullYear(); mes = d.getMonth()
            var p = item.mapToItem(cal, 0, 0)
            var abajo = p.y + item.height + px(12)
            panelCal.x = Math.max(px(16), Math.min(cal.width - panelCal.width - px(16), p.x + item.width - panelCal.width))
            panelCal.y = abajo + panelCal.height < cal.height - px(16) ? abajo : Math.max(px(16), p.y - panelCal.height - px(12))
            abierta = true
            panelCal.forceActiveFocus()
        }
        function cerrarCal() {
            abierta = false
            if (ancla && typeof ancla.alCerrar === "function") ancla.alCerrar(); else foco.forceActiveFocus()
        }
        function mover(n) { var d = new Date(anio, mes + n, 1); anio = d.getFullYear(); mes = d.getMonth() }
        function elegir(a, m, d) {
            iso = isoDe(a, m, d)
            if (alElegir) alElegir(iso)
            cerrarCal()
        }
        MouseArea { anchors.fill: parent; enabled: cal.abierta; onPressed: cal.cerrarCal() }   // clic fuera: se cierra
        Rectangle {
            id: panelCal
            width: px(560); height: colCal.implicitHeight + px(44)
            radius: px(raiz.isla ? 46 : 30)
            color: raiz.isla ? "#1E1E21" : "#16171A"
            border.width: Math.max(1, px(2)); border.color: raiz.isla ? "#323237" : Qt.rgba(raiz.oro.r, raiz.oro.g, raiz.oro.b, 0.75)
            opacity: cal.abierta ? 1 : 0
            scale: cal.abierta ? 1 : 0.94
            transformOrigin: Item.Top
            Behavior on opacity { NumberAnimation { duration: cal.abierta ? 200 : 140; easing.type: Easing.OutCubic } }
            Behavior on scale { NumberAnimation { duration: cal.abierta ? 260 : 140; easing.type: raiz.isla ? Easing.OutQuint : Easing.OutBack; easing.overshoot: 1.3 } }
            focus: cal.abierta
            Keys.onEscapePressed: function (e) { cal.cerrarCal(); e.accepted = true }
            Keys.onReturnPressed: function (e) { cal.cerrarCal(); e.accepted = true }   // Enter: deja la fecha y vuelve al cuadro
            Keys.onEnterPressed: function (e) { cal.cerrarCal(); e.accepted = true }
            Keys.onLeftPressed: cal.mover(-1)
            Keys.onRightPressed: cal.mover(1)
            MouseArea { anchors.fill: parent; onWheel: function (w) { cal.mover(w.angleDelta.y > 0 ? -1 : 1) } }
            Column {
                id: colCal
                x: px(22); y: px(22)
                width: parent.width - px(44)
                spacing: px(14)
                Item {                                   // mes y año con sus flechas
                    width: parent.width; height: px(64)
                    Repeater {
                        model: [-1, 1]
                        Rectangle {
                            width: px(60); height: width; radius: width / 2
                            anchors.verticalCenter: parent.verticalCenter
                            x: modelData < 0 ? 0 : parent.width - width
                            color: zf.containsMouse ? Qt.rgba(1, 1, 1, 0.12) : Qt.rgba(1, 1, 1, 0.05)
                            Behavior on color { ColorAnimation { duration: 150 } }
                            scale: zf.pressed ? 0.9 : 1
                            Behavior on scale { NumberAnimation { duration: 160; easing.type: Easing.OutBack } }
                            Text { anchors.centerIn: parent; text: modelData < 0 ? "‹" : "›"; color: "white"
                                font.family: raiz.familia; font.pixelSize: px(44); font.weight: Font.DemiBold }
                            MouseArea { id: zf; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                onClicked: cal.mover(modelData) }
                        }
                    }
                    Text {
                        anchors.centerIn: parent
                        text: cal.meses[cal.mes] + "  " + cal.anio
                        color: "white"; font.family: raiz.familia; font.pixelSize: px(34); font.weight: Font.Bold
                    }
                }
                Row {                                    // los días de la semana
                    Repeater {
                        model: ["L", "M", "M", "J", "V", "S", "D"]
                        Text { width: colCal.width / 7; horizontalAlignment: Text.AlignHCenter; text: modelData
                            color: Qt.rgba(1, 1, 1, 0.47); font.family: raiz.familia; font.pixelSize: px(24); font.weight: Font.DemiBold }
                    }
                }
                Grid {
                    id: rejilla
                    columns: 7
                    readonly property int primero: (new Date(cal.anio, cal.mes, 1).getDay() + 6) % 7
                    Repeater {
                        model: 42
                        Item {
                            id: celda
                            width: colCal.width / 7; height: px(66)
                            readonly property var f: new Date(cal.anio, cal.mes, 1 + index - rejilla.primero)
                            readonly property bool delMes: f.getMonth() === cal.mes
                            readonly property string suIso: cal.isoDe(f.getFullYear(), f.getMonth(), f.getDate())
                            readonly property bool elegido: suIso === cal.iso
                            readonly property bool esHoy: suIso === cal.hoy
                            visible: index < 35 || rejilla.primero + new Date(cal.anio, cal.mes + 1, 0).getDate() > 35
                            Rectangle {
                                anchors.centerIn: parent
                                width: px(58); height: width; radius: width / 2
                                color: celda.elegido ? raiz.oro : zd.containsMouse ? Qt.rgba(1, 1, 1, 0.12) : "transparent"
                                border.width: celda.esHoy && !celda.elegido ? Math.max(1, px(2)) : 0
                                border.color: raiz.isla ? "#8E8E95" : Qt.rgba(raiz.oro.r, raiz.oro.g, raiz.oro.b, 0.8)
                                Behavior on color { ColorAnimation { duration: 140 } }
                                scale: zd.pressed ? 0.88 : celda.elegido ? 1.04 : 1
                                Behavior on scale { NumberAnimation { duration: 200; easing.type: raiz.isla ? Easing.OutQuad : Easing.OutBack } }
                            }
                            Text {
                                anchors.centerIn: parent
                                text: celda.f.getDate()
                                color: celda.elegido ? raiz.tinta : celda.delMes ? "white" : Qt.rgba(1, 1, 1, 0.25)
                                font.family: raiz.familia; font.pixelSize: px(28)
                                font.weight: celda.elegido || celda.esHoy ? Font.Bold : Font.Normal
                            }
                            MouseArea { id: zd; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                onClicked: cal.elegir(celda.f.getFullYear(), celda.f.getMonth(), celda.f.getDate()) }
                        }
                    }
                }
                Row {                                    // atajos
                    id: atajos
                    anchors.horizontalCenter: parent.horizontalCenter
                    spacing: px(16)
                    // (17-dic, la persona: «deja sábado y domingo mejor») los eventos son en fin de semana: el sábado del
                    // último fin de semana ya empezado y su domingo (si aún no llega, el de antes)
                    function finde(domingo) {
                        var hoy = new Date(); hoy.setHours(12, 0, 0, 0)
                        var s = new Date(hoy); s.setDate(hoy.getDate() - (hoy.getDay() - 6 + 7) % 7)
                        if (!domingo) return s
                        var d = new Date(s); d.setDate(s.getDate() + 1)
                        if (d > hoy) d.setDate(d.getDate() - 7)
                        return d
                    }
                    Repeater {
                        model: ["Sábado", "Domingo"]
                        Rectangle {
                            width: tx.implicitWidth + px(44); height: px(52); radius: height / 2
                            color: za.containsMouse ? Qt.rgba(1, 1, 1, 0.14) : Qt.rgba(1, 1, 1, 0.06)
                            border.width: raiz.isla ? 0 : 1; border.color: Qt.rgba(1, 1, 1, 0.18)
                            Behavior on color { ColorAnimation { duration: 150 } }
                            Text { id: tx; anchors.centerIn: parent; text: modelData; color: "white"
                                font.family: raiz.familia; font.pixelSize: px(24); font.weight: Font.DemiBold }
                            MouseArea { id: za; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                onClicked: { var d = atajos.finde(index === 1); cal.elegir(d.getFullYear(), d.getMonth(), d.getDate()) } }
                        }
                    }
                }
            }
        }
    }

    // ------------------------------------------------------------------ piezas
    component Pastilla: Rectangle {
        id: p
        property string texto: ""
        property bool principal: false
        property bool marcada: false          // para las pastillas de elegir (formato, duraciones, videos)
        property bool chica: false
        signal clic()
        implicitWidth: Math.max(chica ? px(200) : px(250), t.implicitWidth + px(54) * 2)
        implicitHeight: chica ? px(80) : px(92)
        width: implicitWidth; height: implicitHeight
        radius: chica ? px(30) : px(46)
        scale: zona.pressed ? 0.96 : 1
        Behavior on scale { NumberAnimation { duration: zona.pressed ? 90 : 300; easing.type: zona.pressed || raiz.isla || (typeof quieto !== "undefined" && quieto) ? Easing.OutQuad : Easing.OutBack; easing.overshoot: 2.2 } }
        color: "transparent"          // (1.7.9: sin clip: recortaba el resplandor en rectangulo) (1.7.8) vidrio liquido: verde el principal y las marcadas, claro los demas
        Rectangle { visible: raiz.isla; anchors.fill: parent; radius: height / 2; antialiasing: true; color: p.principal || p.marcada ? (zona.containsMouse ? "#E6E6EA" : "#FFFFFF") : zona.containsMouse ? "#2A2A2E" : "#1E1E21"; Behavior on color { ColorAnimation { duration: 140 } } }
        Vidrio { visible: !raiz.isla; anchors.fill: parent; radio: parent.radius; tinte: (p.principal || p.marcada) ? "#FFFFFF" : "white"; tinteA: (p.principal || p.marcada) ? 0.85 : 0.06; brillo: "#FFFFFF"; brilloA: p.principal ? 0.5 : (p.marcada ? 0.3 : 0); filo: (p.principal || p.marcada) ? 1.0 : 0.8; encima: zona.containsMouse; apretado: zona.pressed }
        Gradient {
            id: verdeG
            GradientStop { position: 0; color: zona.containsMouse ? "#3BE3A0" : "#2BD08C" }
            GradientStop { position: 1; color: zona.containsMouse ? "#16A068" : "#118A57" }
        }
        Item {             // (1.7.9) el destello, recortado a la forma de la pastilla
            anchors.fill: parent
            visible: p.principal && !raiz.isla
            layer.enabled: p.principal && !raiz.isla
            layer.effect: MultiEffect { maskEnabled: true; maskSource: formaP }
        Rectangle {        // el destello que cruza el boton principal
            id: destelloB
            visible: p.principal
            width: p.height * 0.9; height: p.height * 2.4; y: -p.height * 0.7; rotation: 20
            gradient: Gradient { orientation: Gradient.Horizontal
                GradientStop { position: 0; color: Qt.rgba(1, 1, 1, 0) }
                GradientStop { position: 0.5; color: Qt.rgba(1, 1, 1, 0.32) }
                GradientStop { position: 1; color: Qt.rgba(1, 1, 1, 0) } }
            // (7-dic) dormido: el destello vuelve a su sitio de salida (fuera del boton), no se queda a medio cruzar
            SequentialAnimation on x { running: raiz._vivo && p.principal && !raiz.isla; loops: Animation.Infinite
                onRunningChanged: if (!running) destelloB.x = -p.height * 1.5
                PauseAnimation { duration: 900 }
                NumberAnimation { from: -p.height * 1.5; to: p.width + p.height; duration: 1100; easing.type: Easing.InOutQuad }
                PauseAnimation { duration: 1800 } }
        }
        }
        Item { id: formaP; anchors.fill: parent; layer.enabled: true; visible: false
            Rectangle { anchors.fill: parent; radius: p.radius } }
        Row {
            anchors.centerIn: parent
            spacing: px(14)
            Image {
                visible: p.marcada && !p.principal
                anchors.verticalCenter: parent.verticalCenter
                width: px(30); height: width
                source: "image://icono/palomita/04150D/" + width
                sourceSize: Qt.size(width * 4, height * 4)
            }
            Text {
                id: t
                anchors.verticalCenter: parent.verticalCenter
                text: p.texto
                width: raiz.isla ? Math.min(implicitWidth, p.width - px(p.marcada && !p.principal ? 84 : 40)) : implicitWidth; elide: raiz.isla ? Text.ElideRight : Text.ElideNone
                color: (p.principal || p.marcada) ? (raiz.isla ? "#000000" : "#04150D") : "white"      // (1.7.8) oscuro sobre el vidrio verde
                font.family: raiz.familia; font.pixelSize: p.chica ? px(30) : px(34)
                font.weight: (p.principal || p.marcada) && !raiz.isla ? Font.ExtraBold : Font.DemiBold
            }
        }
        MouseArea { id: zona; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: p.clic() }
    }

    // (1-dic, 1.9.28, la persona: «cuando suelto una plantilla de muestra, que tenga animación de que la está
    // analizando y que queda lista para usar en mi proyecto, ya sea vertical u horizontal») La plantilla en SU formato
    // (9:16 o 16:9) con sus propios cuadros pasando y un escaner encima; debajo sus cortes van apareciendo en una mini
    // linea de tiempo; a un lado los pasos (plantilla_ref.PASOS_PREPARAR). Al terminar el marco se pone verde con el
    // sello «Lista para tu proyecto». datos = {pasos, actual, detalle, fin, error, cuadros: [url], vertical, nombre}
    Component {
        id: formaPreparando
        Item {
            id: fp
            readonly property var d: raiz.datos || ({})
            readonly property bool vertical: d.vertical === true
            readonly property bool fin: d.fin === true
            readonly property bool mal: (d.error || "") !== ""
            readonly property var cuadros: d.cuadros || []
            readonly property int nPasos: (d.pasos || []).length
            readonly property int actual: d.actual || 0
            readonly property bool vivo: raiz.abierto && !raiz._quieto
            readonly property real altoVista: px(520)
            readonly property real anchoVista: vertical ? altoVista * 9 / 16 : px(600)
            readonly property real altoMarco: vertical ? altoVista : anchoVista * 9 / 16
            width: parent.width
            height: Math.max(altoMarco + px(110), columnaPasos.height + px(20))
            // el cuadro que se ve: pasan uno tras otro
            property int cual: 0
            Timer { interval: 650; repeat: true; running: fp.vivo && fp.cuadros.length > 1 && !fp.fin
                onTriggered: fp.cual = (fp.cual + 1) % fp.cuadros.length }
            property real barrido: 0
            NumberAnimation on barrido { running: fp.vivo && !fp.fin; loops: Animation.Infinite; from: 0; to: 1; duration: 1800
                easing.type: Easing.InOutSine }

            // ---- la plantilla en su formato
            Item {
                id: vista
                x: (parent.width - (vista.width + px(56) + columnaPasos.width)) / 2
                width: fp.anchoVista; height: fp.altoMarco + px(90)
                Rectangle {
                    id: marco
                    width: fp.anchoVista; height: fp.altoMarco
                    radius: px(26); clip: true
                    color: "#111213"
                    border.width: raiz.isla && !fp.mal ? 0 : px(4)
                    border.color: fp.mal ? raiz.rojo : fp.fin ? "#FFFFFF" : Qt.rgba(raiz.oro.r, raiz.oro.g, raiz.oro.b, 0.8)
                    Behavior on border.color { ColorAnimation { duration: 400 } }
                    Repeater {
                        model: fp.cuadros.length
                        Image {
                            anchors.fill: parent; anchors.margins: marco.border.width
                            source: fp.cuadros[index]
                            fillMode: Image.PreserveAspectCrop
                            asynchronous: true
                            sourceSize.width: px(640)
                            opacity: index === fp.cual ? 1 : 0
                            Behavior on opacity { NumberAnimation { duration: 380; easing.type: Easing.OutCubic } }
                        }
                    }
                    // sin cuadros todavia: el formato
                    Text {
                        anchors.centerIn: parent
                        visible: fp.cuadros.length === 0
                        text: fp.vertical ? "9:16" : "16:9"
                        color: Qt.rgba(1, 1, 1, 0.35); font.family: raiz.familia; font.pixelSize: px(60); font.weight: Font.Bold
                    }
                    // el escaner baja (vertical) o cruza (horizontal)
                    Rectangle {
                        visible: !fp.fin
                        readonly property bool baja: fp.vertical
                        width: baja ? parent.width : px(120)
                        height: baja ? px(120) : parent.height
                        x: baja ? 0 : fp.barrido * (parent.width + width) - width
                        y: baja ? fp.barrido * (parent.height + height) - height : 0
                        gradient: Gradient {
                            orientation: fp.vertical ? Gradient.Vertical : Gradient.Horizontal
                            GradientStop { position: 0; color: Qt.rgba(1, 1, 1, 0) }
                            GradientStop { position: 0.5; color: Qt.rgba(1, 1, 1, 0.30) }
                            GradientStop { position: 1; color: Qt.rgba(1, 1, 1, 0) }
                        }
                    }
                    // al terminar: un velo y el sello
                    Rectangle {
                        anchors.fill: parent
                        color: fp.mal ? Qt.rgba(229 / 255, 83 / 255, 75 / 255, 0.25) : Qt.rgba(1, 1, 1, 0.22)
                        opacity: fp.fin ? 1 : 0
                        Behavior on opacity { NumberAnimation { duration: 450 } }
                    }
                    Rectangle {
                        anchors.centerIn: parent
                        width: px(150); height: width; radius: width / 2
                        color: fp.mal ? "#E5534B" : "#FFFFFF"
                        scale: fp.fin ? 1 : 0
                        Behavior on scale { NumberAnimation { duration: 480; easing.type: raiz.isla ? Easing.OutQuint : Easing.OutBack; easing.overshoot: 1.8 } }
                        Image { anchors.centerIn: parent; width: parent.width * 0.56; height: width
                            source: fp.mal ? "image://icono/x/FFFFFF/" + Math.round(width) : "image://icono/" + (raiz.isla ? "palomita/000000/" : "check/FFFFFF/") + Math.round(width)
                            sourceSize: Qt.size(width * 4, height * 4) }
                    }
                }
                // esquinas doradas del visor
                Repeater {
                    model: raiz.isla ? 0 : 4
                    Item {
                        readonly property bool der: index % 2 === 1
                        readonly property bool baj: index > 1
                        x: der ? marco.width - width + px(10) : -px(10); y: baj ? marco.height - height + px(10) : -px(10)
                        width: px(40); height: width
                        opacity: fp.fin ? 0 : 1
                        Behavior on opacity { NumberAnimation { duration: 300 } }
                        Rectangle { x: parent.der ? parent.width - width : 0; y: parent.baj ? parent.height - height : 0
                            width: parent.width; height: px(5); radius: height / 2; color: raiz.oro }
                        Rectangle { x: parent.der ? parent.width - width : 0; y: parent.baj ? parent.height - height : 0
                            width: px(5); height: parent.height; radius: width / 2; color: raiz.oro }
                    }
                }
                // la mini linea de tiempo: los cortes van apareciendo
                Item {
                    id: cortes
                    y: marco.height + px(28)
                    width: marco.width; height: px(36)
                    readonly property real visto: fp.fin ? 1 : Math.min(1, (fp.actual + fp.barrido) / Math.max(1, fp.nPasos - 1))
                    Rectangle { anchors.verticalCenter: parent.verticalCenter; width: parent.width; height: px(8); radius: height / 2
                        color: Qt.rgba(1, 1, 1, 0.12) }
                    Rectangle { anchors.verticalCenter: parent.verticalCenter; width: parent.width * cortes.visto; height: px(8); radius: height / 2
                        color: fp.fin ? "#FFFFFF" : raiz.oro }
                    Repeater {
                        model: 16
                        Rectangle {
                            readonly property real fx: (index + 0.5) / 16 + 0.018 * Math.sin(index * 2.3)
                            x: fx * cortes.width - width / 2
                            anchors.verticalCenter: parent.verticalCenter
                            width: px(4); height: px(30); radius: width / 2
                            color: "#F7FAFA"
                            scale: fx <= cortes.visto ? 1 : 0
                            Behavior on scale { NumberAnimation { duration: 260; easing.type: Easing.OutBack; easing.overshoot: 2 } }
                        }
                    }
                }
            }

            // ---- los pasos
            Column {
                id: columnaPasos
                x: vista.x + vista.width + px(56)
                width: px(500)
                anchors.verticalCenter: parent.verticalCenter
                spacing: px(18)
                Row {
                    spacing: px(14)
                    Rectangle {
                        anchors.verticalCenter: parent.verticalCenter
                        width: textoFormato.implicitWidth + px(34); height: px(50); radius: height / 2
                        color: raiz.isla ? "#1E1E21" : Qt.rgba(raiz.oro.r, raiz.oro.g, raiz.oro.b, 0.18)
                        border.width: raiz.isla ? 0 : 1; border.color: Qt.rgba(raiz.oro.r, raiz.oro.g, raiz.oro.b, 0.6)
                        Text { id: textoFormato; anchors.centerIn: parent
                            text: fp.vertical ? "Vertical 9:16" : "Horizontal 16:9"
                            color: (raiz.isla ? "#FFFFFF" : "#F3D58C"); font.family: raiz.familia; font.pixelSize: px(26); font.weight: Font.DemiBold }
                    }
                    Text {
                        anchors.verticalCenter: parent.verticalCenter
                        width: columnaPasos.width - textoFormato.implicitWidth - px(60); elide: Text.ElideRight
                        readonly property string n: fp.d.nombre || ""
                        text: n ? n.charAt(0) + n.slice(1).toLowerCase() : ""
                        color: raiz.gris("#B9C6C9"); font.family: raiz.familia; font.pixelSize: px(26)
                    }
                }
                Repeater {
                    model: fp.nPasos
                    Item {
                        id: filaP
                        readonly property bool hecho: index < fp.actual || (fp.fin && !fp.mal)
                        readonly property bool ahora: index === fp.actual && !hecho
                        width: columnaPasos.width; height: px(56)
                        opacity: hecho || ahora ? 1 : 0.5
                        Behavior on opacity { NumberAnimation { duration: 300 } }
                        onHechoChanged: if (hecho && !raiz._quieto) popBola.restart()
                        Rectangle {
                            id: bola
                            anchors.verticalCenter: parent.verticalCenter
                            width: px(40); height: width; radius: width / 2
                            color: filaP.hecho ? "#FFFFFF" : filaP.ahora && fp.mal ? "#5A1E1E" : "transparent"
                            border.width: filaP.hecho ? 0 : px(4)
                            border.color: filaP.ahora ? Qt.rgba(raiz.oro.r, raiz.oro.g, raiz.oro.b, 0.35) : Qt.rgba(150 / 255, 165 / 255, 175 / 255, 0.5)
                            Behavior on color { ColorAnimation { duration: 300 } }
                            SequentialAnimation on scale { id: popBola; running: false
                                NumberAnimation { to: 1.25; duration: 140; easing.type: Easing.OutQuad }
                                NumberAnimation { to: 1.0; duration: 240; easing.type: Easing.OutBack; easing.overshoot: 1.6 } }
                            Image { anchors.centerIn: parent; visible: filaP.hecho; width: parent.width * 0.62; height: width
                                source: "image://icono/" + (raiz.isla ? "palomita/000000/" : "check/FFFFFF/") + Math.round(width); sourceSize: Qt.size(width * 4, height * 4) }
                            Shape {
                                anchors.fill: parent
                                visible: filaP.ahora && !fp.mal
                                RotationAnimation on rotation { running: filaP.ahora && fp.vivo; loops: Animation.Infinite; from: 0; to: 360; duration: 1100 }
                                ShapePath { strokeColor: raiz.oro; strokeWidth: px(4); fillColor: "transparent"; capStyle: ShapePath.RoundCap
                                    PathAngleArc { centerX: bola.width / 2; centerY: bola.height / 2; radiusX: bola.width / 2 - px(2); radiusY: bola.width / 2 - px(2)
                                        startAngle: 0; sweepAngle: 100 } }
                            }
                        }
                        Text {
                            x: bola.width + px(20); anchors.verticalCenter: parent.verticalCenter
                            width: parent.width - x; elide: Text.ElideRight
                            text: (fp.d.pasos || [])[index] || ""
                            color: filaP.ahora ? (raiz.isla ? "#FFFFFF" : "#F3D58C") : filaP.hecho ? (raiz.isla ? "#D6D6DB" : "#E6EEF0") : raiz.gris("#9DB0B6")
                            font.family: raiz.familia; font.pixelSize: px(30); font.weight: filaP.ahora ? Font.DemiBold : Font.Normal
                        }
                    }
                }
                Text {
                    width: columnaPasos.width; elide: Text.ElideRight
                    text: fp.mal ? fp.d.error : fp.fin ? "Lista para tu proyecto " + (fp.vertical ? "vertical" : "horizontal") : (fp.d.detalle || "")
                    color: fp.mal ? "#FF8A80" : fp.fin ? (raiz.isla ? "#FFFFFF" : "#4ADE9A") : raiz.gris("#B9C6C9")
                    font.family: raiz.familia; font.pixelSize: px(28); font.weight: fp.fin ? Font.DemiBold : Font.Normal
                }
            }
        }
    }

    // Tráiler: (1.8.5, la persona: «horizontal o vertical o ambos») las dos filas a la vista, cada una con sus
    // duraciones; se pueden marcar en las dos. datos.vacio_ok: con plantillas elegidas se puede dejar sin tráiler.
    Component {
        id: formaTrailer
        Column {
            spacing: px(30)
            // (1.9.33, la persona: «en horizontales ya tiene la opción de editar en automático, que selecciono el tipo, o
            // editar con plantilla, que ya depende el tiempo de la plantilla seleccionada») con datos.plantillas, arriba
            // los dos modos: «Automático» (las duraciones) o «Con plantilla» (tus plantillas, con lo que duran y pesan)
            // (2-dic, la persona: «no puedo seleccionar ambas cosas, plantilla y el armado») se marcan uno o los dos
            // (modo «ambos»: las duraciones del programa Y las plantillas elegidas); nunca ninguno
            Row {
                visible: (raiz.datos.plantillas || []).length > 0 && !raiz.datos.solo_plantillas
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: px(14)
                Repeater {
                    model: [["auto", "Automático"], ["plantilla", "Con plantilla"]]
                    Pastilla { chica: true; width: px(280); texto: modelData[1]
                        marcada: raiz.resultado.modo !== "ninguno" && ((raiz.resultado.modo || "auto") === modelData[0]
                                                                       || raiz.resultado.modo === "ambos")
                        onClic: {
                            var m = raiz.resultado.modo || "auto"
                            var a = m !== "plantilla", p = m !== "auto"
                            if (modelData[0] === "auto") a = !a; else p = !p
                            // (5-dic, la persona: «no puedo deseleccionar para no utilizar videos horizontales») los
                            // dos apagados = sin horizontal (modo «ninguno»), si sale algo más (vertical o plantillas)
                            var r = Object.assign({}, raiz.resultado)
                            if (!a && !p) {
                                if (m === "ninguno") { a = modelData[0] === "auto"; p = !a }
                                else if (!raiz.datos.vacio_ok && !(r.v || []).length) return
                            }
                            r.modo = a && p ? "ambos" : (a ? "auto" : (p ? "plantilla" : "ninguno"))
                            if (r.modo === "ninguno") r.h = []
                            else if (m === "ninguno" && a && !(r.h || []).length) r.h = ["1min"]
                            raiz.resultado = r
                        } }
                }
            }
            Text {
                // (8-dic noche, la persona: «elimina eso») con solo plantillas no se explica nada: solo si no queda ninguna
                visible: (raiz.datos.plantillas || []).length > 0
                         && (!(raiz.datos.solo_plantillas || raiz.isla) || raiz.resultado.modo === "ninguno")      // (Isla: lo marcado ya lo dice)
                anchors.horizontalCenter: parent.horizontalCenter
                text: raiz.datos.solo_plantillas ? "Sin video horizontal: sale solo lo vertical."
                      : raiz.resultado.modo === "ninguno" ? "Sin tráiler horizontal: sale solo lo vertical."
                      : raiz.resultado.modo === "ambos" ? "Las dos: el programa edita a tu duración y, además, salen tus plantillas."
                      : (raiz.resultado.modo || "auto") === "plantilla" ? "Sale como tu plantilla: su duración, sus cortes y su música."
                                                                        : "El programa edita solo, a la duración que marques."
                color: raiz.gris("#9DB0B6"); font.family: raiz.familia; font.pixelSize: px(25)
            }
            // las plantillas (modo «Con plantilla» o «ambos»): portada, nombre, lo que dura y lo que pesa; una o varias
            Flow {
                visible: !!raiz.datos.solo_plantillas
                         || ((raiz.resultado.modo || "auto") !== "auto" && raiz.resultado.modo !== "ninguno")
                // (1.9.96) nunca más ancha que la tarjeta: las que no caben pasan a la fila de abajo, centradas
                readonly property int cols: Math.max(1, Math.min((raiz.datos.plantillas || []).length,
                                                                 Math.floor((parent.width + px(16)) / (px(300) + px(16)))))
                width: cols * (px(300) + px(16)) - px(16)
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: px(16)
                Repeater {
                    model: raiz.datos.plantillas || []
                    Rectangle {
                        id: tp
                        readonly property bool marcada: (raiz.resultado.pl || []).indexOf(modelData[0]) >= 0
                        width: px(300); height: px(268); radius: px(22)
                        color: raiz.isla ? (zp.containsMouse ? "#26262A" : "#1E1E21") : Qt.rgba(1, 1, 1, zp.containsMouse ? 0.07 : 0.04)
                        border.width: marcada ? px(3) : raiz.isla ? 0 : 1
                        border.color: marcada ? "#FFFFFF" : Qt.rgba(1, 1, 1, 0.12)
                        Behavior on border.color { ColorAnimation { duration: 180 } }
                        scale: zp.pressed ? 0.97 : 1
                        Behavior on scale { NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }
                        Rectangle {
                            id: miniT
                            x: px(14); y: px(14); width: parent.width - px(28); height: Math.round(width * 9 / 16)
                            radius: px(12); color: "#161718"; clip: true
                            Image { anchors.fill: parent; source: modelData[3] || ""; fillMode: Image.PreserveAspectCrop
                                asynchronous: true; sourceSize.width: 480 }
                        }
                        Rectangle {
                            x: parent.width - width - px(22); y: px(22); width: px(40); height: width; radius: width / 2
                            color: "#FFFFFF"; scale: tp.marcada ? 1 : 0
                            Behavior on scale { NumberAnimation { duration: 260; easing.type: Easing.OutBack; easing.overshoot: 2.2 } }
                            Image { anchors.centerIn: parent; width: px(24); height: width
                                source: "image://icono/palomita/0B0D0E/" + width; sourceSize: Qt.size(width * 4, height * 4) }
                        }
                        Text { x: px(16); y: miniT.y + miniT.height + px(12); width: parent.width - px(32); elide: Text.ElideRight
                            text: modelData[1]; color: "#FFFFFF"
                            font.family: raiz.familia; font.pixelSize: px(26); font.weight: Font.DemiBold }
                        Text { x: px(16); y: miniT.y + miniT.height + px(48); width: parent.width - px(32); elide: Text.ElideRight
                            text: modelData[2]; color: raiz.gris("#9DB0B6"); font.family: raiz.familia; font.pixelSize: px(23) }
                        MouseArea { id: zp; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                            onClicked: {
                                var r = Object.assign({}, raiz.resultado)
                                var l = (r.pl || []).slice(), i = l.indexOf(modelData[0])
                                if (i >= 0) {
                                    // (5-dic) quitar la última: «Con plantilla» se apaga (sin horizontal si no hay duraciones)
                                    if (l.length > 1) l.splice(i, 1)
                                    else if (r.modo === "ambos") { l.splice(i, 1); r.modo = "auto" }
                                    else if (raiz.datos.vacio_ok || (r.v || []).length) { l.splice(i, 1); r.modo = "ninguno"; r.h = [] }
                                } else l.push(modelData[0])
                                // (8-dic noche) solo plantillas: con una marcada hay horizontal; sin ninguna, no
                                if (raiz.datos.solo_plantillas) r.modo = l.length ? "plantilla" : "ninguno"
                                r.pl = l
                                raiz.resultado = r
                            } }
                    }
                }
            }
            Repeater {
                // (1.9.33, la persona: «aquí solo deben salir las horizontales, lo que dura y el peso que va a tener»)
                // datos.solo = "h" o "v": solo esa fila
                model: [["h", "Horizontal", "pantalla y YouTube"], ["v", "Vertical", "celular, 9:16"]].filter(
                    function (f) { return !raiz.datos.solo || f[0] === raiz.datos.solo })
                Column {
                    id: filaF
                    visible: (raiz.resultado.modo || "auto") !== "plantilla" && raiz.resultado.modo !== "ninguno"
                    readonly property string lista: modelData[0]
                    readonly property int cuantas: (raiz.resultado[lista] || []).length
                    anchors.horizontalCenter: parent.horizontalCenter
                    spacing: px(14)
                    Row {
                        anchors.horizontalCenter: parent.horizontalCenter
                        spacing: px(14)
                        Text { text: modelData[1]; color: filaF.cuantas ? "#FFFFFF" : "white"
                            Behavior on color { ColorAnimation { duration: 200; easing.type: Easing.OutCubic } }
                            font.family: raiz.familia; font.pixelSize: px(32); font.weight: Font.Bold }
                        Text { anchors.baseline: parent.children[0].baseline; text: "· " + modelData[2]; color: raiz.gris("#9DB0B6")
                            font.family: raiz.familia; font.pixelSize: px(26) }
                    }
                    Row {
                        anchors.horizontalCenter: parent.horizontalCenter
                        spacing: px(12)
                        Repeater {
                            model: raiz.datos.versiones || []
                            // (1-dic, la persona: «que lo muestre el programa a la hora de armar») debajo de cada
                            // duracion, lo que pesara el video terminado (motor.gb_video)
                            Column {
                                spacing: px(6)
                                Pastilla {
                                    chica: true
                                    width: px(176)          // las cuatro caben dentro de la tarjeta
                                    texto: modelData[1]
                                    marcada: (raiz.resultado[filaF.lista] || []).indexOf(modelData[0]) >= 0
                                    onClic: {
                                        var r = Object.assign({}, raiz.resultado)   /* una copia: el mismo objeto no avisa del cambio */
                                        var lista = filaF.lista
                                        var l = (r[lista] || []).slice()
                                        var i = l.indexOf(modelData[0])
                                        var total = l.length + ((r[lista === "h" ? "v" : "h"] || []).length)
                                        if (i >= 0) { if (raiz.datos.vacio_ok || total > 1) l.splice(i, 1) }
                                        else l.push(modelData[0])
                                        r[lista] = l
                                        raiz.resultado = r
                                    }
                                }
                                Text {
                                    anchors.horizontalCenter: parent.horizontalCenter
                                    visible: modelData.length > 2
                                    text: (filaF.lista === "v" && modelData.length > 3) ? modelData[3]
                                          : modelData.length > 2 ? modelData[2] : ""
                                    color: raiz.gris("#9DB0B6")
                                    font.family: raiz.familia; font.pixelSize: px(24)
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    // Nombre: el tipo de evento y el nombre. (1.9.42, la persona: «solo deja boda o XV años, mejora más la interfaz»)
    // dos tarjetas grandes (icono, nombre y para quién), el campo con su rótulo según el tipo y cómo se llamará el video
    // (24-dic) la clave: un solo cuadro. Lo que falta por escribir lo dice el anillo (un arco por grupo), no un texto
    Component {
        id: formaLicencia
        Item {
            width: parent ? parent.width : 0
            height: raiz.modoL === "clave" ? caja.height : 0
            clip: true
            Behavior on height { enabled: raiz.abierto && !raiz._quieto; NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
            Rectangle {
                id: caja
                anchors.horizontalCenter: parent.horizontalCenter
                width: Math.min(parent.width, px(760)); height: px(104); radius: px(30)
                opacity: raiz.modoL === "clave" ? 1 : 0
                Behavior on opacity { NumberAnimation { duration: 200 } }
                color: raiz.isla ? raiz.campoC(campoL.activeFocus) : Qt.rgba(1, 1, 1, campoL.activeFocus ? 0.07 : 0.04)
                border.width: Math.max(1, px(2))
                border.color: heroe.mal ? raiz.rojo : heroe.completa ? (raiz.isla ? "#FFFFFF" : "#5CD69A") : raiz.campoB(campoL.activeFocus)
                Behavior on border.color { ColorAnimation { duration: 180 } }
                TextInput {
                    id: campoL
                    anchors.fill: parent; anchors.leftMargin: px(30); anchors.rightMargin: px(96)
                    verticalAlignment: TextInput.AlignVCenter; horizontalAlignment: TextInput.AlignHCenter
                    text: raiz.datos.clave || ""; maximumLength: 40; clip: true
                    color: "white"; selectionColor: raiz.oro; selectedTextColor: raiz.tinta; selectByMouse: true
                    font.family: raiz.familia; font.pixelSize: px(38); font.letterSpacing: px(1.5); font.capitalization: Font.AllUppercase
                    inputMethodHints: Qt.ImhUppercaseOnly | Qt.ImhNoPredictiveText
                    onTextChanged: { var r = Object.assign({}, raiz.resultado); r.clave = text; raiz.resultado = r }
                    Keys.onReturnPressed: raiz.cerrar(raiz.primario)
                    Keys.onEnterPressed: raiz.cerrar(raiz.primario)
                    Keys.onEscapePressed: raiz.cerrar(raiz.esc)
                    Text { anchors.centerIn: parent; visible: !campoL.text; text: "TA-····-····-····-····"; color: Qt.rgba(1, 1, 1, 0.34)
                        font.family: raiz.familia; font.pixelSize: px(38); font.letterSpacing: px(1.5) }
                }
                Connections { target: raiz; function onModoLChanged() { if (raiz.modoL === "clave") campoL.forceActiveFocus() }
                              function onAbiertoChanged() { if (raiz.abierto && raiz.modoL === "clave") campoL.forceActiveFocus() } }
                Rectangle {     // pegar: la clave llega por correo
                    anchors.right: parent.right; anchors.rightMargin: px(16); anchors.verticalCenter: parent.verticalCenter
                    width: px(72); height: width; radius: px(20); color: Qt.rgba(1, 1, 1, zPega.containsMouse ? 0.14 : 0.06)
                    scale: zPega.pressed ? 0.94 : 1
                    Behavior on scale { NumberAnimation { duration: 110 } }
                    Image { anchors.centerIn: parent; width: px(36); height: width; source: "image://icono/copiar/FFFFFF/" + Math.round(width); sourceSize: Qt.size(width * 2, height * 2) }
                    Pista { texto: "Pegar"; letra: raiz.familia; tam: px(26) }
                    MouseArea { id: zPega; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                        onClicked: { campoL.selectAll(); campoL.paste(); campoL.forceActiveFocus() } }
                }
            }
        }
    }
    Component {
        id: formaNombre
        Column {
            id: fn
            spacing: px(22)
            readonly property var claves: raiz.datos.claves || ["xv", "boda"]
            readonly property string clave: claves[raiz.resultado.tipo_i || 0] || "xv"
            readonly property var info: ({
                "xv": { "icono": "tiara", "ejemplo": "Valeria" },
                "boda": { "icono": "anillo", "ejemplo": "Ana y Luis" },
                // (24-dic) lo que no es una fiesta: deporte, viajes, un negocio (nucleo/otro.py)
                "otro": { "icono": "claqueta", "ejemplo": "Torneo 2026" } })
            readonly property var yo: info[clave] || info["xv"]
            readonly property int cuantos: Math.max(1, (raiz.datos.tipos || []).length)
            readonly property bool justas: cuantos > 2         // (24-dic) con «Otro» son tres: más juntas, que «XV años» no se corte
            Row {
                width: parent.width
                spacing: px(18)
                Repeater {
                    model: raiz.datos.tipos || []
                    Rectangle {
                        id: tt
                        readonly property bool marcada: (raiz.resultado.tipo_i || 0) === index
                        readonly property var su: fn.info[fn.claves[index]] || fn.info["xv"]
                        width: (fn.width - px(18) * (fn.cuantos - 1)) / fn.cuantos
                        height: px(118); radius: px(30)
                        color: raiz.isla ? (marcada ? "#FFFFFF" : zt.containsMouse ? "#2A2A2E" : "#1E1E21")
                                       : marcada ? Qt.rgba(raiz.oro.r, raiz.oro.g, raiz.oro.b, zt.containsMouse ? 0.20 : 0.15)
                                       : Qt.rgba(1, 1, 1, zt.containsMouse ? 0.08 : 0.04)
                        border.width: raiz.isla ? 0 : marcada ? px(3) : Math.max(1, px(2))
                        border.color: marcada ? raiz.oro : Qt.rgba(1, 1, 1, zt.containsMouse ? 0.28 : 0.14)
                        Behavior on color { ColorAnimation { duration: 200 } }
                        Behavior on border.color { ColorAnimation { duration: 200 } }
                        scale: zt.pressed ? 0.97 : 1
                        Behavior on scale { NumberAnimation { duration: zt.pressed ? 90 : 280; easing.type: zt.pressed || raiz.isla ? Easing.OutQuad : Easing.OutBack; easing.overshoot: 1.6 } }
                        Rectangle {           // el círculo del icono
                            id: circ
                            x: px(fn.justas ? 18 : 28); anchors.verticalCenter: parent.verticalCenter
                            width: px(fn.justas ? 70 : 92); height: width; radius: width / 2
                            color: tt.marcada ? (raiz.isla ? "#000000" : raiz.oro) : Qt.rgba(1, 1, 1, 0.08)
                            Behavior on color { ColorAnimation { duration: 200 } }
                            Image { anchors.centerIn: parent; width: px(fn.justas ? 40 : 50); height: width; smooth: true
                                source: "image://icono/" + tt.su.icono + "/" + (tt.marcada && !raiz.isla ? "1A1407" : "FFFFFF") + "/" + Math.round(width)
                                sourceSize: Qt.size(width * 2, height * 2) }
                        }
                        Column {
                            anchors.left: circ.right; anchors.leftMargin: px(fn.justas ? 16 : 24)
                            anchors.right: parent.right; anchors.rightMargin: px(fn.justas ? 8 : 20)
                            anchors.verticalCenter: parent.verticalCenter
                            spacing: px(4)
                            Text { text: modelData; color: raiz.isla && tt.marcada ? "#000000" : "white"; font.family: raiz.familia; font.pixelSize: px(fn.justas ? 34 : 40)
                                font.weight: Font.Bold; elide: Text.ElideRight; width: parent.width }
                        }
                        Rectangle {           // la palomita de la elegida
                            visible: !raiz.isla
                            anchors.right: parent.right; anchors.top: parent.top
                            anchors.rightMargin: px(16); anchors.topMargin: px(16)
                            width: px(38); height: width; radius: width / 2
                            color: raiz.oro
                            opacity: tt.marcada ? 1 : 0
                            scale: tt.marcada ? 1 : 0.4
                            Behavior on opacity { NumberAnimation { duration: 180 } }
                            Behavior on scale { NumberAnimation { duration: 260; easing.type: Easing.OutBack } }
                            Image { anchors.centerIn: parent; width: px(22); height: width
                                source: "image://icono/palomita/1A1407/" + Math.round(width); sourceSize: Qt.size(width * 3, height * 3) }
                        }
                        MouseArea {
                            id: zt
                            anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                            onClicked: { var r = Object.assign({}, raiz.resultado); r.tipo_i = index; raiz.resultado = r }
                        }
                    }
                }
            }
            // (3-dic, la persona: «un espacio para colocar la fecha del evento, que en los videos pones fechas
            // equivocadas; al lado del nombre un icono o un cuadro») la fecha que va en los títulos y la tarjeta
            // (resultado.fecha = AAAA-MM-DD; vacía = la del material)
            Row {
            width: parent.width
            spacing: px(18)
            Column {
            spacing: px(22)
            width: fn.width - fecha.width - px(18)
            Rectangle {
                width: parent.width; height: px(96)
                radius: px(28)
                color: raiz.campoC(campo.activeFocus)
                border.width: Math.max(1, px(2))
                border.color: raiz.campoB(campo.activeFocus)
                Behavior on border.color { ColorAnimation { duration: 180 } }
                Behavior on color { ColorAnimation { duration: 180 } }
                Image { x: px(28); anchors.verticalCenter: parent.verticalCenter; width: px(36); height: width; smooth: true
                    source: "image://icono/lapiz/" + (campo.text ? raiz.oroHex : "9A9A9A") + "/" + Math.max(8, width); sourceSize: Qt.size(width * 2, height * 2) }
                TextInput {
                    id: campo
                    anchors.fill: parent; anchors.leftMargin: px(82); anchors.rightMargin: px(30)
                    verticalAlignment: TextInput.AlignVCenter
                    text: raiz.datos.nombre || ""

                    color: "white"; selectionColor: raiz.oro; selectedTextColor: raiz.tinta
                    font.family: raiz.familia; font.pixelSize: px(36)
                    clip: true
                    onTextEdited: { var r = Object.assign({}, raiz.resultado)   /* una copia: el mismo objeto no avisa del cambio */; r.nombre = text; raiz.resultado = r }
                    Keys.onReturnPressed: raiz.cerrar(raiz.primario)
                    Keys.onEscapePressed: raiz.cerrar(raiz.esc)
                    KeyNavigation.tab: campoF
                    Component.onCompleted: forceActiveFocus()
                    Text { visible: !campo.text; anchors.verticalCenter: parent.verticalCenter
                        text: fn.yo.ejemplo; color: Qt.rgba(1, 1, 1, 0.34)
                        font.family: raiz.familia; font.pixelSize: px(36) }
                }
            }
            }
            Column {
                id: fecha
                spacing: px(22)
                width: px(330)
                readonly property string iso: {
                    var m = /^(\d{1,2})\/(\d{1,2})\/(\d{4})$/.exec(String(campoF.text).replace(/\s+/g, ""))
                    if (!m) return ""
                    var d = parseInt(m[1], 10), me = parseInt(m[2], 10), a = parseInt(m[3], 10)
                    var f = new Date(a, me - 1, d)
                    if (a < 1990 || a > 2100 || f.getFullYear() !== a || f.getMonth() !== me - 1 || f.getDate() !== d) return ""
                    return a + "-" + (me < 10 ? "0" : "") + me + "-" + (d < 10 ? "0" : "") + d
                }
                readonly property bool mala: campoF.text.replace(/[\s\/_]/g, "").length > 0 && iso === ""
                function deIso(t) {
                    var m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(t || ""))
                    return m ? m[3] + "/" + m[2] + "/" + m[1] : ""
                }
                Rectangle {
                    id: cuadroF
                    objectName: "cuadroFecha"
                    width: parent.width; height: px(96)
                    radius: px(28)
                    function alCerrar() { campoF.forceActiveFocus() }
                    function abrirCal() {
                        cal.abrir(cuadroF, fecha.iso, function (iso) {
                            campoF.text = fecha.deIso(iso)
                            var r = Object.assign({}, raiz.resultado); r.fecha = iso; r.fecha_mala = false; raiz.resultado = r
                        })
                    }
                    color: raiz.campoC(campoF.activeFocus || cal.abierta)
                    border.width: Math.max(1, px(2))
                    border.color: fecha.mala && !campoF.activeFocus ? "#E06C5A" : raiz.campoB(campoF.activeFocus || cal.abierta)
                    Behavior on border.color { ColorAnimation { duration: 180 } }
                    Behavior on color { ColorAnimation { duration: 180 } }
                    Image {
                        id: iconoCal
                        anchors.left: parent.left; anchors.leftMargin: px(26)
                        anchors.verticalCenter: parent.verticalCenter
                        width: px(36); height: width; smooth: true
                        source: "image://icono/calendario/" + (fecha.iso ? raiz.oroHex : "9A9A9A") + "/" + Math.round(width)
                        sourceSize: Qt.size(width * 2, height * 2)
                        scale: fecha.iso ? 1 : 0.9
                        Behavior on scale { NumberAnimation { duration: 260; easing.type: Easing.OutBack } }
                    }
                    TextInput {
                        id: campoF
                        anchors.left: iconoCal.right; anchors.leftMargin: px(16)
                        anchors.right: parent.right; anchors.rightMargin: px(20)
                        anchors.top: parent.top; anchors.bottom: parent.bottom
                        verticalAlignment: TextInput.AlignVCenter
                        inputMask: "99/99/9999;_"
                        text: fecha.deIso(raiz.datos.fecha)
                        color: "white"; selectionColor: raiz.oro; selectedTextColor: raiz.tinta
                        font.family: raiz.familia; font.pixelSize: px(34)
                        clip: true
                        onTextEdited: { var r = Object.assign({}, raiz.resultado); r.fecha = fecha.iso; r.fecha_mala = fecha.mala; raiz.resultado = r }
                        Keys.onReturnPressed: raiz.cerrar(raiz.primario)
                        Keys.onEscapePressed: raiz.cerrar(raiz.esc)
                        KeyNavigation.backtab: campo
                        KeyNavigation.tab: campoFr
                        Keys.onDownPressed: cuadroF.abrirCal()
                    }
                    MouseArea {             // (3-dic) clic: el calendario (y el cuadro queda listo para escribir)
                        anchors.fill: parent
                        cursorShape: Qt.PointingHandCursor
                        onPressed: function (m) { campoF.forceActiveFocus(); cuadroF.abrirCal(); m.accepted = true }
                    }
                }
            }
            }
            // (8-dic, mejora 62) la frase del video aquí mismo (la página Textos está oculta): resultado.frase
            Column {
                visible: raiz.datos.frase !== undefined
                width: parent.width
                spacing: px(22)
                Text {
                    text: qsTr("Frase (opcional)")
                    color: Qt.rgba(1, 1, 1, 0.62); font.family: raiz.familia; font.pixelSize: px(26)
                    leftPadding: px(8)
                }
                Rectangle {
                    width: parent.width; height: px(96)
                    radius: px(28)
                    color: raiz.campoC(campoFr.activeFocus)
                    border.width: Math.max(1, px(2))
                    border.color: raiz.campoB(campoFr.activeFocus)
                    Behavior on border.color { ColorAnimation { duration: 180 } }
                    Behavior on color { ColorAnimation { duration: 180 } }
                    TextInput {
                        id: campoFr
                        anchors.fill: parent; anchors.leftMargin: px(30); anchors.rightMargin: px(30)
                        verticalAlignment: TextInput.AlignVCenter
                        text: raiz.datos.frase || ""
                        maximumLength: 120
                        color: "white"; selectionColor: raiz.oro; selectedTextColor: raiz.tinta
                        font.family: raiz.familia; font.pixelSize: px(32)
                        clip: true
                        onTextEdited: { var r = Object.assign({}, raiz.resultado); r.frase = text; raiz.resultado = r }
                        Keys.onReturnPressed: raiz.cerrar(raiz.primario)
                        Keys.onEscapePressed: raiz.cerrar(raiz.esc)
                        KeyNavigation.backtab: campoF
                        Text { visible: !campoFr.text; anchors.verticalCenter: parent.verticalCenter
                            text: qsTr("Por ejemplo: Hoy empieza mi historia"); color: Qt.rgba(1, 1, 1, 0.55)
                            font.family: raiz.familia; font.pixelSize: px(32) }
                    }
                }
            }
        }
    }

    // (1.9.12, la persona, con una captura de 22 pastillas «Descarga 4», «Plantilla 9»...: «no entiendo esto») Portadas:
    // cada plantilla con SU IMAGEN, su nombre y lo que dura; la que sale lleva marco verde y palomita, la que no, queda
    // apagada. Arriba dice cuantas salen y deja marcar todas o ninguna. datos.videos = [[valor, nombre, portada (url),
    // detalle]]; resultado.elegidos como en «videos».
    Component {
        id: formaPortadas
        Column {
            id: fp
            spacing: px(18)
            // (3-dic, la persona: «un botón de plantilla de boda o XV») datos.categorias = [[clave, texto, cuántas]]:
            // arriba se elige el tipo y abajo solo salen las suyas (videos[i][4] = su tipo). resultado.categoria
            readonly property var cats: raiz.datos.categorias || []
            readonly property string cat: raiz.resultado.categoria || raiz.datos.categoria || ""
            readonly property var lista: (raiz.datos.videos || []).filter(function (x) {
                return !fp.cat || !x[4] || x[4] === fp.cat })
            readonly property var eleg: (raiz.resultado.elegidos || []).filter(function (n) {
                return fp.lista.some(function (x) { return x[0] === n }) })
            // las marcadas del OTRO tipo se quedan como estaban
            function poner(l) {
                var otras = (raiz.resultado.elegidos || []).filter(function (n) {
                    return !fp.lista.some(function (x) { return x[0] === n }) })
                var r = Object.assign({}, raiz.resultado); r.elegidos = otras.concat(l); raiz.resultado = r
            }
            function ponerCat(c) { var r = Object.assign({}, raiz.resultado); r.categoria = c; raiz.resultado = r }
            Item {                                       // Boda | XV años: la pastilla dorada se desliza a la elegida
                visible: fp.cats.length > 1
                width: parent.width; height: visible ? px(84) : 0
                Rectangle {
                    id: segCat
                    anchors.horizontalCenter: parent.horizontalCenter
                    width: filaCat.width + px(12); height: px(76); radius: height / 2
                    color: raiz.isla ? "#1E1E21" : Qt.rgba(1, 1, 1, 0.05); border.width: raiz.isla ? 0 : Math.max(1, px(2)); border.color: Qt.rgba(1, 1, 1, 0.14)
                    Rectangle {
                        id: marcaCat
                        readonly property Item el: {
                            for (var i = 0; i < repCat.count; i++) { var it = repCat.itemAt(i); if (it && it.clave === fp.cat) return it }
                            return repCat.count ? repCat.itemAt(0) : null
                        }
                        x: el ? el.x + px(6) : 0; y: px(6); width: el ? el.width : 0; height: parent.height - px(12)
                        radius: height / 2; color: raiz.oro
                        Behavior on x { NumberAnimation { duration: 280; easing.type: raiz.isla ? Easing.OutQuint : Easing.OutBack; easing.overshoot: 1.1 } }
                        Behavior on width { NumberAnimation { duration: 280; easing.type: Easing.OutCubic } }
                    }
                    Row {
                        id: filaCat
                        x: px(6); anchors.verticalCenter: parent.verticalCenter
                        Repeater {
                            id: repCat
                            model: fp.cats
                            Item {
                                readonly property string clave: modelData[0]
                                readonly property bool sel: clave === fp.cat
                                width: tCat.implicitWidth + px(64); height: px(64)
                                Text {
                                    id: tCat; anchors.centerIn: parent
                                    text: modelData[1] + "  ·  " + modelData[2]
                                    color: parent.sel ? raiz.tinta : (zCat.containsMouse ? "white" : raiz.gris("#B9C2C6"))
                                    Behavior on color { ColorAnimation { duration: 180 } }
                                    font.family: raiz.familia; font.pixelSize: px(30); font.weight: Font.DemiBold
                                }
                                MouseArea { id: zCat; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                    onClicked: fp.ponerCat(parent.clave) }
                            }
                        }
                    }
                }
            }
            Text {                                       // un tipo sin plantillas todavía
                visible: fp.lista.length === 0
                width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap
                text: "Todavía no tienes plantillas de " + (fp.cat === "xv" ? "XV años" : "boda") +
                      ": pulsa «Agregar otra» y la que subas queda en este tipo."
                color: raiz.gris("#B9C2C6"); font.family: raiz.familia; font.pixelSize: px(28)
                topPadding: px(30); bottomPadding: px(30)
            }
            Item {
                visible: fp.lista.length > 0
                width: parent.width; height: visible ? px(64) : 0
                Row {
                    anchors.verticalCenter: parent.verticalCenter; spacing: px(14)
                    Rectangle { anchors.verticalCenter: parent.verticalCenter; width: px(26); height: width; radius: width / 2
                        color: "#FFFFFF" }
                    Text { anchors.verticalCenter: parent.verticalCenter; color: "white"
                        text: fp.eleg.length === 0 ? "Ninguna sale todavía: toca las que quieras"
                              : fp.eleg.length === 1 ? "Sale 1 plantilla (1 video más)"
                              : "Salen " + fp.eleg.length + " de " + fp.lista.length + " (" + fp.eleg.length + " videos más)"
                        font.family: raiz.familia; font.pixelSize: px(32); font.weight: Font.DemiBold }
                }
                Row {
                    anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; spacing: px(12)
                    Pastilla { chica: true; texto: "Todas"; onClic: fp.poner(fp.lista.map(function(x) { return x[0] })) }
                    Pastilla { chica: true; texto: "Ninguna"; onClic: fp.poner([]) }
                }
            }
            Flickable {
                id: rueda
                visible: fp.lista.length > 0
                width: parent.width
                readonly property real sep: px(18)
                readonly property int columnas: Math.max(3, Math.min(7, Math.floor((width + sep) / (px(176) + sep))))
                readonly property real ancho: Math.floor((width - sep * (columnas - 1)) / columnas)
                readonly property real altoCelda: ancho * 16 / 9 * 0.78 + px(84)
                height: Math.min(rejilla.height, Math.max(altoCelda, Math.min(altoCelda * 2 + sep, raiz.height - px(raiz.isla ? 720 : 840))))
                contentWidth: width; contentHeight: rejilla.height
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                Flow {
                    id: rejilla
                    width: rueda.width; spacing: rueda.sep
                    Repeater {
                        model: fp.lista
                        Item {
                            id: celda
                            readonly property bool marcada: fp.eleg.indexOf(modelData[0]) >= 0
                            width: rueda.ancho; height: rueda.altoCelda
                            scale: zc.pressed ? 0.97 : 1
                            Behavior on scale { NumberAnimation { duration: 120; easing.type: Easing.OutCubic } }
                            Rectangle {
                                id: foto
                                width: parent.width; height: parent.height - px(84)
                                radius: px(22); color: raiz.isla ? "#1E1E21" : "#0C1A22"; clip: true
                                border.width: celda.marcada ? px(5) : px(2)
                                border.color: celda.marcada ? "#FFFFFF" : Qt.rgba(1, 1, 1, zc.containsMouse ? 0.45 : 0.16)
                                Behavior on border.color { ColorAnimation { duration: 160 } }
                                Image {
                                    anchors.fill: parent; anchors.margins: parent.border.width
                                    source: modelData[2] || ""; asynchronous: true; fillMode: Image.PreserveAspectCrop
                                    sourceSize.width: 360
                                    opacity: celda.marcada ? 1 : (zc.containsMouse ? 0.75 : 0.42)
                                    Behavior on opacity { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
                                }
                                Rectangle {          // la palomita de «sale»
                                    x: parent.width - width - px(12); y: px(12)
                                    width: px(46); height: width; radius: width / 2; color: "#FFFFFF"
                                    scale: celda.marcada ? 1 : 0.4; opacity: celda.marcada ? 1 : 0
                                    Behavior on scale { NumberAnimation { duration: 220; easing.type: Easing.OutBack; easing.overshoot: 2.0 } }
                                    Behavior on opacity { NumberAnimation { duration: 140 } }
                                    Image { anchors.centerIn: parent; width: parent.width * 0.6; height: width
                                        source: "image://icono/palomita/04150D/" + width; sourceSize: Qt.size(width * 4, height * 4) }
                                }
                            }
                            Text { y: foto.height + px(8); width: parent.width; horizontalAlignment: Text.AlignHCenter
                                text: modelData[1]; elide: Text.ElideRight
                                color: celda.marcada ? "white" : raiz.gris("#9DB0B6")
                                font.family: raiz.familia; font.pixelSize: px(27); font.weight: Font.DemiBold }
                            Text { y: foto.height + px(44); width: parent.width; horizontalAlignment: Text.AlignHCenter
                                text: modelData[3] || ""          // («Sale · » delante no cabia: la palomita y el verde ya lo dicen)
                                elide: Text.ElideRight
                                color: celda.marcada ? "#FFFFFF" : raiz.isla ? "#7C7C84" : "#73858B"
                                font.family: raiz.familia; font.pixelSize: px(22) }
                            MouseArea {
                                id: zc; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                onClicked: {
                                    var l = fp.eleg.slice(); var i = l.indexOf(modelData[0])
                                    if (i >= 0) l.splice(i, 1); else l.push(modelData[0])
                                    fp.poner(l)
                                }
                            }
                        }
                    }
                }
                // la barra de la rueda, a la vista si hay mas abajo
                Rectangle {
                    visible: rueda.contentHeight > rueda.height + 1
                    x: rueda.width - width; width: px(8); radius: width / 2; color: Qt.rgba(1, 1, 1, 0.35)
                    y: rueda.contentY + rueda.contentY / Math.max(1, rueda.contentHeight) * rueda.height
                    height: Math.max(px(40), rueda.height * rueda.height / Math.max(1, rueda.contentHeight))
                }
            }
            Text {
                visible: rueda.contentHeight > rueda.height + 1
                width: parent.width; horizontalAlignment: Text.AlignHCenter
                text: qsTr("Hay más abajo: usa la rueda"); color: raiz.gris("#A6B0B4")
                font.family: raiz.familia; font.pixelSize: px(22)
            }
        }
    }

    // Videos: una pastilla por video (uno o varios)
    Component {
        id: formaVideos
        Flow {
            spacing: px(12)
            Repeater {
                model: raiz.datos.videos || []
                Pastilla {
                    chica: true
                    width: Math.max(implicitWidth, px(250))
                    texto: modelData[1]
                    marcada: (raiz.resultado.elegidos || []).indexOf(modelData[0]) >= 0
                    onClic: {
                        var r = Object.assign({}, raiz.resultado)   /* una copia: el mismo objeto no avisa del cambio y la pastilla no se marcaba */
                        var l = (r.elegidos || []).slice()
                        var i = l.indexOf(modelData[0])
                        if (raiz.datos.varios) { if (i >= 0) l.splice(i, 1); else l.push(modelData[0]) }
                        else l = [modelData[0]]
                        r.elegidos = l
                        raiz.resultado = r
                    }
                }
            }
        }
    }
}
