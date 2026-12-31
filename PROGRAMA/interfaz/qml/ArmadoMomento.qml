// (27-dic, mejora 3170; la persona: «mejora los motion graphics en la interfaz» y eligió estos cuatro en su boceto) LO QUE SE LE HACE A CADA
// TOMA, a la vista mientras se le hace: SIN TEMBLOR («dejando firmes las tomas», de uno a cuatro minutos), LIMPIA Y NÍTIDA («poniendo ruido,
// nitidez y color»), LA VOZ LIMPIA («mezclando voces») y LAS TOMAS SE UNEN (al acabar el video). Con las tomas del video que se arma y sin
// una sola palabra. Una a la vez: cada pasada acaba entera antes de volver a la línea, y lo que ya pasó no se enseña.
// Un solo reloj (`t`) mueve cada escena; lo demás lo dibuja la tarjeta (armado_firme, _voz, _nitida y _abre.frag).
// (31-dic, mejora 3308; la persona: «más procesos terminados de animaciones») y los cinco que no tenían la suya: ENCUADRAR («encuadrando a quien
// habla», cinco minutos), LA INTRO con sus fotos, DE UNA TOMA A OTRA («transiciones»), EL TÍTULO y SONIDOS Y LUCES (armado_encuadra, _intro,
// _viaja, _titulo y _golpe.frag)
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
        return x === "" ? "" : /firmes|estabiliz/i.test(x) ? "firme" : /ruido|nitidez/i.test(x) ? "nitida" : /mezcla/i.test(x) ? "voz" : /ordenando sus|listo para render/i.test(x) ? "une" : !con3308 ? "" : /encuadr/i.test(x) ? "encuadra" : /intro con/i.test(x) ? "intro" : /transicion/i.test(x) ? "viaja"
            : /títulos|el nombre detrás/i.test(x) ? "titulo" : /sonido y luces/i.test(x) ? "golpe" : "" }
    readonly property bool con3308: typeof pulido === "undefined" || pulido.m3308 !== false
    readonly property bool larga: pide === "firme" || pide === "encuadra"      // de toma en toma: cuatro seguidas y un rato la línea
    // (31-dic, mejora 3308; VISTO en dos armados grabados: la intro con sus fotos, de 3 a 4,6 minutos; la mezcla, hasta 3; los sonidos, 1,5; y su
    // escena salía una vez) mientras dura, vuelve cada rato con otras fotos. El título y la unión, una vez: ya lo dijeron todo
    readonly property bool repite: larga || con3308 && pide !== "une" && (pide !== "titulo" || cartas.length > 1)
    property int vez: 0                      // la pasada que se ve: qué fotos le tocan
    // el nombre del evento, ya dibujado en letra de invitación (datos_armado._hace_rotulo)
    readonly property var rotulo: datos.rotulo && datos.rotulo.u ? datos.rotulo : null
    // (31-dic, mejora 3309) y cada texto que DaVinci ya puso en ese video, con la toma sobre la que cae (datos_armado._hace_letrero): dura minutos y llegan de
    // uno en uno; el recién puesto sale enseguida
    readonly property var cartas: {
        var r = rotulo ? [{ o: rotulo, u: "" }] : [], ls = datos.letreros ? datos.letreros[etq] || [] : [], f = datos.fotos ? datos.fotos[etq] || [] : [], cl = l ? l.clips : [], i, j, u
        for (i = 0; i < ls.length; i++) {
            for (u = "", j = 0; j < cl.length; j++) if (f[j] && cl[j].p === 1 && !cl[j].i) { if (u === "" || cl[j].a <= ls[i].s) u = String(f[j]); if (cl[j].a > ls[i].s) break }
            if (u !== "") r.push({ o: ls[i], u: u })
        }
        return r }
    property int habia: 0
    onCartasChanged: {
        var n = cartas.length, nueva = n > habia && habia > 0
        if (nueva && nc > habia) nc = habia                          // (las de antes ya se vieron: la que sigue es la nueva)
        habia = n
        if (nueva && pide === "titulo" && !dentro) { descansa.stop(); Qt.callLater(_mira) }
    }
    property int nc: 0                       // por cuál va, en este video
    property var carta: null                 // la que se ve: {o: su dibujo, u: su toma}
    property bool sigue: false               // detrás de esta pasada viene otra
    readonly property int tanda: larga ? 4 : pide === "titulo" ? deLetras : 1
    property int deLetras: 1                 // cuántos letreros seguidos: los que falten por verse; vistos todos, de tres en tres
    // dónde están los novios en cada toma (datos_analisis: «@novios»; IslaEscenaEncuadra usa lo mismo)
    readonly property var novios: pagina && pagina.datosAnalisis && pagina.datosAnalisis.novios ? pagina.datosAnalisis.novios : ({})

    property string cual: ""                 // la que se ve
    property bool dentro: false              // quiere la página
    property real t: 0
    property int n: 0                        // cuántas pasadas lleva en todo el armado: cada una, otra toma
    property int seguidas: 0
    property var ya: ({})                    // {etiqueta + escena: 1}: la de unos segundos sale una vez por video
    readonly property bool ocupa: cual !== "" && lista.length > 0
    readonly property bool ocupado: reloj.running
    readonly property string luz: par.url
    readonly property var duran: ({ "firme": 4.3, "nitida": 4.5, "voz": 4.2, "une": 4.6, "encuadra": 4.4, "intro": 4.4, "viaja": 4.4, "titulo": 4.3, "golpe": 4.1 })
    property var lista: []

    onPideChanged: _mira()
    onLibreChanged: if (libre) aire.restart()
    onAndaChanged: if (!anda) _sale(); else _mira()
    onEtqChanged: { descansa.stop(); nc = 0; habia = 0 }
    onTocaChanged: if (toca && dentro) arranca.restart()

    // las tomas de ESTE video que valen para cada escena, repartidas por todo él
    function _cuales(c) {
        if (c === "titulo" && !cartas.length) return []
        if (c === "intro") { var de = _suyas(); if (de.length > 3) return de }
        if (c === "encuadra") { var con = _con_novios(); if (con.length) return con }
        var cl = l ? l.clips : [], f = datos.fotos ? datos.fotos[etq] || [] : [], out = [], vistas = {}, i, q
        for (var v = 0; v < 2 && out.length === 0; v++)
            for (i = 0; i < cl.length; i++) {
                q = cl[i]
                if (!f[i] || q.i || vistas[f[i]] || c !== "une" && q.f || c === "voz" && v === 0 && !q.v) continue
                vistas[f[i]] = 1; out.push(String(f[i]))
            }
        return out
    }
    // el cuadro en que acaba la intro: la primera toma de video (una foto de pie, en un video acostado, saldría cortada)
    function _primera() {
        var cl = l ? l.clips : [], f = datos.fotos ? datos.fotos[etq] || [] : []
        for (var i = 0; i < cl.length; i++) if (f[i] && !cl[i].f && !cl[i].i && lista.indexOf(String(f[i])) < 0) return String(f[i])
        return lista[lista.length - 1]
    }
    // las fotos de la intro, y las tomas en que se sabe dónde están los novios
    function _suyas() {
        var cl = l ? l.clips : [], f = datos.fotos ? datos.fotos[etq] || [] : [], out = []
        for (var i = 0; i < cl.length && out.length < 9; i++) if (f[i] && (cl[i].i || cl[i].f && i < 12) && out.indexOf(String(f[i])) < 0) out.push(String(f[i]))
        return out
    }
    function _con_novios() {
        var f = datos.fotos ? datos.fotos[etq] || [] : [], out = []
        for (var i = 0; i < f.length; i++) if (f[i] && novios[f[i]] && out.indexOf(String(f[i])) < 0) out.push(String(f[i]))
        return out
    }
    function _mira() {
        if (dentro || !anda || !libre || aire.running || pide === "" || descansa.running && descansa.de === pide || !repite && ya[etq + pide]) return
        var s = _cuales(pide)
        if (s.length < (pide === "une" ? 6 : pide === "intro" ? 4 : pide === "viaja" ? 2 : 1)) return
        lista = s; cual = pide; seguidas = 0; sigue = false; deLetras = Math.max(1, Math.min(3, cartas.length - (nc < cartas.length ? nc : 0))); t = 0; ya[etq + pide] = 1; vez = n
        par.pon(_toma()); dentro = true
        if (toca) arranca.restart()
    }
    function _toma() { if (cual === "titulo" && cartas.length) { carta = cartas[nc++ % cartas.length]; if (carta.u !== "") return carta.u } return _otra() }
    function _otra() { return lista.length ? cual === "une" ? lista[0] : cual === "intro" ? _primera() : lista[(n * Math.max(1, Math.floor(lista.length * 0.38)) + 3) % lista.length] : "" }      // (con «n * 7», siete tomas daban siempre la misma)
    function _sale() { reloj.stop(); arranca.stop(); dentro = false }
    // empieza cuando su foto ya está (o al segundo y medio, si no llega: entonces no se enseña)
    Timer { id: arranca; interval: 60; repeat: true; property int van: 0; onRunningChanged: van = 0
        onTriggered: { if (par.lista && nombre.status !== Image.Loading) { stop(); par.cambia(); mo.sigue = mo.seguidas + 1 < mo.tanda; reloj.restart() } else if (++van > 25) { stop(); mo._sale() } } }
    NumberAnimation { id: reloj; target: mo; property: "t"; from: 0; to: mo.duran[mo.cual] || 4; duration: 1000 * (mo.duran[mo.cual] || 4); onFinished: mo._acaba() }
    function _acaba() {
        n++; seguidas++
        if (repite && cual === pide && anda && toca) {
            if (seguidas < tanda) { if (cual === "titulo") t = 0; par.pon(_toma()); arranca.restart(); return }        // otra toma
            seguidas = 0
            descansa.de = pide; descansa.restart()                                   // y un rato la línea, que también sigue (lo siguiente no espera)
        }
        dentro = false
        Qt.callLater(_mira)                                                          // si ya va otra cosa, la suya
    }
    Timer { id: descansa; property string de: ""; interval: 14000; onTriggered: mo._mira() }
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
        onListaChanged: cambia()
        // (31-dic, VISTO) una foto que ya estaba en la memoria no avisa de que llegó: `lista` no cambia y se seguía viendo la de antes
        function cambia() {
            var a = enB ? 1 : 0
            if (!lista || url === "" || mezcla === a || cruza.running && cruza.to === a) return
            cruza.to = a; cruza.duration = mo.seguidas > 0 ? 300 : 1; cruza.restart()
        }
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
    Escena {
        id: enc
        de: "encuadra"; a_: imA; b_: imB
        // la toma que se ve: una grabada de pie, entera de pie; una acostada, acostada, y en un video de pie el cuadro es de pie
        readonly property real razon: par.enB ? par.rb : par.ra
        readonly property bool toma_pie: mo.dePie && razon > 0 && razon < 0.9
        readonly property vector4d caja: toma_pie ? Qt.vector4d(427, 54, 296, 526) : Qt.vector4d(185, 98, 780, 439)
        readonly property vector4d fin: mo.dePie ? Qt.vector4d(417, 36, 316, 562) : Qt.vector4d(135, 70, 880, 495)
        readonly property point parte: toma_pie ? Qt.point(0.62, 0.62) : mo.dePie ? Qt.point(0.3, 0.948) : Qt.point(0.56, 0.56)
        readonly property var quien: mo.novios[par.url] || null
        readonly property real hueco: caja.z / caja.w
        // de la foto a lo que se ve de ella (el mismo recorte que hace el sombreador)
        readonly property point cara: {
            if (!quien || razon <= 0) return Qt.point(0.5, 0.44)
            var fx = razon > hueco ? hueco / razon : 1, fy = razon > hueco ? 1 : razon / hueco, cy = razon < 0.9 && hueco > 1 ? 0.36 : 0.5
            cy = Math.max(fy / 2, Math.min(1 - fy / 2, cy))
            return Qt.point((quien[0] + quien[2] / 2 - 0.5) / fx + 0.5, (quien[1] + quien[3] * 0.62 - cy) / fy + 0.5) }
        fragmentShader: "armado_encuadra.frag.qsb"
    }
    // LA INTRO: sus fotos, en tiras que suben y bajan a su sitio; una luz pasa y todas son la misma
    Item {
        id: tiras
        visible: mo.cual === "intro"
        width: 1150; height: 636
        readonly property real ta: mo.cual === "intro" ? mo.t : 0
        readonly property vector4d caja: mo.dePie ? Qt.vector4d(417, 36, 316, 562) : Qt.vector4d(135, 70, 880, 495)
        readonly property int cuantas: mo.dePie ? 6 : 8
        readonly property real hueco: 8
        function sale(x) { x = 1 - Math.max(0, Math.min(1, x)); return 1 - x * x * x * x }
        Repeater {
            model: mo.cual === "intro" ? tiras.cuantas : 0
            Item {
                id: tira
                required property int index
                readonly property real llega: tiras.sale((tiras.ta - 0.15 - index * 0.11) / 0.75)
                readonly property real paso: (mo.dePie ? tiras.caja.w : tiras.caja.z) / tiras.cuantas
                readonly property int lado: index % 2 ? 1 : -1
                x: mo.dePie ? tiras.caja.x : tiras.caja.x + index * paso + tiras.hueco / 2
                y: mo.dePie ? tiras.caja.y + index * paso + tiras.hueco / 2 : tiras.caja.y
                width: mo.dePie ? tiras.caja.z : paso - tiras.hueco
                height: mo.dePie ? paso - tiras.hueco : tiras.caja.w
                transform: Translate { x: mo.dePie ? tira.lado * 460 * (1 - tira.llega) : 0; y: mo.dePie ? 0 : tira.lado * 330 * (1 - tira.llega) }
                opacity: Math.min(1, llega * 1.6) * (1 - Math.max(0, Math.min(1, (tiras.ta - 2.45 - index * 0.075) / 0.28)))
                visible: opacity > 0.01
                ArmadoMini { anchors.fill: parent; radio: 10; borde: 0; pide: 520; url: mo.lista.length ? mo.lista[(tira.index + mo.vez * 3) % mo.lista.length] : "" }
            }
        }
    }
    Escena {
        de: "intro"; a_: imA; b_: imB
        readonly property vector4d caja: tiras.caja
        readonly property real cuantas: tiras.cuantas
        readonly property real echadas: mo.dePie ? 1 : 0
        readonly property real hueco: 8
        fragmentShader: "armado_intro.frag.qsb"
    }
    // DE UNA TOMA A OTRA: sus dos imágenes, solo mientras se ve
    Image { id: pasa1; visible: false; asynchronous: true; mipmap: true; source: mo.cual === "viaja" && mo.lista.length > 1 ? mo.lista[mo.vez * 2 % mo.lista.length] : "" }
    Image { id: pasa2; visible: false; asynchronous: true; mipmap: true; source: mo.cual === "viaja" && mo.lista.length > 1 ? mo.lista[(mo.vez * 2 + Math.floor(mo.lista.length / 2)) % mo.lista.length] : "" }
    Escena {
        de: "viaja"; a_: pasa1; b_: pasa2
        readonly property real razonA: pasa1.status === Image.Ready ? pasa1.implicitWidth / Math.max(1, pasa1.implicitHeight) : 0
        readonly property real razonB: pasa2.status === Image.Ready ? pasa2.implicitWidth / Math.max(1, pasa2.implicitHeight) : 0
        readonly property vector4d caja: mo.dePie ? Qt.vector4d(425, 26, 300, 520) : Qt.vector4d(175, 42, 800, 450)
        readonly property real anchoL: mo.dePie ? 420 : 620
        readonly property real altoL: mo.dePie ? 590 : 556
        fragmentShader: "armado_viaja.frag.qsb"
    }
    Image { id: nombre; visible: false; asynchronous: true; mipmap: true; source: mo.cual === "titulo" && mo.carta ? mo.carta.o.u : "" }
    Escena {
        de: "titulo"; a_: par.enB ? imB : imA; b_: nombre
        readonly property real razonA: par.enB ? par.rb : par.ra
        readonly property vector4d caja: mo.dePie ? Qt.vector4d(417, 36, 316, 562) : Qt.vector4d(135, 70, 880, 495)
        // (el del evento, en el centro; el de un capítulo, abajo y más chico: arriba están las caras)
        readonly property var o: mo.carta ? mo.carta.o : null
        readonly property real bajo: mo.carta && mo.carta.u !== "" ? 1 : 0
        readonly property real viene: mo.seguidas > 0 ? 1 : 0
        readonly property real suelta: mo.sigue ? 1 : 0
        readonly property real ke: o ? Math.min((caja.z - 60) / o.w, bajo ? 1.35 : 1.9) : 1
        readonly property real lw: o ? o.w * ke : 1
        readonly property real lh: o ? o.h * ke : 1
        readonly property vector4d letra: Qt.vector4d(caja.x + (caja.z - lw) / 2, caja.y + (bajo ? caja.w - lh - 44 : (caja.w - lh) / 2 - 8), lw, lh)
        fragmentShader: "armado_titulo.frag.qsb"
    }
    Escena {
        de: "golpe"; a_: imA; b_: imB
        readonly property real semilla: mo.n
        readonly property vector4d caja: mo.dePie ? Qt.vector4d(455, 60, 240, 400) : Qt.vector4d(255, 64, 640, 360)
        readonly property real anchoL: mo.dePie ? 480 : 720
        readonly property real altoL: mo.dePie ? 556 : 536
        fragmentShader: "armado_golpe.frag.qsb"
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
