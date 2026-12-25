// (22-dic, mejora 2612) QUIÉN ES QUIÉN: cada cara que la IA reconoce sale de su toma (abajo, en el día) y sube a la nube;
// cuando ya sabe quién es quién, cada una vuela con su persona: al centro la festejada (o los novios) con el aro de en
// cuántas tomas sale, y alrededor quienes más salen. El retrato pasa por sus caras de verdad, una por toma, y su sitio se
// enciende en el día. Los recortes: analisis/caras.py → datos_analisis._Obra._caras.
// (24-dic, la persona: «menos texto es mejor, en vez de texto motion graphics») Sin «en 13» ni «en 24 de 50 tomas»: cuánto sale cada
// uno lo dicen su tamaño y su aro; quien celebra lleva su tiara (o los dos, sus anillos). Solo queda un número: cuántas personas hay.
import QtQuick
import QtQuick.Effects

Item {
    id: cr
    property var pagina: null
    property var caras: null           // {n, c: [[url, toma]]}
    property var personas: null        // {id, n, t, corona, pista, protas, p: [[tomas, [k…]]], ella: [[k, toma, hora]], marcas}
    property var dia: null             // AnalisisDia: de ahí salen
    property bool vivo: false
    property bool quieta: false
    property string familia: "Segoe UI"
    readonly property var lista: caras && caras.c ? caras.c : []
    // (la hilera solo CRECE: un Repeater con un número por modelo rehace todas las caras cada vez que llega una)
    ListModel { id: hilera }
    onListaChanged: crece()
    // y de pocas en pocas: al juntarse llegan 60 más, y al volver a salir la escena, las 190 (MEDIDO: 36 ms en un solo cuadro)
    function crece() {
        if (lista.length < hilera.count) hilera.clear()
        for (var n = 0; n < 12 && hilera.count < lista.length; n++) hilera.append({ "k": hilera.count })
        if (hilera.count < lista.length) masCaras.restart()
    }
    Timer { id: masCaras; interval: 16; onTriggered: cr.crece() }
    readonly property var gente: personas && personas.p ? personas.p : []
    readonly property var ella: personas && personas.ella ? personas.ella : []
    readonly property int protas: personas ? personas.protas : 1
    readonly property bool dos: protas > 1 && gente.length > 1
    readonly property string corona: personas && personas.corona ? personas.corona : ""
    readonly property int otros: Math.max(0, Math.min(12, gente.length - protas))
    readonly property int masSale: { var m = 1; for (var j = protas; j < gente.length; j++) m = Math.max(m, gente[j][0]); return m }
    // sus caras y, si son dos, las de él: las dos de la misma toma, en el mismo puesto de la lista
    readonly property var el: dos ? gente[1][1] : []
    readonly property color oro: "#E2B04F"
    readonly property real cx: width / 2
    readonly property real cy: 258
    readonly property real lado: dos ? 200 : 238
    property real f: 0                 // 0 la nube · 1 cada una con los suyos
    property int vuelta: 0             // las veces que ya salió esta escena: cada vez empieza por otra de sus caras
    property int cual: vuelta * 5      // el retrato: cuál de sus caras
    readonly property int tomaDe: f > 0.9 && ella.length ? ella[cual % ella.length][1] : -1
    readonly property var marcas: f > 0.5 && personas ? personas.marcas : []
    function seg(t, a, b) { return Math.max(0, Math.min(1, (t - a) / (b - a))) }
    function mix(a, b, g) { return a + (b - a) * g }
    function io(g) { return g < 0.5 ? 4 * g * g * g : 1 - Math.pow(-2 * g + 2, 3) / 2 }
    function oc(g) { return 1 - Math.pow(1 - g, 3) }
    function ob(g) { var u = g - 1; return 1 + 2.7 * u * u * u + 1.7 * u * u }
    function junta() { if (!gente.length) return; if (vivo && !quieta) agrupa.restart(); else f = 1 }
    onGenteChanged: if (gente.length && f < 1 && !agrupa.running) junta()      // (en onPersonasChanged «gente» aún es la de antes: no se juntaban)
    onVivoChanged: if (vivo && f < 1) junta()
    Component.onCompleted: { crece(); if (gente.length) espera.start() }
    Timer { id: espera; interval: 900; onTriggered: cr.junta() }          // vuelve a salir: primero la nube, un momento
    NumberAnimation { id: agrupa; target: cr; property: "f"; to: 1; duration: 2300 }
    Timer { interval: 1500; repeat: true; running: cr.vivo && !cr.quieta && cr.f >= 1 && cr.ella.length > 1; onTriggered: cr.cual = (cr.cual + 1) % cr.ella.length }

    // ---- dónde va cada una: la nube (espiral de girasol) y su persona
    function nube(k) {
        var a = k * 2.39996, r = 27.5 * Math.sqrt(k + 0.6)
        return Qt.point(cx + r * Math.cos(a) * 1.72, cy - 6 + r * Math.sin(a) * 0.66)
    }
    // los puestos de quienes más salen: dos columnas a cada lado; el tamaño, según en cuántas tomas salen
    function puesto(j) {
        var lado = j % 2 ? 1 : -1, n = Math.floor(j / 2), col = Math.floor(n / 3), fila = [1, 0, 2][n % 3]
        return Qt.point(cx + lado * (dos ? 366 + col * 138 : 322 + col * 152), cy + (fila - 1) * 166)
    }
    function tam(j) { return (dos ? 56 : 60) + (dos ? 48 : 58) * Math.sqrt((gente[j + protas] ? gente[j + protas][0] : 0) / masSale) }
    // los novios: cada uno con sus caras por su lado de afuera, media vuelta de arriba a abajo (una corona entera se metía
    // detrás de los dos retratos). lado: -1 ella, a la izquierda · 1 él
    readonly property real aparte: 110
    function media(i, n, lado) {
        var r = 134, arco = Math.PI * r, s = (i + 0.5) / n * (2 * aparte + arco)
        if (s < aparte) return Qt.point(cx + lado * s, cy - r)
        if (s > aparte + arco) return Qt.point(cx + lado * (2 * aparte + arco - s), cy + r)
        var a = (s - aparte) / r - Math.PI / 2
        return Qt.point(cx + lado * (aparte + r * Math.cos(a)), cy + r * Math.sin(a))
    }
    // k -> [x, y, diámetro, visible, encima]
    readonly property var sitios: {
        var d = {}, i, j, n = ella.length, hueco = corona !== "" ? 0.52 : 0      // (arriba, el sitio de la tiara)
        for (i = 0; dos && i < n; i++) { var u = media(i, n, -1); d[ella[i][0]] = [u.x, u.y, 48, 1, 3] }
        for (i = 0; i < el.length; i++) { var w = media(i, el.length, 1); d[el[i]] = [w.x, w.y, 48, 1, 3] }
        for (i = 0; !dos && i < n; i++) {               // las suyas, en su corona
            var a = -Math.PI / 2 + (corona !== "" ? hueco + (2 * Math.PI - 2 * hueco) * (n > 1 ? i / (n - 1) : 0.5) : 2 * Math.PI * i / n)
            d[ella[i][0]] = [cx + 172 * Math.cos(a), cy + 172 * Math.sin(a), 48, 1, 3]
        }
        for (j = protas; j < gente.length && j - protas < 12; j++) {
            var ks = gente[j][1], p = puesto(j - protas), t = tam(j - protas)
            for (i = 0; i < ks.length; i++)              // la primera, el retrato; las otras, asomadas a su lado
                d[ks[i]] = i === 0 ? [p.x, p.y, t, 1, 4]
                                   : [p.x + (t / 2 + 14) * Math.cos(-1.05 + 0.56 * (i - 1)), p.y + (t / 2 + 14) * Math.sin(-1.05 + 0.56 * (i - 1)), 28, i < 4 ? 1 : 0, 5]
        }
        return d
    }

    // ---- las caras
    Repeater {
        model: hilera
        Image {
            id: cara
            required property int index
            readonly property var q: cr.lista[index] || ["", -1]
            readonly property point en: cr.nube(index)
            readonly property var va: cr.sitios[index]
            readonly property real g: cr.io(cr.seg(cr.f, 0.10 + 0.42 * ((index * 7) % 23) / 23, 0.58 + 0.42 * ((index * 7) % 23) / 23))
            property real sale: 0
            readonly property point casa: cr.dia && q[1] >= 0 ? cr.dia.mapToItem(cr, cr.dia.centro(q[1]).x, cr.dia.centro(q[1]).y) : Qt.point(cr.cx, 580)
            readonly property bool elegida: cr.f >= 1 && cr.ella.length > 0 && (cr.ella[cr.cual % cr.ella.length][0] === index || cr.el.length > 0 && cr.el[cr.cual % cr.el.length] === index)
            // llega otra a su sitio (la nube ya estaba llena): esta se apaga donde está y la nueva viene de su toma
            property string puesta: ""
            property real seVa: 0
            readonly property string quiere: q[0]
            onQuiereChanged: if (puesta === "" || quiere === "" || !cr.vivo || cr.quieta || cr.f > 0.02) puesta = quiere; else cambia.restart()
            SequentialAnimation {
                id: cambia
                NumberAnimation { target: cara; property: "seVa"; from: 0; to: 1; duration: 300; easing.type: Easing.InCubic }
                ScriptAction { script: { cara.sale = 0; cara.seVa = 0; cara.puesta = cara.quiere } }
            }
            // de su toma a la nube, y de la nube a su persona (las demás, hacia fuera y se apagan)
            readonly property real nx: cr.mix(casa.x, en.x, cr.oc(sale))
            readonly property real ny: cr.mix(casa.y, en.y, cr.oc(sale))
            readonly property real d: va ? cr.mix(62, va[2], g) : cr.mix(62, 26, g)
            width: d; height: d
            x: cr.mix(nx, va ? va[0] : cr.cx + (en.x - cr.cx) * 1.35, g) - d / 2
            y: cr.mix(ny, va ? va[1] : cr.cy + (en.y - cr.cy) * 1.45, g) - d / 2
            z: va ? va[4] : 0
            scale: (0.35 + 0.65 * cr.oc(sale)) * (elegida ? 1.28 : 1) * (1 - 0.5 * seVa)
            Behavior on scale { enabled: cr.vivo && cr.f >= 1; NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
            opacity: cr.seg(sale, 0, 0.3) * (1 - seVa) * (va ? cr.mix(1, va[3], g) : 1 - g)
            visible: opacity > 0.01
            source: puesta; mipmap: true      // (de memoria, image://analisis: nunca «asynchronous»)
            onStatusChanged: if (status === Image.Ready && sale === 0) { if (cr.vivo && !cr.quieta && cr.f < 0.2) entra.start(); else sale = 1 }
            SequentialAnimation {
                id: entra
                PauseAnimation { duration: (cara.index % 9) * 55 }
                NumberAnimation { target: cara; property: "sale"; to: 1; duration: 760 }
            }
        }
    }
    // ---- en cuántas tomas sale cada uno de los demás: su aro, que se cierra al llegar
    ListModel { id: aros }                 // (de uno en uno, mientras las caras van llegando: los doce de golpe eran un tirón)
    onFChanged: { while (aros.count < otros * seg(f, 0.4, 0.8)) aros.append({ "k": aros.count }) }
    Repeater {
        model: aros
        Item {
            id: aro
            required property int index
            readonly property var p: cr.gente[index + cr.protas] || [0, []]
            readonly property real t: cr.tam(index) + 12
            readonly property real g: cr.oc(cr.seg(cr.f, 0.89 + 0.005 * index, 0.94 + 0.005 * index))
            x: cr.puesto(index).x - t / 2; y: cr.puesto(index).y - t / 2; width: t; height: t; z: 6; opacity: g; visible: g > 0.01
            Rectangle { anchors.fill: parent; radius: width / 2; color: "transparent"; border.width: 3.6; border.color: "#2AFFFFFF" }
            Arco { anchors.fill: parent; grosor: 3.6; color: cr.oro; barrido: 360 * aro.g * Math.min(1, aro.p[0] / Math.max(1, cr.personas ? cr.personas.t : 1)) }
                    }
    }

    // ---- la festejada (o los novios): su retrato y, en su aro, en cuántas tomas sale
    Repeater {
        model: cr.gente.length ? cr.protas : 0
        Item {
            id: prota
            required property int index
            readonly property var p: cr.gente[index] || [0, []]
            readonly property real g: cr.oc(cr.seg(cr.f, 0.55, 1))
            readonly property var mias: index === 0 ? cr.ella : (p[1] || []).map(function (k) { return [k, -1, ""] })
            x: cr.cx + (cr.dos ? (index ? cr.aparte : -cr.aparte) : 0) - width / 2; y: cr.cy - height / 2
            width: cr.lado; height: cr.lado; z: 7
            property real cargado: 0   // (sale con su retrato puesto, nunca el círculo negro)
            Behavior on cargado { enabled: cr.vivo && !cr.quieta; NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
            opacity: cr.seg(prota.g, 0, 0.5) * cargado; scale: 0.7 + 0.3 * prota.g
            visible: opacity > 0.01
            RectangularShadow { anchors.fill: parent; radius: width / 2; blur: 64; spread: 6; color: "#70E2B04F" }
            Rectangle { anchors.fill: parent; radius: width / 2; color: "#0B1113" }
            Image {
                anchors.fill: parent; anchors.margins: 12; mipmap: true
                onStatusChanged: if (status === Image.Ready) prota.cargado = 1
                source: { var m = prota.mias.length ? cr.lista[prota.mias[cr.cual % prota.mias.length][0]] : null; return m ? m[0] : "" }
            }
            Arco { anchors.fill: parent; grosor: 3; radio: width / 2 - 3; color: "#33FFFFFF"; barrido: 360 }
            Arco { anchors.fill: parent; grosor: 7; radio: width / 2 - 3; color: cr.oro
                barrido: 360 * prota.g * (cr.personas && cr.personas.t ? prota.p[0] / cr.personas.t : 0) }
            Pista { texto: cr.personas ? cr.personas.pista : "" }
        }
    }
    // ---- su tiara, que cae sobre ella; o los anillos, que unen a los dos
    Item {
        readonly property real g: cr.quieta ? 1 : cr.seg(cr.f, 0.86, 1)
        visible: cr.corona !== "" && cr.gente.length > 0 && g > 0; z: 8
        width: cr.dos ? 62 : 92; height: width; opacity: Math.min(1, 3 * g)
        x: cr.cx - width / 2; y: (cr.dos ? cr.cy + 66 : cr.cy - cr.lado / 2 - 57) - 74 * (1 - cr.ob(g))
        rotation: cr.dos ? 0 : -7 * cr.oc(g)
        Rectangle { visible: cr.dos; anchors.fill: parent; radius: width / 2; color: "#F20B1113"; border.width: 2; border.color: cr.oro }
        Image { anchors.centerIn: parent; width: cr.dos ? 38 : 92; height: width; smooth: true; mipmap: true; sourceSize: Qt.size(184, 184)
            source: cr.corona !== "" ? "image://icono/" + cr.corona + "/E2B04F/55" : "" }
    }
    // ---- cuántas caras van y, ya juntas, cuántas personas son
    Dato {
        anchors.horizontalCenter: parent.horizontalCenter; y: 500; z: 9
        visible: cr.caras !== null && valor > 0
        icono: cr.f > 0.12 && cr.personas ? "personas" : "persona"
        valor: cr.f > 0.12 && cr.personas ? cr.personas.n : cr.caras ? cr.caras.n : 0
        pista: icono === "personas" ? "Personas distintas" : "Caras vistas"
        tam: 40; letra: cr.familia; vivo: cr.vivo && !cr.quieta
    }
}