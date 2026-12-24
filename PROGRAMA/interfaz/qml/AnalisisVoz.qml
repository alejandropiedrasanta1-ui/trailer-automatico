// (23-dic, mejora 2822; la persona: «que sea más sincronizado con datos reales») LO QUE DICEN: mientras Whisper escucha las
// voces, a la izquierda la toma que tiene AHORA en el oído, con su onda de verdad (en oro, donde alguien habla); a la
// derecha lo que acaba de escribir, palabra por palabra y con las pausas de quien habla, y qué es: los votos, el brindis,
// palabras de fe. La frase de antes baja a la lista. Abajo, en el día, las tomas donde alguien habla. Lo que no se dijo, no
// sale. Hasta la primera frase (Whisper tarda más de un minuto en arrancar), las cuatro tomas donde más se habla, que ya
// contestó el oído. Los datos: datos_analisis._Obra (_voz, _voz_antes, _a_voz, _texto_voz).
import QtQuick
import QtQuick.Effects

Item {
    id: vz
    property var pagina: null
    property var dia: null             // AnalisisDia: cada toma sale de su hora y vuelve a ella
    property var oye: null             // {id, nombre, que, hora, i, dur, habla, foto, img}: la que se escucha ahora
    property var previa: null          // {seg, n, marcas, f: [[toma, foto, hora, qué, habla, dura, 0-1]]}: dónde se oye hablar
    property var dice: null            // {id, nombre, hora, i, tipo, color, seg, ms, foto, pal: [[palabra, 0-1]]}: lo último que se escribió
    property var cuentas: null         // {k, n, pal, de: [[qué, color, tomas]], marcas}
    property bool vivo: false
    property bool quieta: false
    property string familia: "Segoe UI"
    readonly property color oro: "#E2B04F"
    readonly property color claro: "#C9D2D5"
    readonly property color gris: "#A4AEB2"
    readonly property bool anima: vivo && !quieta
    readonly property int tomaDe: oye ? oye.i : dice ? dice.i : -1
    readonly property var marcas: cuentas && cuentas.marcas && cuentas.marcas.length ? cuentas.marcas : previa && va === null ? previa.marcas : []
    readonly property string luz: oye && oye.foto ? oye.foto : dice ? dice.foto : ""
    readonly property real fw: 500
    readonly property real fh: 281
    function seg(t, a, b) { return Math.max(0, Math.min(1, (t - a) / (b - a))) }
    function oc(g) { return 1 - Math.pow(1 - g, 3) }
    function miles(v) { var s = String(Math.round(v)); return s.length > 3 ? s.slice(0, -3) + "." + s.slice(-3) : s }

    // ================================================================ la toma que se escucha
    onOyeChanged: ponOye()
    Component.onCompleted: { ponOye(); ponDice() }
    function ponOye() {
        if (!oye) return
        if (oye.foto) visor.muestra(oye.foto, oye.i, oye.i); else visor.sinFoto(oye.i, oye.i)
        if (anima) { onda.f = 0; ondea.restart() } else onda.f = 1
    }
    AnalisisFoto {
        id: visor
        y: 8; z: nace < 1 ? 20 : 0; width: vz.fw; height: vz.fh; radio: 16
        cinta: vz.dia; vivo: vz.anima; velo: queOye.lineCount > 1 ? 0.46 : 0.36
        Text { id: cuandoOye; z: 4; x: 20; anchors.verticalCenter: parent.bottom; anchors.verticalCenterOffset: -40; text: vz.oye ? vz.oye.hora : ""; color: "#F4F5F5"
            font.family: vz.familia; font.pixelSize: /^\d/.test(text) ? 34 : 24; font.weight: Font.Bold; font.features: { "tnum": 1 } }
        // (23-dic) lo que se ve, en dos renglones si hace falta: salía «…a los novios en la …»
        Text { z: 4; anchors.left: cuandoOye.right; anchors.leftMargin: 14; y: parent.height - (queOye.lineCount > 1 ? 70 : 59); width: vz.fw - x - 20; elide: Text.ElideRight
            text: vz.oye ? vz.oye.nombre : ""; color: vz.claro; font.family: vz.familia; font.pixelSize: 14 }
        Text { id: queOye; z: 4; anchors.left: cuandoOye.right; anchors.leftMargin: 14; y: parent.height - (lineCount > 1 ? 51 : 40); width: vz.fw - x - 20
            wrapMode: Text.WordWrap; maximumLineCount: 2; lineHeight: 0.92; elide: Text.ElideRight
            text: vz.oye ? vz.oye.que : ""; color: "#F4F5F5"; font.family: vz.familia; font.pixelSize: 16; font.weight: Font.DemiBold }
    }
    // ---- cómo suena: su volumen medido; en oro, donde alguien habla
    Item {
        id: onda
        property real f: 1
        NumberAnimation { id: ondea; target: onda; property: "f"; from: 0; to: 1; duration: 760; easing.type: Easing.OutCubic }
        y: visor.y + vz.fh + 20; width: vz.fw; height: 92
        Image { id: dibujo; visible: false; source: vz.oye ? vz.oye.img : ""; asynchronous: true; mipmap: true }
        ShaderEffect {
            width: vz.fw; height: 82; blending: true; visible: dibujo.status === Image.Ready
            readonly property var hoja: dibujo
            readonly property real pos: onda.f * 1.02
            readonly property real corte: 1
            readonly property real apagada: 0
            readonly property real salta: onda.f < 1 ? 1 : 0
            fragmentShader: "analisis_onda.frag.qsb"
        }
        Text { y: 92; text: !vz.oye || vz.oye.habla < 0 ? "" : vz.oye.habla === 0 ? "nadie habla" : "hablan " + (vz.oye.habla < 60 ? vz.oye.habla + " s" : Math.floor(vz.oye.habla / 60) + ":" + ("0" + vz.oye.habla % 60).slice(-2))
            color: "#F4F5F5"; font.family: vz.familia; font.pixelSize: 16; font.weight: Font.DemiBold; font.features: { "tnum": 1 } }
        Text { anchors.right: parent.right; y: 92; text: vz.oye && vz.oye.dur ? "de " + vz.oye.dur : ""; color: vz.gris; font.family: vz.familia; font.pixelSize: 16; font.features: { "tnum": 1 } }
    }

    // ================================================================ lo que se dijo
    readonly property real rx: fw + 52
    readonly property real rw: width - rx - 8
    property real f: 1                 // las palabras, de la primera a la última
    property var pal: []
    property var va: null              // la que se lee (una copia: al llegar otra, esta baja a la lista)
    NumberAnimation { id: lee; target: vz; property: "f"; from: 0; to: 1; duration: vz.va ? vz.va.ms + 380 : 1000 }
    ListModel { id: viejas }
    onDiceChanged: ponDice()
    function ponDice() {
        if (!dice || va && va.id === dice.id) return
        if (va) {
            viejas.insert(0, { hora: va.hora, tipo: va.tipo, tono: String(va.color), texto: va.pal.map(function (p) { return p[0] }).join(" ") })
            if (viejas.count > 3) viejas.remove(3)
        }
        lee.stop(); va = dice; pal = dice.pal
        if (anima) { f = 0; lee.restart() } else f = 1
    }
    Item {
        x: vz.rx; y: 8; width: vz.rw; height: 470
        Text { id: tipo; visible: vz.va !== null; text: vz.va ? vz.va.tipo : ""; color: vz.va ? vz.va.color : vz.oro; font.family: vz.familia; font.pixelSize: 26; font.weight: Font.Bold
            opacity: vz.oc(vz.seg(vz.f, 0, 0.12)) }
        Text { anchors.left: tipo.right; anchors.leftMargin: 14; anchors.baseline: tipo.baseline; visible: vz.va !== null
            text: vz.va ? (vz.va.seg > 0 ? vz.va.seg + " s seguidos  ·  " : "") + vz.va.hora : ""; color: vz.gris; font.family: vz.familia; font.pixelSize: 16; font.features: { "tnum": 1 } }
        Text { visible: vz.va === null && vz.previa === null; width: parent.width; wrapMode: Text.WordWrap; text: "Escribo lo que se dice en cada video"; color: "#F4F5F5"
            font.family: vz.familia; font.pixelSize: 32; font.weight: Font.DemiBold }
        // ---- mientras no hay frase: donde más se habla
        Item {
            id: antes
            width: parent.width; height: 390
            property real sale: 0
            property int hoja: 0       // van pasando de cuatro en cuatro, de donde más se habla a donde menos
            readonly property int hojas: vz.previa ? Math.max(1, Math.ceil(vz.previa.f.length / 4)) : 1
            NumberAnimation { id: asomaAntes; target: antes; property: "sale"; from: 0; to: 1; duration: 1500 }
            Timer { interval: 7000; repeat: true; running: antes.hay && vz.anima && antes.hojas > 1; onTriggered: antes.hoja = (antes.hoja + 1) % antes.hojas }
            readonly property bool hay: vz.previa !== null && vz.va === null
            onHayChanged: if (hay) { if (vz.anima) asomaAntes.restart(); else sale = 1 }
            Component.onCompleted: if (hay) { if (vz.quieta) sale = 1; else asomaAntes.restart() }
            opacity: hay ? 1 : 0; visible: opacity > 0.01
            Behavior on opacity { enabled: vz.anima; NumberAnimation { duration: 360 } }
            Text { id: donde; y: -4; text: "Donde más hablan"; color: "#F4F5F5"; font.family: vz.familia; font.pixelSize: 27; font.weight: Font.Bold; opacity: vz.seg(antes.sale, 0, 0.2) }
            Text { anchors.right: parent.right; anchors.baseline: donde.baseline; opacity: vz.seg(antes.sale, 0, 0.3)
                text: !vz.previa ? "" : "en todo el día, " + (vz.previa.seg < 90 ? vz.previa.seg + " s" : Math.round(vz.previa.seg / 60) + " min") + " de voz en " + vz.previa.n + " tomas"
                color: vz.gris; font.family: vz.familia; font.pixelSize: 16; font.features: { "tnum": 1 } }
            Repeater {
                model: vz.previa ? Math.min(4, vz.previa.f.length) : 0
                Item {
                    id: fila
                    required property int index
                    // cambia una por una, de arriba a abajo: la lista nunca se queda vacía
                    property int mia: 0
                    property real pon: 1
                    Connections { target: antes; function onHojaChanged() { if (vz.anima) cambia.restart(); else fila.mia = antes.hoja } }
                    SequentialAnimation {
                        id: cambia
                        PauseAnimation { duration: 150 * fila.index }
                        NumberAnimation { target: fila; property: "pon"; to: 0; duration: 190; easing.type: Easing.InCubic }
                        ScriptAction { script: fila.mia = antes.hoja }
                        NumberAnimation { target: fila; property: "pon"; to: 1; duration: 420; easing.type: Easing.OutCubic }
                    }
                    readonly property var q: vz.previa.f[mia * 4 + index] || [-1, "", "", "", "", "", 0]
                    readonly property real g: vz.oc(vz.seg(antes.sale, 0.2 + 0.12 * index, 0.56 + 0.12 * index))
                    readonly property bool ahora: vz.oye !== null && vz.oye.i === q[0]      // la que tiene en el oído
                    y: 52 + index * 86 + 18 * (1 - g) + 9 * (1 - pon); width: antes.width; height: 72; opacity: g * pon; visible: q[1] !== "" || q[0] >= 0
                    ArmadoMini { width: 128; height: 72; radio: 10; url: fila.q[1]; borde: fila.ahora ? 2 : 1; colorBorde: fila.ahora ? vz.oro : "#2EFFFFFF" }
                    Text { id: cuando; x: 146; y: -3; text: fila.q[2]; color: "#F4F5F5"; font.family: vz.familia; font.pixelSize: 21; font.weight: Font.Bold; font.features: { "tnum": 1 } }
                    Text { id: total; anchors.right: parent.right; anchors.baseline: cuando.baseline; text: "de " + fila.q[5]; color: vz.gris; font.family: vz.familia; font.pixelSize: 15; font.features: { "tnum": 1 } }
                    Text { anchors.right: total.left; anchors.rightMargin: 6; anchors.baseline: cuando.baseline; text: fila.q[4]; color: vz.oro; font.family: vz.familia; font.pixelSize: 21; font.weight: Font.Bold; font.features: { "tnum": 1 } }
                    Text { x: 146; y: lineCount > 1 ? 22 : 29; width: parent.width - 146; wrapMode: Text.WordWrap; maximumLineCount: 2; lineHeight: 0.92; elide: Text.ElideRight; text: fila.q[3]; color: vz.claro; font.family: vz.familia; font.pixelSize: 15 }
                    Rectangle { x: 146; y: 62; width: parent.width - 146; height: 5; radius: 2.5; color: "#26FFFFFF"
                        Rectangle { width: parent.width * fila.q[6] * fila.pon * vz.oc(vz.seg(antes.sale, 0.3 + 0.13 * fila.index, 0.6 + 0.13 * fila.index)); height: 5; radius: 2.5; color: vz.oro } }
                }
            }
        }
        // la frase: se acomoda una vez al llegar; después cada palabra solo se enciende, a su segundo
        Flow {
            id: flujo
            y: 46; width: parent.width; spacing: 8
            Repeater {
                model: vz.pal.length
                Text {
                    required property int index
                    readonly property var q: vz.pal[index] || ["", 0]
                    readonly property real g: vz.oc(vz.seg(vz.f, 0.9 * q[1], 0.9 * q[1] + 0.1))
                    text: q[0]; opacity: 0.1 + 0.9 * g; color: "#F4F5F5"; height: 32
                    font.family: vz.familia; font.pixelSize: 29; font.weight: Font.DemiBold
                }
            }
        }
        // ---- las de antes
        Item {
            id: lista
            y: 260; width: parent.width
            Repeater {
                model: viejas
                Item {
                    id: vieja
                    required property int index
                    required property string hora
                    required property string tono
                    required property string texto
                    property real sale: vz.quieta ? 1 : 0
                    Component.onCompleted: sale = 1
                    Behavior on sale { enabled: vz.anima; NumberAnimation { duration: 460; easing.type: Easing.OutCubic } }
                    width: lista.width; height: 40; y: index * 48 - 26 * (1 - sale); opacity: sale * (1 - 0.27 * index)
                    Behavior on y { enabled: vz.anima && vieja.sale === 1; NumberAnimation { duration: 460; easing.type: Easing.OutCubic } }
                    Rectangle { width: 3; height: 38; radius: 1.5; color: vieja.tono }
                    Text { x: 14; y: 1; width: 72; elide: Text.ElideRight; text: vieja.hora; color: vz.gris; font.family: vz.familia; font.pixelSize: 14; font.features: { "tnum": 1 } }
                    Text { x: 94; width: parent.width - 94; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight; text: vieja.texto; color: vz.claro
                        font.family: vz.familia; font.pixelSize: 15; lineHeight: 1.02 }
                }
            }
        }
        // ---- cuánto lleva
        Row {
            y: 414; spacing: 30
            Cifra { valor: vz.cuentas ? vz.cuentas.k : 0; que: vz.cuentas ? "de " + vz.cuentas.n + " tomas" : ""; visible: vz.cuentas !== null }
            Cifra { valor: vz.cuentas ? vz.cuentas.pal : 0; que: "palabras"; visible: vz.cuentas !== null && vz.cuentas.pal > 0 }
            Repeater {
                model: vz.cuentas ? Math.min(4, vz.cuentas.de.length) : 0
                Cifra { required property int index; readonly property var q: vz.cuentas && vz.cuentas.de[index] ? vz.cuentas.de[index] : ["", "#FFFFFF", 0]
                    valor: q[2]; que: q[0]; tono: q[1] }
            }
        }
    }
    component Cifra: Item {
        id: ci
        property real valor: 0
        property string que: ""
        property color tono: "#F4F5F5"
        Behavior on valor { enabled: vz.anima; NumberAnimation { duration: 700; easing.type: Easing.OutCubic } }
        width: Math.max(numero.implicitWidth, letrero.implicitWidth); height: 58
        Text { id: numero; text: vz.miles(ci.valor); color: ci.tono; font.family: vz.familia; font.pixelSize: 32; font.weight: Font.Bold; font.features: { "tnum": 1 } }
        Text { id: letrero; y: 40; text: ci.que; color: vz.gris; font.family: vz.familia; font.pixelSize: 14 }
    }
}
