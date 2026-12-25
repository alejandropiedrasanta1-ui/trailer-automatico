// (22-dic, mejora 2610) LA MOVIOLA: cada toma recién medida entra como una tira de película con tres de sus cuadros; la
// cabeza la recorre y va descubriendo lo MEDIDO cada medio segundo (nitidez, pulso, luz y sonido); los trozos que el armado no
// usaría se desprenden, lo bueno se junta y, cuando llega la siguiente, la tira vuela a su hora del día. La película y las trazas
// las dibuja datos_analisis._Obra (dos imágenes): aquí solo se mueven. Dos tiras que se turnan: una se va mientras la otra entra.
// (24-dic, la persona: «menos texto es mejor, en vez de texto motion graphics») Sin rótulos ni valores: el dibujo de cada pista se
// enciende al trazarse y se mueve con lo que mide (la mira se cierra con la nitidez, el pulso tiembla, el sol sube con la luz, la bocina
// suena) y por qué no sirve un trozo se VE en la película: el movido tiembla, el acomodo se desliza, el oscuro se apaga, el quemado se
// ciega, el borroso se desdobla. Arriba, la hora y los segundos que sirven con su palomita.
import QtQuick
import QtQuick.Effects

Item {
    id: mov
    property var pagina: null
    property var tomas: []             // las últimas que mandó Python, con `id` que crece
    property var dia: null             // la pieza AnalisisDia: ahí aterriza
    property bool vivo: false
    property bool quieta: false        // «menos movimiento»: cada toma, ya cortada y sin viaje
    property string familia: "Segoe UI"
    property var cola: []
    property int visto: 0
    property bool turnoA: false
    readonly property var esta: turnoA ? tiraA : tiraB
    readonly property var q: esta.q                           // la que está en pantalla
    readonly property string luz: q ? q.luz || "" : ""
    readonly property int tomaDe: q ? q.i : -1
    readonly property real tira: 1100  // ancho de la película (datos_analisis._Obra.ANCHO, ALTO, PISTAS)
    readonly property real alto: 284
    readonly property real altoTraza: 186
    readonly property var pistas: [["enfoque", 0, 44, "Nitidez"], ["pulso", 58, 38, "Pulso de la cámara"], ["sol", 110, 16, "Luz"], ["altavoz", 140, 46, "Sonido"]]
    readonly property real x0: 46
    readonly property real yPelicula: 46
    readonly property real yTraza: yPelicula + alto + 18
    readonly property color oro: "#E2B04F"
    readonly property color rojo: "#E5534B"
    readonly property string letras: "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
    // por qué no sirve un trozo (la letra de datos_analisis.MOTIVO) -> su dibujo
    readonly property var dibujo: ({ M: "movida", S: "pulso", A: "mover", O: "luna", Q: "sol", D: "enfoque", P: "al_piso", L: "refrescar", T: "sin_ver" })
    function seg(t, a, b) { return Math.max(0, Math.min(1, (t - a) / (b - a))) }
    function mix(a, b, g) { return a + (b - a) * g }
    function oc(g) { return 1 - Math.pow(1 - g, 3) }
    function ob(g) { var u = g - 1; return 1 + 2.7 * u * u * u + 1.7 * u * u }
    function io(g) { return g < 0.5 ? 4 * g * g * g : 1 - Math.pow(-2 * g + 2, 3) / 2 }
    function lee(s, u) { return s && s.length ? Math.max(0, letras.indexOf(s.charAt(Math.min(s.length - 1, Math.floor(u * s.length))))) / 61 : 0 }
    function tiempo(s) { s = Math.round(s); return s < 60 ? s + " s" : Math.floor(s / 60) + ":" + ("0" + s % 60).slice(-2) }

    onTomasChanged: recoge()
    // (la primera se pone con la escena aún escondida, mientras la cinta baja: su lectura corre al salir)
    onVivoChanged: if (vivo) { if (esta.sinLeer) esta.lee(); sigue() }
    Component.onCompleted: recoge()
    function recoge() {
        for (var i = 0; i < tomas.length; i++)
            if (tomas[i].id > visto) { visto = tomas[i].id; cola.push(tomas[i]) }
        while (cola.length > 2) cola.shift()          // si se atrasa, va a las más nuevas
        sigue()
    }
    // la siguiente, cuando la de ahora ya se leyó y se cortó: la de ahora vuela a su hora y la nueva entra
    function sigue() {
        var va = turnoA ? tiraA : tiraB
        if (!cola.length || (vivo && !quieta && va.leyendo)) return
        va.irse()
        turnoA = !turnoA
        ;(turnoA ? tiraA : tiraB).poner(cola.shift())
    }

    // ---- lo que mide cada traza: se enciende cuando la cabeza empieza a trazarla y se mueve con su valor de ese segundo
    readonly property real lector: Math.floor(esta.cabeza * 24) / 24 * 0.999
    readonly property bool leyendo: !quieta && esta.f > 0.12 && esta.f < 0.72 && q !== null
    Repeater {
        model: mov.pistas
        Item {
            id: medida
            required property int index
            required property var modelData
            property real v: mov.leyendo ? mov.lee([mov.q.nit, mov.q.pul, mov.q.lum, mov.q.son][index], mov.lector) : index === 1 ? 0.1 : 0.5
            Behavior on v { enabled: mov.vivo && !mov.quieta; NumberAnimation { duration: 110 } }
            property real prende: mov.quieta || mov.leyendo && mov.esta.f > 0.13 + 0.022 * index ? 1 : 0
            Behavior on prende { enabled: mov.vivo; NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
            width: 26; height: 26
            x: 4 + (index === 1 && mov.leyendo ? 7 * v * Math.sin(mov.esta.f * 260) : 0)                      // el pulso tiembla lo que tembló la cámara
            y: mov.yTraza + modelData[1] + modelData[2] / 2 - 13
            scale: index === 1 ? 1 : 0.82 + (index === 2 ? 0.5 : 0.42) * v * prende + 0.12 * (1 - prende)
            rotation: index === 2 ? 170 * mov.esta.cabeza : 0
            opacity: mov.q ? 0.38 + 0.62 * prende : 0
            Image { anchors.fill: parent; source: "image://icono/" + medida.modelData[0] + "/A4AEB2/16"; sourceSize: Qt.size(52, 52); smooth: true; mipmap: true; opacity: 1 - medida.prende }
            Image { anchors.fill: parent; source: "image://icono/" + medida.modelData[0] + "/E2B04F/16"; sourceSize: Qt.size(52, 52); smooth: true; mipmap: true; opacity: medida.prende * (1 - alerta.opacity) }
            Image { id: alerta; anchors.fill: parent; visible: medida.index === 1; source: visible ? "image://icono/" + medida.modelData[0] + "/E5534B/16" : ""; sourceSize: Qt.size(52, 52); smooth: true; mipmap: true
                opacity: visible ? medida.prende * mov.seg(medida.v, 0.42, 0.54) : 0 }           // (0,52 = 2,6: ni el estabilizador lo arregla)
            Pista { texto: medida.modelData[3] }
        }
    }
    Item { x: mov.x0; y: mov.yPelicula; width: mov.tira; height: mov.alto; Pista { texto: mov.q ? mov.q.pista : "" } }


    component Tira: Item {
        id: tr
        property var q: null
        property bool leyendo: false
        property real f: 0             // entra · la cabeza la recorre · se corta y se junta
        property real g: 0             // vuela a su hora
        property real pega: 0          // el destello de cada corte al juntarse lo bueno
        readonly property real entra: mov.quieta ? 1 : mov.seg(f, 0, 0.19)
        readonly property real cabeza: mov.quieta ? 1 : mov.seg(f, 0.15, 0.70)
        readonly property bool nada: q !== null && q.bueno < 0.25      // no sirve entera (quieta se queda, en rojo)
        readonly property real cae: mov.quieta ? (nada ? 0 : 1) : mov.seg(f, 0.74, 1)
        readonly property real cierra: mov.quieta ? (nada ? 0 : 1) : mov.io(mov.seg(f, 0.81, 1))
        readonly property var trozos: q ? q.trozos : []
        readonly property var malos: q ? q.trozos.filter(function (p) { return p.malo }) : []
        readonly property bool cortada: cae > 0 && malos.length > 0
        property bool turno: false     // quieta no hay viaje: solo se ve la de ahora
        anchors.fill: parent
        visible: q !== null && (mov.quieta ? turno : g < 1)
        function poner(n) {
            var p = [], a = 0, m = n.malos || [], k, fuera = 0, resto = Math.max(0.0005, 0.35 / Math.max(1, n.dur)), antes = -99, abajo = false
            for (k = 0; k < m.length; k++) {           // los trozos: bueno, malo, bueno… (un resto de 0,35 s no es un trozo)
                if (m[k][0] > a + resto) { p.push({ a: a, b: m[k][0], malo: false, que: "", y: 0 }); a = m[k][0] }
                p.push({ a: a, b: m[k][1], malo: true, que: m[k][2], y: 0 })
                a = m[k][1]
            }
            if (a < 1 - resto || !p.length) p.push({ a: a, b: 1, malo: false, que: "", y: 0 }); else p[p.length - 1].b = 1
            for (k = 0; k < p.length; k++) {           // cuánto se corre cada trozo bueno al quitar los malos
                p[k].corre = fuera; p[k].n = k
                if (!p[k].malo) continue
                fuera += p[k].b - p[k].a
                var c = (p[k].a + p[k].b) / 2 * mov.tira                  // (dos dibujos pegados, uno más abajo que el otro)
                abajo = c - antes < 54 && !abajo; antes = c
                p[k].y = abajo ? 54 : 0
            }
            n.trozos = p; n.quitado = fuera
            vuelo.stop(); lectura.stop()
            q = n; g = 0
            if (mov.vivo && !mov.quieta) lee(); else { f = 1; leyendo = false; sinLeer = !mov.quieta }
        }
        property bool sinLeer: false
        function lee() { sinLeer = false; if (q === null) return; f = 0; leyendo = true; lectura.restart() }
        function irse() {
            sinLeer = false
            if (q === null) return
            lectura.stop(); leyendo = false
            if (mov.vivo && !mov.quieta) vuelo.restart(); else if (!mov.quieta) g = 1
        }
        SequentialAnimation {
            id: lectura
            NumberAnimation { target: tr; property: "f"; from: 0; to: 1; duration: mov.cola.length ? 2900 : 3700 }
            NumberAnimation { target: tr; property: "pega"; from: 1; to: 0; duration: 360; easing.type: Easing.OutQuad }
            ScriptAction { script: { tr.leyendo = false; mov.sigue() } }
        }
        SequentialAnimation {
            id: vuelo
            NumberAnimation { target: tr; property: "g"; from: 0; to: 1; duration: 620 }
            ScriptAction { script: if (tr.q && mov.dia) mov.dia.destella(tr.q.i) }
        }

        // ---- la hora; a la derecha, los segundos: corren con la cabeza, bajan a lo que sirve y llevan su palomita (o su cruz)
        Item {
            x: mov.x0; width: mov.tira; height: 36
            opacity: mov.seg(tr.entra, 0.3, 1) * (1 - mov.seg(tr.g, 0, 0.3))
            Text { id: hora; y: -3; text: tr.q ? tr.q.hora : ""; color: "#F4F5F5"; font.family: mov.familia; font.pixelSize: 32; font.weight: Font.Bold; font.features: { "tnum": 1 } }
            Text { id: sirve; anchors.right: parent.right; anchors.baseline: hora.baseline; color: "#F4F5F5"; font: hora.font
                text: !tr.q ? "" : mov.tiempo(tr.cabeza < 1 ? tr.cabeza * tr.q.dur : mov.mix(tr.q.dur, tr.q.bueno, tr.cierra))
                opacity: tr.nada && tr.cabeza === 1 ? 0.45 : 1 }
            Aro { anchors.right: sirve.left; anchors.rightMargin: 14; anchors.verticalCenter: hora.verticalCenter; width: 34; height: 34; vivo: mov.vivo && !mov.quieta
                estado: tr.cabeza < 1 ? "va" : tr.nada ? "mal" : "listo"; f: Math.floor(tr.cabeza * 10) / 10 }
        }

        // ---- la tira. Mientras se lee va de UNA pieza (22-dic, MEDIDO: con cada trozo recortado, cada cuadro costaba
        // más); los trozos, cada uno con su parte de la película y de las trazas, salen al cortarse. Las dos imágenes
        // vienen de memoria (image://analisis): nunca con «asynchronous»
        Item {
            id: cuerpo
            readonly property point meta: mov.dia && tr.q ? mov.dia.mapToItem(mov, mov.dia.centro(tr.q.i).x, mov.dia.centro(tr.q.i).y) : Qt.point(width / 2, 0)
            readonly property real v: mov.io(tr.g)
            readonly property real junto: 1 - (tr.q ? tr.q.quitado : 0) * tr.cierra      // lo que queda de ancho
            width: mov.tira; height: mov.alto
            x: mov.x0; y: mov.yPelicula
            opacity: mov.seg(tr.entra, 0, 0.4) * (1 - mov.seg(tr.g, 0.78, 1))
            transform: [
                Rotation { origin.x: 550; origin.y: 142; axis { x: 0; y: 1; z: 0 } angle: -38 * (1 - mov.oc(tr.entra)) },
                Scale { xScale: mov.mix(1, 0.028, cuerpo.v); yScale: mov.mix(1, 0.045, cuerpo.v) },
                Translate { x: (1 - mov.oc(tr.entra)) * 620 + (cuerpo.meta.x - mov.x0 - 15) * cuerpo.v
                            y: (cuerpo.meta.y - mov.yPelicula - 7) * cuerpo.v - 70 * Math.sin(Math.PI * cuerpo.v) }
            ]
            Item {
                x: (1 - cuerpo.junto) * mov.tira / 2       // lo que queda, al centro
                width: mov.tira; height: parent.height
                RectangularShadow { y: 4; width: mov.tira * cuerpo.junto; height: mov.alto - 4; radius: 8; blur: 34; spread: 2; color: "#B0000000"
                    opacity: tr.nada ? 1 - mov.seg(tr.cae, 0, 0.4) : 1; visible: opacity > 0.01 }      // (se cae entera: su sombra se va con ella)
                Item {
                    width: mov.tira; height: mov.alto; visible: !tr.cortada
                    Image { width: mov.tira; height: mov.alto; source: tr.q ? tr.q.pelicula : "" }
                    // lo que la cabeza aún no miró, a media luz
                    Rectangle { x: tr.cabeza * mov.tira; width: mov.tira - x; height: mov.alto; color: "#000000"; opacity: 0.46; visible: width > 0 }
                    // la cabeza ya llegó a su final: se sabe que no sirve, y se ve por qué (medio segundo recortado; después, solo teñido)
                    Repeater {
                        model: tr.malos
                        Item {
                            id: malo
                            required property var modelData
                            readonly property string que: modelData.que
                            readonly property real pasa: 0.15 + 0.55 * Math.min(modelData.b, 0.96)      // (cuándo pasa la cabeza por su final)
                            readonly property real s: mov.quieta ? 1 : mov.seg(tr.f, pasa, pasa + 0.15)
                            readonly property real k: 1 - s
                            readonly property bool mueve: s > 0 && s < 1 && que !== "O" && que !== "Q"
                            x: Math.round(modelData.a * mov.tira); width: Math.round(modelData.b * mov.tira) - x; height: mov.alto
                            visible: s > 0
                            Item {
                                anchors.fill: parent; clip: true; visible: malo.mueve
                                Image { width: mov.tira; height: mov.alto; source: malo.mueve && tr.q ? tr.q.pelicula : ""
                                    x: -malo.x + (malo.que === "M" ? 20 * malo.k * Math.sin(malo.s * 31) : malo.que === "S" ? -70 * malo.k * Math.sin(Math.PI * malo.s)
                                                : malo.que === "A" ? 120 * malo.k * malo.k : malo.que === "D" ? -9 * malo.k : 0)
                                    y: malo.que === "M" ? 9 * malo.k * Math.sin(malo.s * 41) : malo.que === "A" ? 34 * malo.k * malo.k * Math.cos(malo.s * 6) : malo.que === "S" || malo.que === "D" ? 0 : 60 * malo.k * malo.k }
                                Loader { active: malo.que === "D" && malo.mueve; sourceComponent: Component { Image { opacity: 0.5; width: mov.tira; height: mov.alto; x: -malo.x + 13 * malo.k; source: tr.q ? tr.q.pelicula : "" } } }
                            }
                            Rectangle { anchors.fill: parent; color: malo.que === "O" ? "#000000" : malo.que === "Q" ? "#FFFFFF" : mov.rojo
                                opacity: (malo.que === "O" ? 0.74 : malo.que === "Q" ? 0.42 + 0.5 * malo.k : 0.42) * mov.seg(malo.s, 0, 0.3) }
                        }
                    }
                }
                Item {
                    y: mov.yTraza - mov.yPelicula; width: tr.cabeza * mov.tira; height: mov.altoTraza; clip: tr.cabeza < 1
                    visible: !tr.cortada && width > 0
                    opacity: 1 - mov.seg(tr.g, 0, 0.35)
                    Image { width: mov.tira; height: mov.altoTraza; source: tr.q ? tr.q.traza : "" }
                }
                Repeater {
                    model: tr.trozos
                    Item {
                        id: trozo
                        required property var modelData
                        readonly property var p: modelData
                        readonly property int xx: Math.round(p.a * mov.tira)
                        readonly property real tarda: Math.min(0.28, 0.05 * p.n)      // uno tras otro (y todos acaban de caer)
                        readonly property real c: p.malo ? mov.seg(tr.cae, tarda, 0.72 + tarda) : 0
                        x: xx - p.corre * mov.tira * tr.cierra; width: Math.round(p.b * mov.tira) - xx; height: parent.height
                        z: p.malo ? 2 : 0
                        visible: tr.cortada && (!p.malo || c < 1)
                        Item {
                            width: parent.width; height: mov.alto
                            y: 360 * trozo.c * trozo.c; rotation: (trozo.p.n % 4 === 1 ? 1 : -1) * 15 * trozo.c
                            opacity: 1 - mov.seg(trozo.c, 0.5, 1)
                            Item {
                                anchors.fill: parent; clip: tr.trozos.length > 1     // (entera: nada que recortar)
                                Image { x: -trozo.xx; width: mov.tira; height: mov.alto; source: tr.q ? tr.q.pelicula : "" }
                                Rectangle { anchors.fill: parent; visible: trozo.p.malo; color: trozo.p.que === "O" ? "#000000" : trozo.p.que === "Q" ? "#FFFFFF" : mov.rojo
                                    opacity: trozo.p.que === "O" ? 0.74 : 0.42 }
                            }
                        }
                        Item {
                            y: mov.yTraza - mov.yPelicula + 26 * trozo.c; width: parent.width; height: mov.altoTraza; clip: tr.trozos.length > 1
                            opacity: (1 - mov.seg(trozo.c, 0, 0.6)) * (1 - mov.seg(tr.g, 0, 0.35))
                            Image { x: -trozo.xx; width: mov.tira; height: mov.altoTraza; source: tr.q ? tr.q.traza : "" }
                        }
                    }
                }
                // el porqué de cada uno, en su dibujo: cae sobre él y se va con él
                Repeater {
                    model: tr.malos
                    Rectangle {
                        required property var modelData
                        readonly property var p: modelData
                        readonly property real pasa: 0.18 + 0.55 * Math.min(p.b, 0.96)
                        readonly property real sale: mov.quieta ? 1 : mov.seg(tr.f, pasa, pasa + 0.10)
                        readonly property real tarda: Math.min(0.28, 0.05 * p.n)
                        readonly property real c: mov.seg(tr.cae, tarda, 0.72 + tarda)      // (como su trozo)
                        z: 3; width: 46; height: 46; radius: 23; color: "#F0140C0B"; border.width: 1.6; border.color: mov.rojo
                        x: (p.a + p.b) / 2 * mov.tira - p.corre * mov.tira * tr.cierra - 23; y: mov.alto / 2 - 23 + p.y + 360 * c * c; rotation: (p.n % 4 === 1 ? 1 : -1) * 15 * c
                        scale: Math.max(0, mov.ob(sale)); visible: sale > 0.01 && c < 1; opacity: 1 - mov.seg(c, 0.5, 1)
                        Image { anchors.centerIn: parent; width: 25; height: 25; source: "image://icono/" + (mov.dibujo[parent.p.que] || "x") + "/FFC9C2/15"; sourceSize: Qt.size(50, 50); smooth: true }
                    }
                }
                // donde se juntan dos trozos buenos: un destello, y queda una sola toma
                Repeater {
                    model: tr.malos
                    Item {
                        required property var modelData
                        z: 6; x: (modelData.a - modelData.corre) * mov.tira; visible: tr.pega > 0.01 && modelData.a > 0.001 && modelData.b < 0.999; opacity: tr.pega
                        RectangularShadow { x: -2; width: 4; height: mov.alto; radius: 2; blur: 30 * tr.pega; spread: 3; color: "#FFE2A0" }
                        Rectangle { x: -1; width: 2; height: mov.alto; color: "#FFF6E0" }
                    }
                }
            }
        }

        // ---- la cabeza que lee: una raya de luz
        Item {
            x: mov.x0 + tr.cabeza * mov.tira
            opacity: mov.seg(tr.f, 0.12, 0.17) * (1 - mov.seg(tr.f, 0.70, 0.75))
            visible: opacity > 0.01 && !mov.quieta
            readonly property real largo: mov.yTraza + mov.altoTraza - mov.yPelicula + 12
            RectangularShadow { x: -3; y: mov.yPelicula - 5; width: 6; height: parent.largo - 2; radius: 3; blur: 26; spread: 2; color: "#D0E2B04F" }
            Rectangle { x: -1; y: mov.yPelicula - 6; width: 2; height: parent.largo; radius: 1; color: "#FFF6E0" }
        }
    }

    onQuietaChanged: if (!quieta) (turnoA ? tiraB : tiraA).g = 1      // (vuelve el movimiento: la de antes ya no está)
    Tira { id: tiraA; turno: mov.turnoA }
    Tira { id: tiraB; turno: !mov.turnoA }
}