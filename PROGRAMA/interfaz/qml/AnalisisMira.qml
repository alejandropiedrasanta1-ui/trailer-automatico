// (22-dic, mejora 2616) LA IA MIRA: la toma que la IA grande está viendo, cuadro a cuadro y con los cuadros de verdad; debajo,
// de dónde a dónde dura, cada cuadro mirado con lo que dijo de él y el trozo que sirve; al lado, lo que contestó, letra a
// letra: qué pasa, el plano, cómo va la cámara, la emoción de 1 a 5 y si sirve. En la cámara lenta, los cuadros pasan según
// los va sacando («miraya»). Todo viene de datos_analisis._Obra (_dato_mira, _mira): lo que no contestó, no sale.
// (mejora 2618) Con las notas que la IA da a cada cuadro (2555): sobre la línea, una barra por nota; la cabeza se para en dos
// cuadros a que se lea lo que vio, y al final se queda el mejor de la toma. En la cámara lenta, lo que dijo al pasar por ahí.
import QtQuick
import QtQuick.Effects

Item {
    id: mi
    property var pagina: null
    property var dia: null             // AnalisisDia: cada toma sale de su hora y vuelve a ella
    property var mira: null            // {id, tipo, k, n, nombre, hora, cam, i, dur, fin, frase, palabras, marcas, a, b, emo, ver, es, tramo, datos}
                                       //  y, con notas: {notas: [[dónde, nota]], mejor: una marca, ms}; una marca es [dónde, qué le pasa, imagen, m:ss, nota, frase]
    property var ya: null              // {n, id, url, u, s, nota, dice, mal}: el cuadro que mira ahora (tipo «vivo»)
    property bool vivo: false
    property bool quieta: false
    property string familia: "Segoe UI"
    readonly property color oro: "#E2B04F"
    readonly property color claro: "#C9D2D5"
    readonly property color gris: "#A4AEB2"
    readonly property color rojo: "#E0523F"
    readonly property bool enVivo: mira !== null && mira.tipo === "vivo"
    readonly property var marcas: mira && mira.marcas ? mira.marcas : []
    readonly property var notas: mira && mira.notas ? mira.notas : []
    readonly property var mejor: mira && mira.mejor ? mira.mejor : null
    readonly property int tomaDe: mira ? mira.i : -1
    // los cuadros de los que dijo algo, según se para en ellos, y al final el mejor de la toma
    readonly property var dichos: {
        var ps = marcas.filter(function (q) { return q[4] > 0 && q[5] !== "" }).slice(0, 3)
        return mejor !== null && !ps.some(function (q) { return q[0] === mejor[0] }) ? ps.slice(0, 2).concat([mejor]) : ps
    }
    readonly property string luz: marcas.length ? marcas[Math.floor(marcas.length / 2)][2] : ""
    readonly property real fw: 712
    readonly property real fh: 400
    property real pos: 0               // la cabeza, de 0 a 1 de la toma
    property real letras: 0
    property real sale: 0              // los datos de abajo y el veredicto
    property var vistos: []            // en vivo: por dónde ha pasado (0 a 1)
    readonly property int cual: {      // la última marca por la que pasó la cabeza
        var r = -1
        for (var i = 0; i < marcas.length; i++) if (marcas[i][0] <= pos + 0.0005) r = i
        return r
    }
    function mix(a, b, g) { return a + (b - a) * g }
    function seg(t, a, b) { return Math.max(0, Math.min(1, (t - a) / (b - a))) }
    function oc(g) { return 1 - Math.pow(1 - g, 3) }

    // ---- el cuadro que toca: el visor (AnalisisFoto) no sale vacío ni con el de la toma de antes
    readonly property bool hayCuadro: mira !== null && visor.toma === mira.id
    function pon(url) { if (url && mira) visor.muestra(url, mira.id, mira.i) }
    // qué cuadro toca: el de la última marca o, al llegar al final, el mejor de la toma (-1, ninguno; -2, el mejor)
    property int deToma: -1            // la toma que corre: al cambiar «mira», «cual» y «pos» son un momento los de la de antes
    readonly property int toca: !mira || mira.id !== deToma || enVivo ? -1 : pos >= 1 && mejor !== null ? -2 : cual
    onTocaChanged: ponToca()
    function ponToca() {                                     // (de «mira» mismo: recién cambiada, «mejor» y «marcas» son los de antes)
        var q = !mira ? null : toca === -2 ? mira.mejor || null : toca >= 0 && mira.marcas ? mira.marcas[toca] || null : null
        lee(q ? q[4] || 0 : 0, q ? q[5] || "" : "", q ? q[1] : "")
        if (q) { pon(q[2]); if (vivo && !quieta) enfoca.restart() }
    }
    onYaChanged: if (ya && enVivo && ya.id === mira.id) {
        pon(ya.url); pos = ya.u; vistos = vistos.concat([ya.u]).slice(-260); lee(ya.nota || 0, ya.dice || "", ya.mal || "")
        if (vivo && !quieta) enfoca.restart()
    }
    // lo que vio en ese cuadro: solo cambia si dice otra cosa
    function lee(nota, texto, mal) {
        if (!nota) { dicho.hay = false; return }
        if (dicho.hay && dicho.texto === texto && dicho.nota === nota) return
        dicho.nota = nota; dicho.texto = texto; dicho.mal = mal; dicho.hay = true
        if (vivo && !quieta) escribe.restart(); else { escribe.stop(); dicho.va = 1 }
    }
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
        corre.stop(); vistos = []; pasos = []; if (v) lee(0, "", "")
        sinCorrer = !vivo && !quieta && !v
        if (quieta || !vivo) { pos = v ? 0 : 1; letras = 1; sale = 1; sube = 1; deToma = mira.id; ponToca(); return }
        pos = -0.01; letras = 0; sale = 0; sube = 0; av = 0; deToma = mira.id
        if (!v && ms.length) pon(ms[0][2])                   // el primero, ya: la toma entra con lo suyo
        tardaLetras = v ? 200 : 1900; tardaPos = v ? 1 : mira.ms || Math.max(2600, Math.min(4700, 420 * ms.length))
        pasos = v ? [] : camino(ms, tardaPos)
        corre.restart()
    }
    property bool sinCorrer: false     // llegó con la escena aún escondida (la cinta bajando): corre al salir
    onVivoChanged: if (vivo && mira && !enVivo && (sale < 1 || sinCorrer)) empieza()
    property int tardaLetras: 1900
    property int tardaPos: 2600
    property real sube: 0              // las barras de las notas, levantándose de la primera a la última
    ParallelAnimation {
        id: corre
        NumberAnimation { target: mi; property: "letras"; to: 1; duration: mi.tardaLetras }
        NumberAnimation { target: mi; property: "sube"; to: 1; duration: 1500 }
        SequentialAnimation {
            PauseAnimation { duration: 120 }
            NumberAnimation { target: mi; property: "av"; from: 0; to: 1; duration: mi.tardaPos }
        }
        SequentialAnimation {
            PauseAnimation { duration: 1700 }
            NumberAnimation { target: mi; property: "sale"; to: 1; duration: 1500 }
        }
    }

    // ---- el cuadro
    AnalisisFoto {
        id: visor
        x: 0; y: 4; z: nace < 1 ? 20 : 0; width: mi.fw; height: mi.fh; radio: 16
        cinta: mi.dia; vivo: mi.vivo && !mi.quieta; seco: mi.enVivo
        opacity: mi.hayCuadro || nace < 1 ? 1 : 0
        Behavior on opacity { enabled: mi.vivo && !mi.quieta; NumberAnimation { duration: 240 } }
        velo: dicho.visible ? 0.40 * dicho.opacity : 0
        fuera: dicho.hay && dicho.nota < 5 && dicho.va > 0.6
        // las esquinas del visor: se cierran un poco con cada cuadro
        property real cierra: 1
        NumberAnimation { id: enfoca; target: visor; property: "cierra"; from: 0; to: 1; duration: 340; easing.type: Easing.OutCubic }
        Repeater {
            model: 4
            Item {
                required property int index
                readonly property real m: 20 - 8 * (1 - visor.cierra)
                x: index % 2 ? visor.width - m : m; y: index > 1 ? visor.height - m : m; z: 5
                opacity: 0.55 + 0.45 * visor.cierra
                Rectangle { width: 26; height: 2.5; radius: 1; color: visor.fuera ? mi.rojo : "#F4F5F5"; x: parent.index % 2 ? -26 : 0; y: parent.index > 1 ? -2.5 : 0 }
                Rectangle { width: 2.5; height: 26; radius: 1; color: visor.fuera ? mi.rojo : "#F4F5F5"; x: parent.index % 2 ? -2.5 : 0; y: parent.index > 1 ? -26 : 0 }
            }
        }
        // lo que vio en ese cuadro, como un subtítulo, con su nota; si no sirve, por qué
        Item {
            id: dicho
            property bool hay: false
            property int nota: 0
            property string texto: ""
            property string mal: ""
            property real va: 1
            readonly property real cabe: Math.min(478, todoDicho.implicitWidth)
            z: 6; x: 5; width: parent.width - 10; height: 132; y: parent.height - height - 5
            opacity: hay ? 1 : 0; visible: opacity > 0.01
            Behavior on opacity { enabled: mi.vivo && !mi.quieta; NumberAnimation { duration: 220 } }
            NumberAnimation { id: escribe; target: dicho; property: "va"; from: 0; to: 1; duration: 720 }
            Item {
                x: (parent.width - width) / 2; width: 74 + dicho.cabe; height: 60; y: parent.height - (dicho.mal !== "" ? 81 : 74)
                AnalisisNota { nota: dicho.nota; va: dicho.va; familia: mi.familia; width: 58 }
                Text { id: todoDicho; visible: false; text: dicho.texto; font: letrero.font }
                Text {
                    id: letrero
                    readonly property int n: Math.ceil(Math.min(1, dicho.va * 1.15) * dicho.texto.length)
                    x: 74; width: dicho.cabe + 1; anchors.verticalCenter: parent.verticalCenter; anchors.verticalCenterOffset: dicho.mal !== "" ? -10 : 0
                    wrapMode: Text.WordWrap; maximumLineCount: 2; lineHeight: 1.04; textFormat: Text.StyledText
                    text: dicho.texto.slice(0, n).replace(/&/g, "&amp;").replace(/</g, "&lt;") + (n < dicho.texto.length ? "<font color=\"#00000000\">" + dicho.texto.slice(n).replace(/&/g, "&amp;").replace(/</g, "&lt;") + "</font>" : "")
                    color: "#F4F5F5"; font.family: mi.familia; font.pixelSize: 21; font.weight: Font.DemiBold
                }
                Text { x: 74; anchors.top: letrero.bottom; anchors.topMargin: 1; text: dicho.mal; visible: text !== ""; opacity: mi.seg(dicho.va, 0.7, 1)
                    color: "#F0806F"; font.family: mi.familia; font.pixelSize: 15; font.weight: Font.DemiBold }
            }
        }
        // lo que dijo de ESE cuadro (solo lo que está mal; si trae su frase, va con ella)
        Rectangle {
            readonly property string dice: mi.cual >= 0 && mi.pos < 1 && !(mi.marcas[mi.cual][4] > 0) ? mi.marcas[mi.cual][1] : ""
            property string ultimo: ""
            onDiceChanged: if (dice !== "") ultimo = dice
            z: 6; x: 30; y: parent.height - 62; height: 32; width: malo.implicitWidth + 26; radius: 16; color: "#E0140A08"; border.width: 1; border.color: mi.rojo
            opacity: dice !== "" && !dicho.visible ? 1 : 0; visible: opacity > 0.01      // (van en el mismo sitio: espera a que se quite)
            Behavior on opacity { enabled: mi.vivo; NumberAnimation { duration: 160 } }
            Text { id: malo; anchors.centerIn: parent; text: parent.ultimo; color: "#F6C9C1"; font.family: mi.familia; font.pixelSize: 16; font.weight: Font.DemiBold }
        }
    }

    // ---- la nota de cada cuadro de la toma, en su sitio de la línea: se levantan una tras otra y se encienden al pasar la cabeza
    Item {
        id: barras
        readonly property real grueso: Math.max(2.5, Math.min(12, 0.62 * width / Math.max(1, mi.notas.length)))
        x: 0; y: regla.y - 34; width: mi.fw; height: 40; visible: mi.notas.length > 0
        Repeater {
            model: mi.notas.length
            Rectangle {
                required property int index
                readonly property var q: mi.notas[index] || [0, 0]
                x: Math.max(0, Math.min(barras.width - width, q[0] * barras.width - width / 2)); width: barras.grueso
                height: Math.max(2, 4 * q[1] * mi.oc(mi.seg(mi.sube, q[0] * 0.62, q[0] * 0.62 + 0.38))); y: 40 - height
                radius: Math.min(2, width / 2); color: q[1] < 5 ? mi.rojo : q[1] >= 8 ? mi.oro : mi.claro
                opacity: mi.enVivo || q[0] <= mi.pos + 0.001 ? 1 : 0.42
            }
        }
        Rectangle {                     // el mejor, al final
            visible: mi.toca === -2; width: 7; height: 7; radius: 3.5; color: mi.mejor && mi.mejor[4] < 5 ? mi.rojo : "#F4F5F5"
            x: mi.mejor ? mi.mejor[0] * barras.width - 3.5 : 0; y: mi.mejor ? 40 - 4 * mi.mejor[4] - 11 : 0
        }
    }

    // ---- de principio a fin: dónde mira, qué dijo y qué trozo sirve
    Item {
        id: regla
        x: 0; y: visor.y + mi.fh + (mi.notas.length ? 48 : 30); width: mi.fw; height: 46
        visible: mi.mira !== null && mi.mira.dur > 0
        Rectangle { y: 8; width: parent.width; height: 6; radius: 3; color: "#24FFFFFF" }
        Rectangle { y: 8; height: 6; radius: 3; color: mi.oro; visible: mi.mira !== null && mi.mira.b > mi.mira.a && mi.mira.ver !== "mala"
            x: mi.mira ? mi.mira.a * regla.width : 0; width: mi.mira ? Math.max(0, mi.mira.b - mi.mira.a) * regla.width * mi.oc(mi.seg(mi.sale, 0.2, 0.9)) : 0 }
        Repeater {                      // en vivo: cada cuadro por el que ya pasó
            model: mi.enVivo ? mi.vistos.length : 0
            Rectangle { required property int index; width: 2; height: 12; radius: 1; y: 5; color: mi.claro; opacity: 0.55; x: (mi.vistos[index] || 0) * regla.width - 1 }
        }
        Repeater {
            model: mi.marcas.length
            Rectangle {
                id: punto
                required property int index
                readonly property var q: mi.marcas[index] || [0, "", "", ""]
                readonly property bool paso: mi.cual >= index
                width: 13; height: 13; radius: 6.5; y: 4.5; x: Math.max(0, Math.min(regla.width - 13, q[0] * regla.width - 6.5))
                color: !paso ? "#3A4548" : q[1] !== "" ? mi.rojo : "#F4F5F5"; border.width: 2; border.color: "#0A1012"
                scale: mi.cual === index && mi.pos < 1 ? 1.5 : 1
                Behavior on scale { enabled: mi.vivo; NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
                Behavior on color { enabled: mi.vivo; ColorAnimation { duration: 180 } }
            }
        }
        Rectangle {                     // la cabeza
            x: Math.max(0, Math.min(1, mi.pos)) * regla.width - 1.25; y: mi.notas.length ? -38 : -6; width: 2.5; height: 28 - y; radius: 1; color: mi.oro
            opacity: mi.enVivo || mi.pos < 1 ? 1 : 0
            Behavior on opacity { enabled: mi.vivo; NumberAnimation { duration: 300 } }
            Behavior on x { enabled: mi.enVivo && mi.vivo && !mi.quieta; NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
        }
        Text { y: 27; text: "0:00"; color: mi.gris; font.family: mi.familia; font.pixelSize: 13; font.features: { "tnum": 1 } }
        Text { y: 27; anchors.right: parent.right; text: mi.mira ? mi.mira.fin : ""; color: mi.gris; font.family: mi.familia; font.pixelSize: 13; font.features: { "tnum": 1 } }
    }

    // ---- lo que contestó
    Item {
        x: mi.fw + 44; y: 0; width: mi.width - x - 6; height: 470
        Text { id: hora; text: mi.mira ? mi.mira.hora : ""; color: "#F4F5F5"; font.family: mi.familia; font.pixelSize: 44; font.weight: Font.Bold; font.letterSpacing: -0.6; font.features: { "tnum": 1 } }

        Text { x: 1; y: 54; width: parent.width; elide: Text.ElideMiddle; text: mi.mira ? mi.mira.nombre : ""; color: mi.gris; font.family: mi.familia; font.pixelSize: 14 }

        // la frase, letra a letra (la de abajo, invisible, guarda el sitio: los renglones no brincan)
        Text {
            id: frase
            readonly property string todo: mi.mira ? mi.enVivo ? "Medio segundo a medio segundo: lo que puede ir en cámara lenta" : mi.mira.tipo === "lenta" ? "Cámara lenta" : mi.mira.frase : ""
            readonly property int n: Math.ceil(mi.letras * todo.length)
            y: 92; width: parent.width; wrapMode: Text.WordWrap; lineHeight: 1.12; textFormat: Text.StyledText
            text: todo.slice(0, n).replace(/&/g, "&amp;").replace(/</g, "&lt;") + (n < todo.length ? "<font color=\"#00000000\">" + todo.slice(n).replace(/&/g, "&amp;").replace(/</g, "&lt;") + "</font>" : "")
            color: "#F4F5F5"; font.family: mi.familia; font.pixelSize: mi.enVivo ? 24 : 29; font.weight: Font.DemiBold; maximumLineCount: 5
        }
        Repeater {                      // lo que pasa o lo que se ve, una cosa tras otra
            model: mi.mira ? mi.mira.palabras.length : 0
            Text {
                required property int index
                readonly property real g: mi.oc(mi.seg(mi.letras * 1.25 * mi.mira.palabras.length, index, index + 1))
                y: 92 + index * 46 + 14 * (1 - g); opacity: g
                text: mi.mira.palabras[index] || ""; color: index === 0 ? "#F4F5F5" : mi.claro
                font.family: mi.familia; font.pixelSize: 32 - Math.min(2, index) * 3; font.weight: Font.DemiBold
            }
        }

        // el plano, la cámara, la parte y la emoción; o cuántos cuadros miró, su nota media y cuántos de 9 y 10
        Item {
            y: mi.mira !== null && mi.mira.emo > 0 ? 268 : Math.max(268, 116 + (mi.mira !== null && mi.mira.palabras.length ? mi.mira.palabras.length * 46 : frase.implicitHeight))
            width: parent.width; visible: mi.mira !== null && mi.mira.datos.length > 0
            Row {
                spacing: 24
                Repeater {
                    model: mi.mira ? mi.mira.datos.length : 0
                    Item {
                        required property int index
                        readonly property var q: mi.mira.datos[index] || ["", ""]
                        readonly property real g: mi.oc(mi.seg(mi.sale, index * 0.12, index * 0.12 + 0.4))
                        width: Math.max(104, rotuloD.implicitWidth, valorD.implicitWidth); height: 46; opacity: g      // (el ancho, el de su palabra: «desordenada» tocaba la de al lado)
                        Text { id: rotuloD; y: 10 * (1 - parent.g); text: parent.q[0]; color: mi.gris; font.family: mi.familia; font.pixelSize: 14 }
                        Text { id: valorD; y: 19 + 10 * (1 - parent.g); text: parent.q[1]; color: "#F4F5F5"; font.family: mi.familia; font.pixelSize: 20; font.weight: Font.DemiBold }
                    }
                }
            }
            Item {
                y: 66; visible: mi.mira !== null && mi.mira.emo > 0; opacity: mi.seg(mi.sale, 0.35, 0.6)
                Text { text: "emoción"; color: mi.gris; font.family: mi.familia; font.pixelSize: 14 }
                Repeater {
                    model: 5
                    Rectangle {
                        required property int index
                        readonly property bool lleno: mi.mira !== null && index < mi.mira.emo && mi.sale > 0.42 + index * 0.09
                        x: index * 30; y: 25; width: 22; height: 22; radius: 11
                        color: lleno ? mi.oro : "transparent"; border.width: 1.5; border.color: lleno ? mi.oro : "#4A575B"
                        scale: lleno ? 1 : 0.8
                        Behavior on scale { enabled: mi.vivo && !mi.quieta; NumberAnimation { duration: 300; easing.type: Easing.OutBack } }
                    }
                }
            }
        }
        // lo que fue diciendo de cada cuadro en que se paró: al dejarlo, su frase baja aquí; al final, la del mejor
        Repeater {
            model: mi.mira !== null && !(mi.mira.emo > 0) && mi.mira.es === "" ? mi.dichos.length : 0
            Item {
                id: di
                required property int index
                readonly property var q: mi.dichos[index] || [2, "", "", "", 0, ""]
                readonly property bool gana: mi.mejor !== null && q[0] === mi.mejor[0]
                readonly property bool ya: mi.mira !== null && mi.deToma === mi.mira.id && (gana ? mi.toca === -2 : mi.pos > q[0] + 0.0008 || mi.toca === -2)
                property real sale: ya ? 1 : 0
                Behavior on sale { id: saleB; enabled: mi.vivo && !mi.quieta; NumberAnimation { duration: saleB.targetValue > 0.5 ? 560 : 1; easing.type: Easing.OutCubic } }      // (con otra toma, las de antes se van de una vez)
                x: -60 * (1 - sale); y: 332 + index * 57; width: parent.width; height: 50; opacity: sale; visible: sale > 0.01
                ArmadoMini { width: 88; height: 50; radio: 8; url: di.q[2]; gris: di.q[4] < 5 ? 0.85 : 0; borde: di.gana ? 2 : 1; colorBorde: di.gana ? mi.oro : di.q[4] < 5 ? "#A0E0523F" : "#2EFFFFFF" }
                Text { x: 100; width: 34; horizontalAlignment: Text.AlignHCenter; anchors.verticalCenter: parent.verticalCenter; text: di.q[4]
                    color: di.q[4] < 5 ? mi.rojo : di.q[4] >= 8 ? mi.oro : "#F4F5F5"; font.family: mi.familia; font.pixelSize: 25; font.weight: Font.Bold; font.features: { "tnum": 1 } }
                Text { x: 144; width: parent.width - 144 - 42; anchors.verticalCenter: parent.verticalCenter; text: di.q[5]; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight; lineHeight: 1.0
                    color: di.gana ? "#F4F5F5" : mi.claro; font.family: mi.familia; font.pixelSize: 16; font.weight: di.gana ? Font.DemiBold : Font.Normal }
                Text { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; text: di.q[3]; color: mi.gris; font.family: mi.familia; font.pixelSize: 14; font.features: { "tnum": 1 } }
            }
        }
        // si sirve
        Item {
            y: 398; width: parent.width; opacity: mi.seg(mi.sale, 0.62, 0.9); visible: mi.mira !== null && mi.mira.es !== "" && opacity > 0.01
            transform: Translate { y: 12 * (1 - mi.oc(mi.seg(mi.sale, 0.62, 1))) }
            Text { id: es; text: mi.mira ? mi.mira.es : ""; color: mi.mira && mi.mira.ver === "mala" ? mi.rojo : mi.oro; font.family: mi.familia; font.pixelSize: 34; font.weight: Font.Bold; font.features: { "tnum": 1 } }
            Text { y: 45; text: mi.mira && mi.mira.tramo ? mi.mira.tramo : ""; color: mi.claro; font.family: mi.familia; font.pixelSize: 17; font.features: { "tnum": 1 } }
        }
    }
}
