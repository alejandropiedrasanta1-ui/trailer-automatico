// (22-dic, mejora 2613; 23-dic, rehecho) EL MURAL: todos los cuadros que la IA miró del evento, uno por uno y a color. Al entrar
// salen de su hora en la tira del día y arman la pared; los que va contestando llegan volando a su sitio. Después se ordenan
// solos: por la nota que les puso (una columna por nota, hecha con los cuadros de verdad) o los de un momento entero, que se
// vienen al frente (el vals, los votos, los de nota 9 y 10). Y uno se agranda desde su sitio con lo que la IA dijo de él.
// Quién va a dónde lo dice datos_analisis._Obra (_ordena, _lupa) con interfaz/mosaico_dia.py; los mueve Mosaico.qml.
// (24-dic, la persona: «menos texto es mejor, en vez de texto motion graphics») Sin títulos ni letreros: arriba, cuántos lleva (el ojo) y
// lo que va encontrando, cada cosa con su dibujo; los órdenes se explican solos (la cruz bajo los que no sirven, la estrella bajo los
// mejores) y un momento es su dibujo y una palabra.
import QtQuick
import QtQuick.Effects

Item {
    id: mu
    property var pagina: null
    property var hojas: null           // las fotos (mosaico_dia.publica)
    property var viaje: null           // {id, que, datos, ms, reparte, curva, icono, palabra, cifras: [[dibujo, cuánto, color]], pista, rot: [[x, nota, tono]], delante}
    property var cifras: null          // {k, n, malos, motivo, moms: [[clave, dibujo, cuántos, nombre]]}
    property var lupa: null            // {id, url, luz, x, y, w, i, icono, bien, nota, frase, pista}
    property var dia: null             // AnalisisDia: de ahí salen
    property bool vivo: false
    property bool quieta: false
    property string familia: "Segoe UI"
    readonly property color oro: "#E2B04F"
    readonly property color rojo: "#E5534B"
    readonly property int tomaDe: ultima && ultima.f > 0.4 && ultima.q ? ultima.q.i : -1
    readonly property string luz: ultima && ultima.q ? ultima.q.luz : ""      // (por su archivo: la página la pide desde otro hilo)
    readonly property string que: viaje ? viaje.que : ""
    property var ultima: null          // la lupa que está fuera
    function mix(a, b, g) { return a + (b - a) * g }
    function seg(t, a, b) { return Math.max(0, Math.min(1, (t - a) / (b - a))) }
    function oc(g) { return 1 - Math.pow(1 - g, 3) }
    function ob(g) { var u = g - 1; return 1 + 2.7 * u * u * u + 1.7 * u * u }
    // (la escena se crea aparte: el primer viaje de su turno puede haber llegado antes que ella. Lo del turno anterior lo quita
    // datos_analisis al darle el turno; antes se adivinaba aquí y, si tardaba en crearse, la página se quedaba vacía)
    readonly property bool corre: viaje !== null
    Component.onCompleted: { if (corre) nacen(); titula(); saca() }
    function nacen() { if (vivo && !quieta) olea.restart(); else ola = 1 }

    // ---- arriba: cuántos lleva y lo que va encontrando; en los otros órdenes, su dibujo
    property real ola: 0               // la entrada: las cuentas suben con los cuadros
    NumberAnimation { id: olea; target: mu; property: "ola"; from: 0; to: 1; duration: 2300 }
    onCorreChanged: if (corre) nacen()
    property real pared: que === "pared" || que === "" ? 1 : 0
    Behavior on pared { enabled: mu.vivo && !mu.quieta; NumberAnimation { duration: 460; easing.type: Easing.InOutQuad } }
    Item {
        x: 15; width: 1120; height: 56
        opacity: mu.corre ? mu.seg(mu.pared, 0.5, 1) : 0; visible: opacity > 0.01
        transform: Translate { y: -14 * (1 - mu.seg(mu.pared, 0.5, 1)) }
        Dato { icono: "ojo"; tam: 46; letra: mu.familia; vivo: mu.vivo && !mu.quieta; anchors.verticalCenter: parent.verticalCenter
            valor: mu.cifras && mu.ola > 0.04 ? mu.cifras.k : 0
            pista: !mu.cifras ? "" : mu.cifras.n > mu.cifras.k ? "Cuadros revisados, de " + mu.cifras.n : "Cuadros revisados" }
        Row {
            anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; spacing: 44
            Repeater {
                model: 5
                Dato {
                    required property int index
                    readonly property var ms: mu.cifras ? mu.cifras.moms : []
                    readonly property bool malo: index === 4
                    readonly property var q: malo ? (mu.cifras && mu.cifras.malos ? ["malos", "x", mu.cifras.malos, mu.cifras.motivo] : null) : index < ms.length ? ms[index] : null
                    readonly property bool toca: mu.ola > 0.24 + index * 0.07      // al entrar, una tras otra
                    visible: q !== null; opacity: toca ? 1 : 0
                    Behavior on opacity { enabled: mu.vivo; NumberAnimation { duration: 320 } }
                    icono: q ? q[1] : ""; tinte: malo ? "E5534B" : "E2B04F"; valor: q && toca ? q[2] : 0; pista: q ? q[3] : ""
                    tam: 32; letra: mu.familia; vivo: mu.vivo && !mu.quieta
                }
            }
        }
    }
    // de qué es el orden: dos que se relevan (uno sube y se va; el otro entra desde abajo)
    component Titulo: Item {
        id: ti
        property bool mio: false
        property var q: null           // el viaje
        property real v: mio ? 1 : 0
        Behavior on v { id: tiB; enabled: mu.vivo && !mu.quieta; SequentialAnimation { PauseAnimation { duration: tiB.targetValue > 0.5 ? 240 : 0 } NumberAnimation { duration: tiB.targetValue > 0.5 ? 620 : 220; easing.type: Easing.OutCubic } } }
        x: 15; y: (mio ? 22 : -16) * (1 - v); width: 1120; height: 56
        opacity: v; visible: v > 0.01
        Image { visible: ti.q !== null && ti.q.icono !== ""; width: 48; height: 48; y: 4; scale: 0.6 + 0.4 * ti.v; smooth: true; sourceSize: Qt.size(96, 96)
            source: visible ? "image://icono/" + ti.q.icono + "/E2B04F/29" : "" }
        Text { x: 66; anchors.verticalCenter: parent.verticalCenter; text: ti.q ? qsTr(ti.q.palabra) : ""; color: "#F4F5F5"; font.family: mu.familia; font.pixelSize: 46; font.weight: Font.Bold; font.letterSpacing: -0.6 }
        Row {
            anchors.verticalCenter: parent.verticalCenter; spacing: 44
            Repeater {
                model: ti.q ? ti.q.cifras.length : 0
                Dato {
                    required property int index
                    readonly property var c: ti.q && ti.q.cifras[index] ? ti.q.cifras[index] : ["", 0, "E2B04F"]
                    icono: c[0]; tinte: c[2]; tam: 46; letra: mu.familia; vivo: mu.vivo && !mu.quieta
                    texto: typeof c[1] === "string" ? c[1] : ""; valor: typeof c[1] === "string" ? 0 : c[1]
                }
            }
        }
        Pista { texto: ti.q ? ti.q.pista : "" }
    }
    property int turnoT: 0
    onViajeChanged: titula()
    function titula() {
        if (!viaje || !tituloA || !tituloB) return
        if (viaje.que !== "pared") {
            var t = turnoT % 2 ? tituloB : tituloA, va = turnoT % 2 ? tituloA : tituloB
            if (va.mio && va.q && va.q.que === viaje.que) { va.q = viaje; return }
            va.mio = false; t.q = viaje; t.mio = true; turnoT += 1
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
        width: mu.width; height: 640; my: 304          // (el centro de datos_analisis._Obra.MURAL)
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
    // ---- por nota: debajo de cada columna, su raya; la cruz al centro de las que no sirven y la estrella al de las mejores
    readonly property var rot: viaje && viaje.rot ? viaje.rot : []
    property var rotV: []              // (al irse, los de antes se apagan en su sitio)
    onRotChanged: if (rot.length) rotV = rot
    property real rotF: que === "notas" && corre ? 1 : 0
    Behavior on rotF { id: rotB; enabled: mu.vivo && !mu.quieta; NumberAnimation { duration: rotB.targetValue > 0.5 ? 2100 : 200 } }      // (a dónde va lo dice targetValue)
    readonly property real ancho: rotV.length ? 1120 / rotV.length * 0.86 : 0
    Repeater {
        model: mu.rotV.length
        Rectangle {
            required property int index
            readonly property var q: mu.rotV[index] || [0, 0, ""]
            readonly property real v: mu.que === "notas" ? mu.oc(mu.seg(mu.rotF, 0.5 + 0.3 * index / mu.rotV.length, 0.7 + 0.3 * index / mu.rotV.length)) : mu.rotF
            x: q[0] - width / 2; y: 488; width: mu.ancho * v; height: 4; radius: 2; opacity: v; visible: v > 0.01
            color: q[2] === "oro" ? mu.oro : q[2] === "rojo" ? mu.rojo : "#66F4F5F5"
        }
    }
    Repeater {
        model: [["rojo", "x", "E5534B"], ["oro", "estrella", "E2B04F"]]
        Image {
            required property int index
            required property var modelData
            readonly property var suyos: mu.rotV.filter(function (q) { return q[2] === modelData[0] })
            readonly property real v: mu.que === "notas" ? mu.seg(mu.rotF, 0.76 + 0.1 * index, 0.92 + 0.08 * index) : mu.rotF
            x: suyos.length ? (suyos[0][0] + suyos[suyos.length - 1][0]) / 2 - 17 : 0; y: 501; width: 34; height: 34; visible: suyos.length > 0 && v > 0.01
            opacity: Math.min(1, 2 * v); scale: Math.max(0, mu.ob(v)); source: "image://icono/" + modelData[1] + "/" + modelData[2] + "/20"; sourceSize: Qt.size(68, 68); smooth: true
        }
    }

    // ---- la lupa: dos tarjetas que se turnan (una vuelve a su sitio mientras sale la otra)
    component Lupa: Item {
        id: lu
        property var q: null
        property real f: 0             // 0 en su sitio · 1 grande
        property real dice: 0
        readonly property bool dicho: q !== null && (q.nota || 0) > 0       // trae su nota y su frase
        readonly property real gw: 676
        readonly property real gh: 380
        readonly property point p0: q ? mu.curvo(q.x, q.y) : Qt.point(0, 0)
        width: gw; height: gh
        scale: mu.mix(q ? q.w / gw : 0.05, 1, f)
        x: mu.mix(p0.x, Math.max(gw / 2 + 24, Math.min(mu.width - gw / 2 - 24, p0.x)), f) - gw / 2
        y: mu.mix(p0.y, 306, f) - gh / 2 - 46 * Math.sin(Math.PI * f)
        rotation: (q && q.x > 575 ? 1 : -1) * 3.2 * Math.sin(Math.PI * f)
        opacity: Math.min(1, f * 5)
        visible: f > 0.001
        function poner(n) { q = n; if (foto.razonA > 0) sale.restart() }
        function fuera() { if (f > 0) { sale.stop(); vuelve.restart() } }
        RectangularShadow { y: 16 * lu.f; width: parent.width; height: parent.height; radius: 18; blur: 60; spread: 2; color: "#D8000000" }
        AnalisisMini {
            id: foto
            anchors.fill: parent; radio: 18; borde: 2; colorBorde: lu.q && !lu.q.bien ? "#E5534B" : lu.dicho && lu.q.nota >= 8 ? "#E2B04F" : "#70FFFFFF"
            gris: lu.q && !lu.q.bien ? 0.86 * lu.dice : 0; url: lu.q ? lu.q.url : ""
            onRazonAChanged: if (razonA > 0 && lu.q && lu.f === 0) sale.restart()
        }
        Rectangle { x: 2; width: parent.width - 4; height: 150; y: parent.height - height - 2; bottomLeftRadius: 16; bottomRightRadius: 16; opacity: lu.dice; visible: frase.todo !== ""
            gradient: Gradient { GradientStop { position: 0; color: "#00060B0D" } GradientStop { position: 1; color: "#EE060B0D" } } }
        Rectangle { anchors.fill: suNota; anchors.margins: -5; radius: width / 2; color: "#B80A1012"; visible: lu.dicho; opacity: Math.min(1, 3 * lu.dice) }
        AnalisisNota { id: suNota; x: parent.width - 100; y: 20; width: 78; visible: lu.dicho; nota: lu.dicho ? lu.q.nota : 0; va: lu.dice; familia: mu.familia }
        Rectangle {                    // qué momento es o, si no sirve, por qué
            x: 20; y: 18; width: 62; height: 62; radius: 31; color: "#C80A1012"; visible: lu.q !== null && lu.q.icono !== ""; scale: Math.max(0, mu.ob(mu.seg(lu.dice, 0, 0.6)))
            Image { anchors.centerIn: parent; width: 34; height: 34; source: parent.visible ? "image://icono/" + lu.q.icono + "/" + (lu.q.bien ? "E2B04F" : "FFB4AB") + "/20" : ""; sourceSize: Qt.size(68, 68); smooth: true }
        }
        Text {                         // lo que vio, letra a letra (lo que falta, invisible, guarda el sitio)
            id: frase
            readonly property string todo: lu.q ? lu.q.frase : ""
            readonly property int n: Math.ceil(Math.min(1, lu.dice * 1.15) * todo.length)
            anchors.horizontalCenter: parent.horizontalCenter; y: parent.height - 58; scale: Math.min(1, (lu.gw - 60) / Math.max(1, implicitWidth)); textFormat: Text.StyledText
            text: todo.slice(0, n).replace(/&/g, "&amp;").replace(/</g, "&lt;") + (n < todo.length ? "<font color=\"#00000000\">" + todo.slice(n).replace(/&/g, "&amp;").replace(/</g, "&lt;") + "</font>" : "")
            color: "#FFFFFF"; font.family: mu.familia; font.pixelSize: 27; font.weight: Font.DemiBold
        }
        Pista { texto: lu.q ? lu.q.pista || "" : "" }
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