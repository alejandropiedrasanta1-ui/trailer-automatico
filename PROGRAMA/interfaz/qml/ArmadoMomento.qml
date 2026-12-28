// (27-dic, mejora 3170; la persona: «mejora los motion graphics en la interfaz» y eligió estos cuatro en su boceto) LO QUE SE LE HACE A CADA
// TOMA, a la vista mientras se le hace: SIN TEMBLOR («dejando firmes las tomas», de uno a cuatro minutos), LIMPIA Y NÍTIDA («poniendo ruido,
// nitidez y color»), LA VOZ LIMPIA («mezclando voces») y LAS TOMAS SE UNEN (al acabar el video). Con las tomas del video que se arma y sin
// una sola palabra. Una a la vez: cada pasada acaba entera antes de volver a la línea, y lo que ya pasó no se enseña.
// Un solo reloj (`t`) mueve cada escena; lo demás lo dibuja la tarjeta (armado_firme, _voz, _nitida y _abre.frag).
import QtQuick

Item {
    id: mo
    property var pagina: null
    property bool toca: false
    property bool libre: false               // la línea ya acabó de llenarse: se le puede tapar
    readonly property var datos: pagina && pagina.datosArmado ? pagina.datosArmado : ({})
    readonly property bool anda: !!pagina && pagina.vivo
    readonly property bool vivo: anda && toca
    readonly property color oro: "#E2B04F"
    readonly property color blanco: "#F4F5F5"
    readonly property string etq: datos.actual || ""
    readonly property var l: etq && datos.lineas ? datos.lineas[etq] || null : null
    readonly property bool dePie: !!l && !!l.vertical
    // lo que el armado hace ahora mismo -> su escena
    readonly property string pide: {
        var x = datos.fase === "linea" && datos.haciendo && datos.haciendo.x ? String(datos.haciendo.x) : ""
        return x === "" ? "" : /firmes|estabiliz/i.test(x) ? "firme" : /ruido|nitidez/i.test(x) ? "nitida" : /mezcla/i.test(x) ? "voz" : /ordenando sus|listo para render/i.test(x) ? "une" : "" }

    property string cual: ""                 // la que se ve
    property bool dentro: false              // quiere la página
    property real t: 0
    property int n: 0                        // cuántas pasadas lleva en todo el armado: cada una, otra toma
    property int seguidas: 0
    property var ya: ({})                    // {etiqueta + escena: 1}: la de unos segundos sale una vez por video
    readonly property bool ocupa: cual !== "" && lista.length > 0
    readonly property bool ocupado: reloj.running
    readonly property string luz: par.url
    readonly property var duran: ({ "firme": 4.3, "nitida": 4.5, "voz": 4.2, "une": 4.6 })
    property var lista: []

    onPideChanged: _mira()
    onLibreChanged: if (libre) aire.restart()
    onAndaChanged: if (!anda) _sale(); else _mira()
    onEtqChanged: descansa.stop()
    onTocaChanged: if (toca && dentro) arranca.restart()

    // las tomas de ESTE video que valen para cada escena, repartidas por todo él
    function _cuales(c) {
        var cl = l ? l.clips : [], f = datos.fotos ? datos.fotos[etq] || [] : [], out = [], vistas = {}, i, q
        for (var v = 0; v < 2 && out.length === 0; v++)
            for (i = 0; i < cl.length; i++) {
                q = cl[i]
                if (!f[i] || q.i || vistas[f[i]] || c !== "une" && q.f || c === "voz" && v === 0 && !q.v) continue
                vistas[f[i]] = 1; out.push(String(f[i]))
            }
        return out
    }
    function _mira() {
        if (dentro || !anda || !libre || aire.running || pide === "" || descansa.running || pide !== "firme" && ya[etq + pide]) return
        var s = _cuales(pide)
        if (s.length < (pide === "une" ? 6 : 1)) return
        lista = s; cual = pide; seguidas = 0; t = 0; ya[etq + pide] = 1
        par.pon(_toma()); dentro = true
        if (toca) arranca.restart()
    }
    function _toma() { return lista.length ? cual === "une" ? lista[0] : lista[(n * 7 + 3) % lista.length] : "" }
    function _sale() { reloj.stop(); arranca.stop(); dentro = false }
    // empieza cuando su foto ya está (o al segundo y medio, si no llega: entonces no se enseña)
    Timer { id: arranca; interval: 60; repeat: true; property int van: 0; onRunningChanged: van = 0
        onTriggered: { if (par.lista) { stop(); reloj.restart() } else if (++van > 25) { stop(); mo._sale() } } }
    NumberAnimation { id: reloj; target: mo; property: "t"; from: 0; to: mo.duran[mo.cual] || 4; duration: 1000 * (mo.duran[mo.cual] || 4); onFinished: mo._acaba() }
    function _acaba() {
        n++; seguidas++
        if (cual === "firme" && pide === "firme" && anda && toca) {
            if (seguidas < 4) { par.pon(_toma()); arranca.restart(); return }        // otra toma, igual de temblorosa
            descansa.restart()                                                       // y un rato la línea, que también sigue
        }
        dentro = false
        Qt.callLater(_mira)                                                          // si ya va otra cosa, la suya
    }
    Timer { id: descansa; interval: 14000; onTriggered: mo._mira() }
    Timer { id: aire; interval: 900; onTriggered: mo._mira() }                       // que la línea acabe de posarse

    // las dos imágenes: la que se ve y la que entra
    Item {
        id: par
        visible: false
        property string url: ""
        property real mezcla: 0
        property bool enB: false
        readonly property bool lista: url === "" || (enB ? imB : imA).status === Image.Ready
        readonly property real ra: imA.status === Image.Ready && imA.implicitHeight > 0 ? imA.implicitWidth / imA.implicitHeight : 0
        readonly property real rb: imB.status === Image.Ready && imB.implicitHeight > 0 ? imB.implicitWidth / imB.implicitHeight : 0
        function pon(u) {
            if (u === url) return
            enB = !enB; url = u; (enB ? imB : imA).source = u
        }
        onListaChanged: if (lista && url !== "") { cruza.to = enB ? 1 : 0; cruza.duration = mo.seguidas > 0 ? 300 : 1; cruza.restart() }
        NumberAnimation { id: cruza; target: par; property: "mezcla" }
        Image { id: imA; asynchronous: true; mipmap: true }
        Image { id: imB; asynchronous: true; mipmap: true }
    }
    component Escena: ShaderEffect {
        property string de: ""
        readonly property real t: mo.t
        readonly property real mezcla: par.mezcla
        readonly property real razonA: par.ra
        readonly property real razonB: par.rb
        readonly property real trazo: 2.4
        readonly property real radio: 16
        readonly property color oro: mo.oro
        readonly property color blanco: mo.blanco
        readonly property var a: a_
        readonly property var b: b_
        property Image a_: null
        property Image b_: null
        width: 1150; height: 636; blending: true
        visible: mo.cual === de
    }
    // el cuadro de la foto: acostado o de pie, como el video que se arma
    readonly property vector4d cuadro: dePie ? Qt.vector4d(443, 48, 264, 440) : Qt.vector4d(215, 52, 720, 405)
    Escena {
        de: "firme"; a_: imA; b_: imB
        readonly property real sigue: mo.seguidas > 0 ? 1 : 0
        readonly property real anchoL: mo.dePie ? 420 : 720
        readonly property real altoL: mo.dePie ? 560 : 540
        readonly property vector4d caja: mo.cuadro
        fragmentShader: "armado_firme.frag.qsb"
    }
    Escena {
        de: "voz"; a_: imA; b_: imB
        readonly property real semilla: mo.n
        readonly property vector4d cara: Qt.vector4d(575, 148, 84, 98)
        readonly property vector4d banda: Qt.vector4d(95, 428, 960, 142)
        fragmentShader: "armado_voz.frag.qsb"
    }
    Escena {
        de: "nitida"; a_: imA; b_: imB
        readonly property real semilla: mo.n
        readonly property real cuatro: mo.l && mo.l.k4 === true ? 1 : 0
        readonly property real lupa: mo.dePie ? 62 : 80
        readonly property vector4d caja: mo.cuadro
        readonly property vector4d mira: mo.dePie ? Qt.vector4d(0.40, 0.24, 0.58, 0.34) : Qt.vector4d(0.40, 0.36, 0.58, 0.42)
        fragmentShader: "armado_nitida.frag.qsb"
    }
    // las tomas, sueltas, entran a su fila; la fila se cierra en un hilo y el hilo se abre en el video
    Item {
        id: une
        visible: mo.cual === "une"
        width: 1150; height: 636
        readonly property real ta: mo.cual === "une" ? mo.t : 0
        readonly property int cuantas: Math.min(12, mo.cual === "une" ? mo.lista.length : 0)
        readonly property real cierra: seg(ta, 2.35, 2.85)
        readonly property real hiloY: 330
        function seg(x, a, b) { var v = Math.max(0, Math.min(1, (x - a) / (b - a))); return v * v * (3 - 2 * v) }
        function pasa(x) { x = Math.max(0, Math.min(1, x)) - 1; return 1 + 2.2 * x * x * x + 1.2 * x * x }
        Repeater {
            model: une.cuantas
            ArmadoMini {
                required property int index
                readonly property real v: une.pasa((une.ta - 0.55 - index * 0.09) / 0.65)
                readonly property real llega: une.seg(une.ta, index * 0.03, 0.4 + index * 0.03)
                readonly property real an0: mo.dePie ? 92 : 168
                readonly property real al0: mo.dePie ? 152 : 98
                readonly property real an1: 984 / une.cuantas
                readonly property int col: index % 6
                readonly property real x0: 575 + (col - 2.5) * 180 + (index > 5 ? 22 : -14)
                readonly property real y0: 176 + (index > 5 ? 300 : 0) + ((index * 37) % 46) - 23
                readonly property real x1: 575 + (index - (une.cuantas - 1) / 2) * an1
                url: mo.lista.length ? mo.lista[Math.floor(index * mo.lista.length / Math.max(1, une.cuantas))] : ""
                width: an0 + (an1 - 5 - an0) * v
                height: Math.max(3, (al0 + (62 - al0) * v) * (1 - une.cierra))
                x: x0 + (x1 - x0) * v - width / 2
                y: y0 + (une.hiloY - y0) * v - height / 2
                radio: Math.min(9, height / 2)
                opacity: llega * (1 - une.seg(une.cierra, 0.75, 1))
                visible: opacity > 0.01
            }
        }
    }
    Escena {
        de: "une"; a_: imA; b_: imB
        readonly property real t: mo.t - 2.9
        readonly property real cierra: une.cierra
        readonly property real hilo: 984 - 150 * une.cierra
        readonly property real altoH: une.hiloY
        readonly property vector4d caja: mo.dePie ? Qt.vector4d(417, 48, 316, 562) : Qt.vector4d(135, 82, 880, 495)
        fragmentShader: "armado_abre.frag.qsb"
    }
}
