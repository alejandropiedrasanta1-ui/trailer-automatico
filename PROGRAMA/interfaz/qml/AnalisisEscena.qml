// (22-dic, la persona: «mejorar las animaciones de los análisis… de ia y oído… más impactantes y con datos reales») LAS
// ESCENAS DE «ANALIZAR» E «IA Y OÍDO»: arriba, lo que se hace en ese momento (la moviola, las caras, lo que mira la IA, el
// oído, los nombres nuevos); abajo, siempre, el día con cada toma en su hora. Lee `pagina.datosAnalisis`
// (datos_analisis.py): `escena` dice cuál toca. Contrato de Trabajo.qml: `pagina`, `toca`, `ocupa` y `luz`.
import QtQuick
import QtQuick.Effects

Item {
    id: esc
    property var pagina: null
    property bool toca: false
    readonly property var d: pagina && pagina.datosAnalisis ? pagina.datosAnalisis : ({})
    readonly property string familia: pagina ? pagina.familia : "Segoe UI"
    readonly property bool quieta: typeof quieto !== "undefined" && quieto
    readonly property bool vivo: pagina !== null && pagina.vivo && toca
    readonly property string cual: d.escena || ""
    // cada parte, aparte: una `property var` avisa «cambió» aunque le pongan lo mismo, y con cada dato nuevo se volvía a
    // empezar la animación de todos los demás
    property var va: ({})
    property var x_dia: null
    property var x_tomas: null
    property var x_caras: null
    property var x_personas: null
    property var x_mural: null
    property var x_muralv: null
    property var x_muralc: null
    property var x_lupa: null
    property var x_mira: null
    property var x_miraya: null
    property var x_mirag: null
    property var x_mejor: null
    property var x_oido: null
    property var x_oidoc: null
    property var x_nombres: null
    property var x_resumen: null
    property var x_vozya: null         // (23-dic, mejoras 2822 y 2824) lo que dicen y las más bonitas
    property var x_vozg: null
    property var x_vozc: null
    property var x_gusto: null
    readonly property var partes: ["dia", "tomas", "caras", "personas", "mural", "muralv", "muralc", "lupa", "mira", "miraya", "mirag", "mejor", "oido", "oidoc", "nombres", "resumen", "vozya", "vozg", "vozc", "gusto"]
    onDChanged: reparte()
    Component.onCompleted: reparte()
    function reparte() {
        for (var i = 0; i < partes.length; i++) {
            var k = partes[i], v = d[k] === undefined ? null : d[k]
            if (va[k] !== v) { va[k] = v; esc["x_" + k] = v }
        }
    }
    readonly property var dia: x_dia && x_dia.t ? x_dia : null
    readonly property bool ocupa: cual !== "" && dia !== null
    readonly property var arriba: [pMoviola, pCaras, pMural, pMira, pMejor, pOido, pNombres, pVoz, pGusto, pDia].filter(function (p) { return p.toca && p.item })[0] || null
    readonly property string luz: arriba && arriba.item.luz ? arriba.item.luz : pMoviola.item && pMoviola.item.luz ? pMoviola.item.luz : ""
    // los avisos de la página salen abajo unos 8 s (Trabajo.qml, avisoP): mientras, la cinta sube para que no la tapen
    readonly property var av: pagina && pagina.eventos && pagina.eventos.aviso ? pagina.eventos.aviso : null
    readonly property string aviso: av && av.t ? String(av.n || 0) + "|" + av.t : ""
    property bool conAviso: false
    onAvisoChanged: if (aviso !== "") { conAviso = true; yaSeVa.restart() }
    Timer { id: yaSeVa; interval: 8300; onTriggered: esc.conAviso = false }
    opacity: toca && ocupa ? 1 : 0
    visible: opacity > 0.01
    Behavior on opacity { NumberAnimation { duration: 420; easing.type: Easing.InOutCubic } }

    // una escena de arriba: se crea cuando le toca y se suelta cuando ya se fue; entra subiendo, sale alejándose
    component Plano: Loader {
        id: plano
        property string nombre: ""
        readonly property bool toca: esc.cual === nombre
        property bool puesta: false
        // al volver del día a página entera, entra cuando la cinta ya bajó (si no, la tapaba al pasar)
        readonly property bool entra: toca && (nombre === "dia" || cinta.grande < 0.35)
        property real vis: entra && status === Loader.Ready ? 1 : 0
        // la que se va, primero; la que entra, después: a la vez se leían encimadas (23-dic; VISTO: «1.303 cuadros revisados» debajo
        // de las caras). A dónde va lo dice targetValue
        Behavior on vis { id: relevaV; enabled: esc.vivo
            SequentialAnimation {
                PauseAnimation { duration: relevaV.targetValue > 0.5 ? 200 : 0 }
                NumberAnimation { duration: relevaV.targetValue > 0.5 ? 380 : 240; easing.type: Easing.InOutQuad }
            }
        }
        width: esc.width; height: 556      // (24-dic: sin las horas ni las cámaras escritas, la cinta baja y la escena crece)
        asynchronous: true
        active: puesta || toca
        opacity: vis; visible: vis > 0.01
        scale: toca ? 0.965 + 0.035 * vis : 1.03 - 0.03 * vis
        onTocaChanged: if (toca) { suelta.stop(); puesta = true } else suelta.restart()
        Timer { id: suelta; interval: 1000; onTriggered: if (!plano.toca) plano.puesta = false }
    }

    // (los id de los planos, con «p»: dentro de cada escena `caras` o `mural` son SUS datos, no el plano)
    Plano {
        id: pMoviola
        nombre: "moviola"
        sourceComponent: Component {
            AnalisisMoviola { pagina: esc.pagina; familia: esc.familia; quieta: esc.quieta; vivo: esc.vivo && pMoviola.entra; dia: cinta; tomas: esc.x_tomas || [] }
        }
    }

    Plano {
        id: pCaras
        nombre: "caras"
        sourceComponent: Component {
            AnalisisCaras { pagina: esc.pagina; familia: esc.familia; quieta: esc.quieta; vivo: esc.vivo && pCaras.entra; dia: cinta
                caras: esc.x_caras; personas: esc.x_personas }
        }
    }

    Plano {
        id: pMural
        nombre: "mural"
        sourceComponent: Component {
            AnalisisMural { pagina: esc.pagina; familia: esc.familia; quieta: esc.quieta; vivo: esc.vivo && pMural.entra; dia: cinta
                hojas: esc.x_mural; viaje: esc.x_muralv; cifras: esc.x_muralc; lupa: esc.x_lupa }
        }
    }

    Plano {
        id: pMira
        nombre: "mira"
        sourceComponent: Component {
            AnalisisMira { pagina: esc.pagina; familia: esc.familia; quieta: esc.quieta; vivo: esc.vivo && pMira.entra; dia: cinta; mira: esc.x_mira; ya: esc.x_miraya; grande: esc.x_mirag }
        }
    }

    Plano {
        id: pMejor
        nombre: "mejor"
        sourceComponent: Component {
            AnalisisMejor { pagina: esc.pagina; familia: esc.familia; quieta: esc.quieta; vivo: esc.vivo && pMejor.entra; dia: cinta; mejor: esc.x_mejor }
        }
    }

    Plano {
        id: pOido
        nombre: "oido"
        sourceComponent: Component {
            AnalisisOido { pagina: esc.pagina; familia: esc.familia; quieta: esc.quieta; vivo: esc.vivo && pOido.entra; oido: esc.x_oido; cuentas: esc.x_oidoc }
        }
    }

    Plano {
        id: pVoz
        nombre: "voz"
        sourceComponent: Component {
            AnalisisVoz { pagina: esc.pagina; familia: esc.familia; quieta: esc.quieta; vivo: esc.vivo && pVoz.entra; dia: cinta; va: esc.x_vozya; grande: esc.x_vozg; cuentas: esc.x_vozc }
        }
    }

    Plano {
        id: pGusto
        nombre: "gusto"
        sourceComponent: Component {
            AnalisisGusto { pagina: esc.pagina; familia: esc.familia; quieta: esc.quieta; vivo: esc.vivo && pGusto.entra; dia: cinta; gusto: esc.x_gusto }
        }
    }

    Plano {
        id: pNombres
        nombre: "nombres"
        sourceComponent: Component {
            AnalisisNombres { pagina: esc.pagina; familia: esc.familia; quieta: esc.quieta; vivo: esc.vivo && pNombres.entra; dia: cinta; nombres: esc.x_nombres }
        }
    }

    Plano {
        id: pDia
        nombre: "dia"
        sourceComponent: Component {
            AnalisisResumen { pagina: esc.pagina; familia: esc.familia; quieta: esc.quieta; vivo: esc.vivo && pDia.entra; resumen: esc.x_resumen; dia: cinta; baja: cinta.baja }
        }
    }

    AnalisisDia {
        id: cinta
        pagina: esc.pagina; familia: esc.familia; vivo: esc.vivo
        dato: esc.dia
        width: esc.width; height: 140
        grande: esc.cual === "dia" ? 1 : 0
        Behavior on grande { enabled: esc.vivo; NumberAnimation { duration: 820; easing.type: Easing.InOutCubic } }
        property real aparta: esc.conAviso ? 28 : 0
        Behavior on aparta { enabled: esc.vivo; NumberAnimation { duration: 420; easing.type: Easing.InOutCubic } }
        // (24-dic) sin ninguna foto que poner debajo, el día y sus cifras a media página, no arriba del todo con el resto vacío
        readonly property var res: esc.x_resumen
        property real baja: res && !(res.suelta || []).length && !Object.keys(res.fotos || {}).some(function (k) { return res.fotos[k].length > 0 }) ? 150 : 0
        Behavior on baja { enabled: esc.vivo; NumberAnimation { duration: 700; easing.type: Easing.InOutCubic } }
        y: grande * (80 + baja) + (1 - grande) * (640 - y0 - filas * paso - (moms.length ? 15 : 3) - aparta)
        activa: esc.arriba && esc.arriba.item.tomaDe !== undefined ? esc.arriba.item.tomaDe : -1      // la toma que se está mirando
        marcas: pCaras.toca && pCaras.item ? pCaras.item.marcas : pVoz.toca && pVoz.item ? pVoz.item.marcas : []
    }
}
