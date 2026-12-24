// (22-dic, mejora 2613; 23-dic, rehecho) EL MURAL: todos los cuadros que la IA miró del evento, uno por uno y a color. Al entrar
// salen de su hora en la tira del día y arman la pared; los que va contestando llegan volando a su sitio. Después se ordenan
// solos: por la nota que les puso (una columna por nota, hecha con los cuadros de verdad) o los de un momento entero, que se
// vienen al frente (el vals, los votos, los de nota 9 y 10). Y uno se agranda desde su sitio con lo que la IA dijo de él.
// Quién va a dónde lo dice datos_analisis._Obra (_ordena, _lupa) con interfaz/mosaico_dia.py; los mueve Mosaico.qml.
import QtQuick
import QtQuick.Effects

Item {
    id: mu
    property var pagina: null
    property var hojas: null           // las fotos (mosaico_dia.publica)
    property var viaje: null           // {id, que, datos, ms, reparte, curva, titulo, sub, rot: [[x, y, nota, cuántos, tono]], delante}
    property var cifras: null          // {k, n, malos, motivo, moms: [[clave, nombre, cuántos]]}
    property var lupa: null            // {id, url, x, y, w, hora, i, dice, bien, nota, frase}
    property var dia: null             // AnalisisDia: de ahí salen
    property bool vivo: false
    property bool quieta: false
    property string familia: "Segoe UI"
    readonly property color oro: "#E2B04F"
    readonly property color claro: "#C9D2D5"
    readonly property color gris: "#A4AEB2"
    readonly property color rojo: "#E0523F"
    readonly property int tomaDe: ultima && ultima.f > 0.4 && ultima.q ? ultima.q.i : -1
    readonly property string luz: ultima && ultima.q ? ultima.q.url : ""
    readonly property string que: viaje ? viaje.que : ""
    property var ultima: null          // la lupa que está fuera
    function mix(a, b, g) { return a + (b - a) * g }
    function seg(t, a, b) { return Math.max(0, Math.min(1, (t - a) / (b - a))) }
    function oc(g) { return 1 - Math.pow(1 - g, 3) }
    function miles(v) { var s = String(Math.round(v)); return s.length > 3 ? s.slice(0, -3) + "." + s.slice(-3) : s }
    // (la escena se crea aparte: el primer viaje de su turno puede haber llegado antes que ella. Lo del turno anterior lo quita
    // datos_analisis al darle el turno; antes se adivinaba aquí y, si tardaba en crearse, la página se quedaba vacía)
    readonly property bool corre: viaje !== null
    Component.onCompleted: { if (corre) nacen(); titula(); saca() }
    function nacen() { if (vivo && !quieta) olea.restart(); else ola = 1 }

    // ---- arriba: cuántos lleva y lo que va encontrando; en los otros órdenes, su título
    property real cuenta: cifras ? cifras.k : 0
    Behavior on cuenta { enabled: mu.vivo && !mu.quieta; NumberAnimation { duration: 1400; easing.type: Easing.OutCubic } }
    property real ola: 0               // la entrada: las cuentas suben con los cuadros
    NumberAnimation { id: olea; target: mu; property: "ola"; from: 0; to: 1; duration: 2300 }
    onCorreChanged: if (corre) nacen()
    property real pared: que === "pared" || que === "" ? 1 : 0
    Behavior on pared { enabled: mu.vivo && !mu.quieta; NumberAnimation { duration: 460; easing.type: Easing.InOutQuad } }
    Item {
        x: 15; width: 1120; height: 80
        opacity: mu.corre ? mu.seg(mu.pared, 0.5, 1) : 0; visible: opacity > 0.01
        transform: Translate { y: -14 * (1 - mu.seg(mu.pared, 0.5, 1)) }
        Text { id: van; y: 6; text: mu.miles(mu.cuenta * mu.oc(mu.ola)); color: "#F4F5F5"
            font.family: mu.familia; font.pixelSize: 46; font.weight: Font.Bold; font.features: { "tnum": 1 } }
        Text { anchors.left: van.right; anchors.leftMargin: 12; anchors.baseline: van.baseline
            text: !mu.cifras || !mu.cifras.n ? "" : mu.cifras.n > mu.cifras.k ? "de " + mu.miles(mu.cifras.n) + " cuadros revisados" : "cuadros revisados"
            color: mu.gris; font.family: mu.familia; font.pixelSize: 16; font.features: { "tnum": 1 } }
        Repeater {
            model: 8
            Item {
                id: ch
                required property int index
                readonly property var ms: mu.cifras ? mu.cifras.moms : []
                readonly property bool malo: index === 7
                readonly property var q: malo ? (mu.cifras && mu.cifras.malos ? ["malos", "no sirven", mu.cifras.malos] : null) : index < ms.length ? ms[index] : null
                property real va: q ? q[2] : 0
                Behavior on va { enabled: mu.vivo && !mu.quieta; NumberAnimation { duration: 1100; easing.type: Easing.OutCubic } }
                width: 88; height: 60; y: 8
                x: parent.width - (malo ? 82 : 82 + (ms.length - index) * 88)
                readonly property real sube: mu.oc(mu.seg(mu.ola, 0.24 + index * 0.06, 0.64 + index * 0.06))      // al entrar, una tras otra
                opacity: q && sube > 0 ? 1 : 0
                Behavior on opacity { enabled: mu.vivo; NumberAnimation { duration: 380 } }
                Behavior on x { enabled: mu.vivo && ch.q !== null; NumberAnimation { duration: 520; easing.type: Easing.InOutCubic } }
                Text { anchors.right: parent.right; text: mu.miles(ch.va * ch.sube); color: ch.malo ? mu.rojo : "#F4F5F5"
                    font.family: mu.familia; font.pixelSize: 25; font.weight: Font.DemiBold; font.features: { "tnum": 1 } }
                Text { anchors.right: parent.right; y: 33; text: ch.q ? ch.q[1] : ""; color: mu.gris; font.family: mu.familia; font.pixelSize: 14 }
            }
        }
    }
    // el título del orden: dos que se relevan (uno sube y se va; el otro entra desde abajo)
    component Titulo: Item {
        id: ti
        property bool mio: false
        property string grande: ""
        property string chico: ""
        property real v: mio ? 1 : 0
        Behavior on v { id: tiB; enabled: mu.vivo && !mu.quieta; SequentialAnimation { PauseAnimation { duration: tiB.targetValue > 0.5 ? 240 : 0 } NumberAnimation { duration: tiB.targetValue > 0.5 ? 620 : 220; easing.type: Easing.OutCubic } } }
        x: 15; y: 6 + (mio ? 22 : -16) * (1 - v); width: 1120; height: 74
        opacity: v; visible: v > 0.01
        Text { id: gr; text: ti.grande; color: "#F4F5F5"; font.family: mu.familia; font.pixelSize: 46; font.weight: Font.Bold; font.letterSpacing: -0.6 }
        Text { anchors.left: gr.right; anchors.leftMargin: 18; anchors.baseline: gr.baseline; text: ti.chico; color: mu.claro
            font.family: mu.familia; font.pixelSize: 19; font.features: { "tnum": 1 } }
    }
    property int turnoT: 0
    onViajeChanged: titula()
    function titula() {
        if (!viaje || !tituloA || !tituloB) return
        if (viaje.titulo !== "") {
            var t = turnoT % 2 ? tituloB : tituloA, va = turnoT % 2 ? tituloA : tituloB
            if (va.mio && va.grande === viaje.titulo) { va.chico = viaje.sub; return }
            va.mio = false; t.grande = viaje.titulo; t.chico = viaje.sub; t.mio = true; turnoT += 1
        } else { tituloA.mio = false; tituloB.mio = false }
    }
    Titulo { id: tituloA }
    Titulo { id: tituloB }

    // ---- los cuadros
    property real deriva: 0            // la cámara se pasea despacio delante de la pared
    NumberAnimation { target: mu; property: "deriva"; from: -1; to: 1; duration: 24000; easing.type: Easing.InOutSine
        running: mu.vivo && !mu.quieta && mu.corre && !(mu.pagina && mu.pagina.liviano) }
    Mosaico {
        id: mosaico
        width: mu.width; height: 640
        hojas: mu.hojas; viaje: mu.viaje; cinta: mu.dia
        vivo: mu.vivo && !mu.quieta
        gira: mu.deriva * 0.8
        opacity: 1 - 0.5 * Math.max(lupaA.f, lupaB.f)
    }
    // dónde se ve un punto de la pared, ya curva (lo mismo que mosaico.vert)
    function curvo(x, y) {
        var u = (x - mosaico.mx) / mosaico.mw + mosaico.gira * 0.30 * mosaico.curva, z = 1 + mosaico.curva * 0.22 * (u * u - 0.45)
        return Qt.point(mosaico.mx + (x - mosaico.mx) * z, mosaico.my + (y - mosaico.my) * z)
    }
    // ---- por nota: su número debajo de cada columna y cuántos hay encima
    readonly property var rot: viaje && viaje.rot ? viaje.rot : []
    property var rotV: []              // (al irse, los de antes se apagan en su sitio)
    onRotChanged: if (rot.length) rotV = rot
    property real rotF: que === "notas" && corre ? 1 : 0
    Behavior on rotF { id: rotB; enabled: mu.vivo && !mu.quieta; NumberAnimation { duration: rotB.targetValue > 0.5 ? 2100 : 200 } }      // (a dónde va lo dice targetValue)
    Repeater {
        model: mu.rotV.length
        Item {
            id: ro
            required property int index
            readonly property var q: mu.rotV[index] || [0, 0, "", 0, ""]
            readonly property real v: mu.que === "notas" ? mu.oc(mu.seg(mu.rotF, 0.56 + 0.26 * index / mu.rotV.length, 0.74 + 0.26 * index / mu.rotV.length)) : mu.rotF
            readonly property color tono: q[4] === "oro" ? mu.oro : q[4] === "rojo" ? mu.rojo : "#F4F5F5"
            opacity: v; visible: v > 0.01
            Text { x: ro.q[0] - width / 2; y: 461 + 8 * (1 - ro.v); text: ro.q[2]; color: ro.tono; font.family: mu.familia; font.pixelSize: 25; font.weight: Font.Bold; font.features: { "tnum": 1 } }
            Text { x: ro.q[0] - width / 2; y: ro.q[1] - 25 + 10 * (1 - ro.v); text: ro.q[3]; color: mu.claro; font.family: mu.familia; font.pixelSize: 16; font.weight: Font.DemiBold; font.features: { "tnum": 1 }
                Behavior on y { enabled: mu.vivo && ro.v === 1; NumberAnimation { duration: 700; easing.type: Easing.OutCubic } } }
        }
    }

    // ---- la lupa: dos tarjetas que se turnan (una vuelve a su sitio mientras sale la otra)
    component Lupa: Item {
        id: lu
        property var q: null
        property real f: 0             // 0 en su sitio · 1 grande
        property real dice: 0
        readonly property bool dicho: q !== null && (q.nota || 0) > 0       // trae su nota y su frase
        readonly property real gw: 520
        readonly property real gh: dicho ? 382 : 336
        readonly property point p0: q ? mu.curvo(q.x, q.y) : Qt.point(0, 0)
        width: gw; height: gh
        scale: mu.mix(q ? q.w / gw : 0.05, 1, f)
        x: mu.mix(p0.x, Math.max(gw / 2 + 24, Math.min(mu.width - gw / 2 - 24, p0.x)), f) - gw / 2
        y: mu.mix(p0.y, 296, f) - gh / 2 - 46 * Math.sin(Math.PI * f)
        rotation: (q && q.x > 575 ? 1 : -1) * 3.2 * Math.sin(Math.PI * f)
        opacity: Math.min(1, f * 5)
        visible: f > 0.001
        function poner(n) { q = n; if (foto.razonA > 0) sale.restart() }
        function fuera() { if (f > 0) { sale.stop(); vuelve.restart() } }
        RectangularShadow { y: 16 * lu.f; width: parent.width; height: parent.height; radius: 16; blur: 60; spread: 2; color: "#D8000000" }
        Rectangle { anchors.fill: parent; radius: 16; color: "#0D1416"; border.width: 1; border.color: lu.q && lu.q.bien ? "#8CE2B04F" : "#8CE0523F" }
        ArmadoMini {
            id: foto
            x: 6; y: 6; width: lu.gw - 12; height: 286; radio: 11; borde: 0; pide: 0
            url: lu.q ? lu.q.url : ""
            onRazonAChanged: if (razonA > 0 && lu.q && lu.f === 0) sale.restart()
        }
        AnalisisNota { x: 18; y: 304; width: 64; visible: lu.dicho; nota: lu.dicho ? lu.q.nota : 0; va: lu.dice; familia: mu.familia }
        Text {                         // lo que vio, letra a letra (lo que falta, invisible, guarda el sitio)
            readonly property string todo: lu.dicho ? lu.q.frase : ""
            readonly property int n: Math.ceil(Math.min(1, lu.dice * 1.15) * todo.length)
            x: 100; y: 299; width: lu.gw - 118; height: 50; verticalAlignment: Text.AlignVCenter; visible: lu.dicho
            wrapMode: Text.WordWrap; maximumLineCount: 2; textFormat: Text.StyledText; lineHeight: 1.02
            text: todo.slice(0, n).replace(/&/g, "&amp;").replace(/</g, "&lt;") + (n < todo.length ? "<font color=\"#00000000\">" + todo.slice(n).replace(/&/g, "&amp;").replace(/</g, "&lt;") + "</font>" : "")
            color: "#F4F5F5"; font.family: mu.familia; font.pixelSize: 19; font.weight: Font.DemiBold
        }
        Text { x: lu.dicho ? 100 : 18; y: lu.dicho ? 351 : 300; text: lu.q ? lu.q.hora : ""; color: lu.dicho ? mu.gris : mu.claro; font.family: mu.familia; font.pixelSize: lu.dicho ? 15 : 18; font.weight: Font.DemiBold; font.features: { "tnum": 1 } }
        Text {
            readonly property string todo: lu.q ? lu.q.dice || (lu.dicho ? "" : "sirve") : ""
            anchors.right: parent.right; anchors.rightMargin: 18; y: lu.dicho ? 350 : 298
            text: todo.slice(0, Math.ceil(lu.dice * todo.length))
            color: lu.q && lu.q.bien ? mu.oro : mu.rojo; font.family: mu.familia; font.pixelSize: lu.dicho ? 16 : 20; font.weight: Font.DemiBold
        }
        SequentialAnimation {
            id: sale
            PropertyAction { target: lu; property: "dice"; value: 0 }
            NumberAnimation { target: lu; property: "f"; from: 0; to: 1; duration: 620; easing.type: Easing.OutCubic }
            NumberAnimation { target: lu; property: "dice"; to: 1; duration: lu.dicho ? 720 : 420 }
        }
        NumberAnimation { id: vuelve; target: lu; property: "f"; to: 0; duration: 480; easing.type: Easing.InCubic }
    }
    Lupa { id: lupaA }
    Lupa { id: lupaB }
    property int turno: 0
    property int vista: -1
    onLupaChanged: saca()
    function saca() {
        if (!lupa || !vivo || lupa.id === vista) return
        vista = lupa.id
        var va = turno % 2 ? lupaB : lupaA, viene = turno % 2 ? lupaA : lupaB
        va.fuera(); viene.z = 5; va.z = 4
        viene.poner(lupa); ultima = viene; turno += 1
        guarda.restart()
    }
    // si no llega otra, vuelve sola; y sin lupa delante cuando el mosaico cambia de orden
    Timer { id: guarda; interval: mu.lupa && mu.lupa.nota ? 3500 : 2900; onTriggered: { lupaA.fuera(); lupaB.fuera() } }
    onQueChanged: if (que !== "pared") { lupaA.fuera(); lupaB.fuera() }
}
