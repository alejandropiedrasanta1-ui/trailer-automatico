// (22-dic, mejora 2616) LA IA MIRA: la toma que la IA grande está viendo, cuadro a cuadro y con los cuadros de verdad. En la cámara
// lenta, los cuadros pasan según los va sacando («miraya»). Todo viene de datos_analisis._Obra (_dato_mira, _mira): lo que no contestó,
// no sale. (mejora 2618) Con las notas que la IA da a cada cuadro (2555): la cabeza se para en dos cuadros a que se lea lo que vio, y al
// final se queda el mejor de la toma.
// (24-dic, la persona: «menos texto es mejor, en vez de texto motion graphics») Un reproductor: la foto llena la escena y, encima, lo que
// la IA vio en siete palabras como mucho. Abajo, la toma de principio a fin con la nota de cada cuadro, y en oro lo que sirve; arriba, su
// nota en su aro y, al acabar, los corazones de la emoción y la palomita (o la cruz). El cuadro que no sirve pierde el color, se sacude y
// lleva el dibujo de por qué.
import QtQuick
import QtQuick.Effects

Item {
    id: mi
    property var pagina: null
    property var dia: null             // AnalisisDia: cada toma sale de su hora y vuelve a ella
    property var mira: null            // {id, tipo, i, dur, hora, frase, marcas, a, b, emo, ver, seg, luz, pista}
                                       //  y, con notas: {notas: [[dónde, nota]], mejor: una marca, ms}; una marca es [dónde, el dibujo de lo que le pasa, imagen, m:ss, nota, frase]
    property var ya: null              // {n, id, url, u, nota, dice, mal}: el cuadro que mira ahora (tipo «vivo»)
    property var grande: null          // {id, url}: el mejor de esa toma, sacado del video a tamaño de pantalla (llega un segundo después)
    property bool vivo: false
    property bool quieta: false
    property string familia: "Segoe UI"
    readonly property bool anima: vivo && !quieta
    readonly property color oro: "#E2B04F"
    readonly property color claro: "#C9D2D5"
    readonly property color rojo: "#E5534B"
    readonly property bool enVivo: mira !== null && mira.tipo === "vivo"
    readonly property bool lenta: mira !== null && (mira.tipo === "vivo" || mira.tipo === "lenta")
    readonly property var marcas: mira && mira.marcas ? mira.marcas : []
    readonly property var notas: mira && mira.notas ? mira.notas : []
    readonly property var mejor: mira && mira.mejor ? mira.mejor : null
    readonly property int tomaDe: mira ? mira.i : -1
    readonly property string luz: mira ? mira.luz || "" : ""      // (por su archivo: la página la pide desde otro hilo)
    readonly property real fw: 972
    readonly property real fh: 547
    property real pos: 0               // la cabeza, de 0 a 1 de la toma
    property real sale: 0              // lo que se sabe al acabar: la emoción, lo que sirve y el veredicto
    property var vistos: []            // en vivo: por dónde ha pasado (0 a 1)
    readonly property int cual: {      // la última marca por la que pasó la cabeza
        var r = -1
        for (var i = 0; i < marcas.length; i++) if (marcas[i][0] <= pos + 0.0005) r = i
        return r
    }
    function seg(t, a, b) { return Math.max(0, Math.min(1, (t - a) / (b - a))) }
    function oc(g) { return 1 - Math.pow(1 - g, 3) }
    function ob(g) { var u = g - 1; return 1 + 2.7 * u * u * u + 1.7 * u * u }

    // ---- el cuadro que toca: el visor (AnalisisFoto) no sale vacío ni con el de la toma de antes
    readonly property bool hayCuadro: mira !== null && visor.toma === mira.id
    function pon(url) { if (url && mira) visor.muestra(url, mira.id, mira.i) }
    // qué cuadro toca: el de la última marca o, al llegar al final, el mejor de la toma (-1, ninguno; -2, el mejor)
    property int deToma: -1            // la toma que corre: al cambiar «mira», «cual» y «pos» son un momento los de la de antes
    readonly property int toca: !mira || mira.id !== deToma || enVivo ? -1 : pos >= 1 && mejor !== null ? -2 : cual
    onTocaChanged: ponToca()
    function ponToca() {                                     // (de «mira» mismo: recién cambiada, «mejor» y «marcas» son los de antes)
        var q = !mira ? null : toca === -2 ? mira.mejor || null : toca >= 0 && mira.marcas ? mira.marcas[toca] || null : null
        if (!q) return
        ve(q[4] || 0, q[5] || "", q[1])
        pon(toca === -2 && grande && grande.id === mira.id ? grande.url : q[2]); if (anima) enfoca.restart()
    }
    onGrandeChanged: if (grande && mira && grande.id === mira.id && toca === -2) { pon(grande.url); if (anima) enfoca.restart() }
    onYaChanged: if (ya && enVivo && ya.id === mira.id) {
        pon(ya.url); pos = ya.u; vistos = vistos.concat([ya.u]).slice(-260); ve(ya.nota || 0, ya.dice || "", ya.mal || "")
        if (anima) enfoca.restart()
    }
    // lo que se sabe de ese cuadro: su nota, por qué no sirve y lo que vio. (Uno que no dijo nada no borra la frase de antes: parpadeaba)
    property int nota: 0
    property string mal: ""
    function ve(n, texto, que) {
        nota = n; mal = que
        if (n) { if (anima) pone.restart(); else { pone.stop(); notaF = 1 } }
        if (texto !== "") dice(texto)
    }
    property real notaF: 1
    NumberAnimation { id: pone; target: mi; property: "notaF"; from: 0; to: 1; duration: 620 }
    property string texto: ""
    property real letras: 1
    function dice(t) {
        if (t === texto) return
        texto = t
        if (anima && t !== "") escribe.restart(); else { escribe.stop(); letras = 1 }
    }
    NumberAnimation { id: escribe; target: mi; property: "letras"; from: 0; to: 1; duration: 640 }
    // el camino de la cabeza: [desde, hasta (0 a 1 del tiempo), de dónde, a dónde]; entre uno y otro está parada en una frase
    property var pasos: []
    property real av: 0
    onAvChanged: if (pasos.length) pos = donde(av)
    function donde(a) {
        for (var i = 0; i < pasos.length; i++) {
            var q = pasos[i]
            if (a < q[0]) return q[2]
            if (a <= q[1]) { var g = (a - q[0]) / Math.max(0.000001, q[1] - q[0]); return q[2] + (q[3] - q[2]) * (g < 0.5 ? 2 * g * g : 1 - Math.pow(2 - 2 * g, 2) / 2) }
        }
        return 1
    }
    function camino(ms, total) {
        var ps = [], out = [], t = 0, de = 0, i
        for (i = 0; i < ms.length; i++) if (ms[i][4]) ps.push(ms[i][0])
        var viaje = total - 1900 * ps.length                 // (datos_analisis: VIAJE_MS + PARA_MS por frase)
        ps.push(1)
        for (i = 0; i < ps.length; i++) {
            var tarda = viaje * (ps[i] - de) / total
            out.push([t, t + tarda, de, ps[i]]); t += tarda + 1900 / total; de = ps[i]
        }
        return out
    }
    onMiraChanged: empieza()
    Component.onCompleted: empieza()
    function empieza() {
        if (!mira) return
        // (todo de «mira»: al cambiar, «marcas» y «enVivo» son aún los de la toma de antes, y salía su cuadro con estas palabras)
        var ms = mira.marcas || [], v = mira.tipo === "vivo"
        corre.stop(); vistos = []; pasos = []; nota = 0; mal = ""; dice(mira.frase || "")
        sinCorrer = !vivo && !quieta && !v
        if (quieta || !vivo) { pos = v ? 0 : 1; sale = 1; sube = 1; deToma = mira.id; ponToca(); return }
        pos = -0.01; sale = 0; sube = 0; av = 0; deToma = mira.id
        if (!v && ms.length) pon(ms[0][2])                   // el primero, ya: la toma entra con lo suyo
        tardaPos = v ? 1 : mira.ms || Math.max(2600, Math.min(4700, 420 * ms.length))
        pasos = v ? [] : camino(ms, tardaPos)
        corre.restart()
    }
    property bool sinCorrer: false     // llegó con la escena aún escondida (la cinta bajando): corre al salir
    onVivoChanged: if (vivo && mira && !enVivo && (sale < 1 || sinCorrer)) empieza()
    property int tardaPos: 2600
    property real sube: 0              // las barras de las notas, levantándose de la primera a la última
    SequentialAnimation {
        id: corre
        PauseAnimation { duration: 120 }
        ParallelAnimation {
            NumberAnimation { target: mi; property: "sube"; to: 1; duration: 1400 }
            NumberAnimation { target: mi; property: "av"; from: 0; to: 1; duration: mi.tardaPos }
        }
        NumberAnimation { target: mi; property: "sale"; to: 1; duration: 1400 }
    }

    AnalisisFoto {
        id: visor
        x: (mi.width - mi.fw) / 2; y: 4; z: nace < 1 ? 20 : 0; width: mi.fw; height: mi.fh; radio: 18
        cinta: mi.dia; vivo: mi.anima; seco: mi.enVivo; velo: 0.44
        opacity: mi.hayCuadro || nace < 1 ? 1 : 0
        Behavior on opacity { enabled: mi.anima; NumberAnimation { duration: 240 } }
        // mientras la recorre, por cada cuadro; al acabar manda la toma: si vale, no se queda en gris porque su mejor cuadro sea flojo
        readonly property bool vale: mi.mira !== null && (mi.mira.ver === "buena" || mi.mira.ver === "recortar") && mi.sale > 0.3
        readonly property bool mala: mi.mira !== null && mi.mira.ver === "mala" && mi.sale > 0.3
        fuera: mala || !vale && (mi.mal !== "" || mi.nota > 0 && mi.nota < 5) && mi.notaF > 0.4
        colorBorde: mi.toca === -2 && mi.nota >= 8 ? "#E2B04F" : "#38FFFFFF"
        Rectangle { x: 1; y: 1; width: parent.width - 2; height: 118; topLeftRadius: 17; topRightRadius: 17
            gradient: Gradient { GradientStop { position: 0; color: "#A8060B0D" } GradientStop { position: 1; color: "#00060B0D" } } }
        Pista { texto: mi.mira ? mi.mira.pista || "" : "" }
        // las esquinas del visor: se cierran un poco con cada cuadro
        property real cierra: 1
        NumberAnimation { id: enfoca; target: visor; property: "cierra"; from: 0; to: 1; duration: 340; easing.type: Easing.OutCubic }
        Repeater {
            model: 4
            Item {
                required property int index
                readonly property real m: 20 - 9 * (1 - visor.cierra)
                x: index % 2 ? visor.width - m : m; y: index > 1 ? visor.height - m : m; z: 5
                opacity: 0.55 + 0.45 * visor.cierra
                Rectangle { width: 28; height: 2.5; radius: 1; color: visor.fuera ? mi.rojo : "#F4F5F5"; x: parent.index % 2 ? -28 : 0; y: parent.index > 1 ? -2.5 : 0 }
                Rectangle { width: 2.5; height: 28; radius: 1; color: visor.fuera ? mi.rojo : "#F4F5F5"; x: parent.index % 2 ? -2.5 : 0; y: parent.index > 1 ? -28 : 0 }
            }
        }

        // ---- la hora; en la cámara lenta, el caracol y, al acabar, los segundos que valen
        Text { id: hora; z: 6; x: 40; y: 32; text: mi.mira ? mi.mira.hora : ""; color: "#F4F5F5"; font.family: mi.familia; font.pixelSize: 34; font.weight: Font.Bold; font.features: { "tnum": 1 } }
        Row {
            z: 6; x: 40 + (hora.text !== "" ? hora.width + 26 : 0); anchors.verticalCenter: hora.verticalCenter; spacing: 11; visible: mi.lenta
            Image { width: 36; height: 36; source: mi.lenta ? "image://icono/lento/E2B04F/22" : ""; sourceSize: Qt.size(72, 72); smooth: true }
            Text { anchors.verticalCenter: parent.verticalCenter; text: mi.mira ? mi.mira.seg || "" : ""; opacity: mi.seg(mi.sale, 0.3, 0.6); color: mi.oro
                font.family: mi.familia; font.pixelSize: 30; font.weight: Font.Bold; font.features: { "tnum": 1 } }
        }
        // ---- cuánta emoción hay: de uno a cinco corazones
        Row {
            z: 6; x: hora.x; y: 82; spacing: 7; visible: mi.mira !== null && mi.mira.emo > 0 && mi.sale > 0
            Repeater {
                model: 5
                Image {
                    required property int index
                    readonly property bool lleno: mi.mira !== null && index < mi.mira.emo
                    readonly property real g: mi.seg(mi.sale, 0.08 * index, 0.08 * index + 0.3)
                    width: 25; height: 25; scale: Math.max(0, mi.ob(g)); opacity: lleno ? 1 : 0.32
                    source: "image://icono/" + (lleno ? "corazon_lleno/F07FB4" : "corazon/FFFFFF") + "/15"; sourceSize: Qt.size(50, 50); smooth: true
                }
            }
        }
        // ---- la nota de ese cuadro y, al acabar, si la toma sirve: palomita, tijeras (se recorta) o cruz
        Item {
            z: 6; x: parent.width - 122; y: 30; width: 86; height: 86
            readonly property bool juzgada: mi.mira !== null && mi.mira.ver !== "" && mi.sale > 0.42 && !mi.enVivo
            readonly property bool conNota: mi.nota > 0 && !(juzgada && (mi.nota < 5) !== (mi.mira.ver === "mala"))      // (un 4 en rojo con su palomita verde no hay quien lo entienda: manda el veredicto)
            visible: conNota || juzgada
            Rectangle { anchors.fill: parent; radius: 43; color: "#B80A1012"; visible: parent.conNota }
            AnalisisNota { anchors.centerIn: parent; width: 76; nota: mi.nota; va: mi.notaF; familia: mi.familia; visible: parent.conNota }
            Aro {
                readonly property bool solo: !parent.conNota
                visible: parent.juzgada
                width: solo ? 72 : 38; height: width; x: solo ? 7 : 58; y: solo ? 7 : 56; vivo: mi.anima
                estado: !parent.juzgada ? "espera" : mi.mira.ver === "mala" ? "mal" : "listo"
                Rectangle { z: -1; anchors.fill: parent; anchors.margins: -4; radius: width / 2; color: "#E60A1012" }
            }
        }
        // ---- por qué ese cuadro no sirve
        Rectangle {
            z: 6; width: 92; height: 92; radius: 46; anchors.centerIn: parent; anchors.verticalCenterOffset: -20; color: "#D8140A08"; border.width: 2; border.color: mi.rojo
            property string que: ""
            readonly property string pide: visor.vale ? "" : mi.mal
            onPideChanged: if (pide !== "") que = pide
            property real g: pide !== "" ? 1 : 0
            Behavior on g { id: gB; enabled: mi.anima; NumberAnimation { duration: gB.targetValue > 0.5 ? 380 : 140 } }
            opacity: Math.min(1, 2 * g); scale: pide !== "" ? Math.max(0, mi.ob(g)) : 1; visible: g > 0.01
            Image { anchors.centerIn: parent; width: 48; height: 48; source: parent.que === "" ? "" : "image://icono/" + parent.que + "/FFC9C2/29"; sourceSize: Qt.size(96, 96); smooth: true }
        }
        // ---- lo que vio, como un subtítulo (lo que falta por escribir, invisible, guarda el sitio)
        Text {
            readonly property int n: Math.ceil(Math.min(1, mi.letras * 1.1) * mi.texto.length)
            z: 6; anchors.horizontalCenter: parent.horizontalCenter; y: parent.height - (mi.notas.length ? 122 : 104); textFormat: Text.StyledText
            text: mi.texto.slice(0, n).replace(/&/g, "&amp;").replace(/</g, "&lt;") + (n < mi.texto.length ? "<font color=\"#00000000\">" + mi.texto.slice(n).replace(/&/g, "&amp;").replace(/</g, "&lt;") + "</font>" : "")
            color: "#FFFFFF"; font.family: mi.familia; font.pixelSize: 33; font.weight: Font.DemiBold; font.letterSpacing: -0.3
            scale: Math.min(1, (visor.width - 90) / Math.max(1, implicitWidth))
        }

        // ---- la toma, de principio a fin: la nota de cada cuadro, por dónde va y, al acabar, en oro lo que sirve
        Item {
            id: regla
            z: 6; x: 40; y: parent.height - 34; width: parent.width - 80; height: 4; visible: mi.mira !== null && mi.mira.dur > 0
            readonly property real grueso: Math.max(3, Math.min(13, 0.62 * width / Math.max(1, mi.notas.length)))
            Rectangle { width: parent.width; height: 4; radius: 2; color: "#50FFFFFF" }
            Repeater {
                model: mi.notas.length
                Rectangle {
                    required property int index
                    readonly property var q: mi.notas[index] || [0, 0]
                    x: Math.max(0, Math.min(regla.width - width, q[0] * regla.width - width / 2)); width: regla.grueso
                    height: Math.max(2, 3.7 * q[1] * mi.oc(mi.seg(mi.sube, q[0] * 0.62, q[0] * 0.62 + 0.38))); y: -3 - height
                    radius: Math.min(2, width / 2); color: q[1] < 5 ? mi.rojo : q[1] >= 8 ? mi.oro : "#F4F5F5"
                    opacity: mi.enVivo || q[0] <= mi.pos + 0.001 ? 1 : 0.42
                }
            }
            Rectangle { height: 4; radius: 2; color: mi.oro; visible: mi.mira !== null && mi.mira.b > mi.mira.a && mi.mira.ver !== "mala"
                x: mi.mira ? mi.mira.a * regla.width : 0; width: mi.mira ? Math.max(0, mi.mira.b - mi.mira.a) * regla.width * mi.oc(mi.seg(mi.sale, 0.1, 0.7)) : 0 }
            Repeater {                      // en vivo: cada cuadro por el que ya pasó
                model: mi.enVivo ? mi.vistos.length : 0
                Rectangle { required property int index; width: 2; height: 10; radius: 1; y: -3; color: mi.claro; opacity: 0.55; x: (mi.vistos[index] || 0) * regla.width - 1 }
            }
            Repeater {                      // cada cuadro que miró: en rojo el que no sirve
                model: mi.notas.length ? 0 : mi.marcas.length
                Rectangle {
                    required property int index
                    readonly property var q: mi.marcas[index] || [0, "", "", ""]
                    readonly property bool paso: mi.cual >= index
                    width: 12; height: 12; radius: 6; y: -4; x: Math.max(0, Math.min(regla.width - 12, q[0] * regla.width - 6))
                    color: !paso ? "#8A9599" : q[1] !== "" ? mi.rojo : "#FFFFFF"; border.width: 2; border.color: "#0A1012"
                    scale: mi.cual === index && mi.pos < 1 ? 1.5 : 1
                    Behavior on scale { enabled: mi.anima; NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
                    Behavior on color { enabled: mi.vivo; ColorAnimation { duration: 180 } }
                }
            }
            Repeater {                      // se recorta: las tijeras, donde empieza y donde acaba lo bueno
                model: mi.mira !== null && mi.mira.ver === "recortar" && mi.mira.b > mi.mira.a ? 2 : 0
                Rectangle {
                    required property int index
                    readonly property real g: mi.seg(mi.sale, 0.35 + 0.15 * index, 0.7 + 0.15 * index)
                    readonly property real u: index ? mi.mira.b : mi.mira.a
                    width: 30; height: 30; radius: 15; color: "#F00A1012"; border.width: 1.4; border.color: mi.oro; x: u * regla.width - 15; y: -13
                    visible: g > 0 && u > 0.004 && u < 0.996; scale: Math.max(0, mi.ob(g))
                    Image { anchors.centerIn: parent; width: 16; height: 16; source: "image://icono/corte/E2B04F/10"; sourceSize: Qt.size(32, 32); smooth: true; mirror: parent.index === 1 }
                }
            }
            Rectangle {                     // la cabeza
                x: Math.max(0, Math.min(1, mi.pos)) * regla.width - 1.5; y: -42; width: 3; height: 52; radius: 1.5; color: mi.oro
                opacity: mi.enVivo || mi.pos < 1 ? 1 : 0
                Behavior on opacity { enabled: mi.vivo; NumberAnimation { duration: 300 } }
                Behavior on x { enabled: mi.enVivo && mi.anima; NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
            }
        }
    }
}