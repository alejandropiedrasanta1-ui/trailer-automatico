// (25-dic, estilo «Isla») HORIZONTAL: fotos que cambian justo donde corta la plantilla, lo que dura, si se usa y lo que lleva. Las demás, en
// fila; «+», un video que te guste (su largo decide si es de tráiler o de video largo). La foto la pinta Isla.qml: `portada` y `funde`. Al llegar
// y al escoger otra intro u otro final, la foto lo HACE (IslaMotionIntro).
import QtQuick

IslaPagina {
    id: h
    readonly property var d: i ? i.dh || ({}) : ({})
    readonly property real k: i ? i.k : 1
    readonly property bool vive: activa && !!i && i.vivo
    // ---- todas: las del programa y después las tuyas, por lo que duran
    readonly property var lista: {
        var r = (d.propias || []).map(function (x) { return Object.assign({ que: "plantilla_propia" }, x) }).concat((d.largas || []).map(function (x) { return Object.assign({ que: "plantilla_larga" }, x) }))
        r.forEach(function (x, j) { x.orden = (x.auto === false ? 100000 : 0) + (x.dur || 0) + j / 1000 })
        return r.sort(function (a, b) { return a.orden - b.orden })
    }
    readonly property bool hay: lista.length > 0
    property string elegida: ""
    readonly property int idx: { for (var j = 0; j < lista.length; j++) if (lista[j].nombre === elegida) return j; for (j = 0; j < lista.length; j++) if (lista[j].marcada) return j; return lista.length ? 0 : -1 }
    readonly property var pl: idx >= 0 ? lista[idx] : ({})
    function dur(s) { var m = Math.round(s / 60); return Math.abs(s - 60 * m) <= 3 && m > 0 ? String(m) : Math.floor(s / 60) + ":" + ("0" + Math.round(s) % 60).slice(-2) }
    function mueve(n) { if (hay) elegida = lista[(idx + n + lista.length) % lista.length].nombre }
    function usa() { if (hay) { elegida = pl.nombre; i.pide("h:" + pl.que, pl.nombre) } else sube() }
    function teclaUsa() { if (!hay || !pl.marcada) usa() }      // (Enter la pone; quitarla, solo con su botón)
    function mira() { if (hay && pl.ejemplo) i.pide("h:ver_propia", pl.nombre) }
    function sube() { i.pide("h:agregar_plantilla", 0) }
    property var _nombres: null
    onListaChanged: {                            // la que acabas de subir, a la vista
        var antes = _nombres, nuevas = antes ? lista.filter(function (x) { return x.auto === false && antes.indexOf(x.nombre) < 0 }) : []
        _nombres = d.propias === undefined ? null : lista.map(function (x) { return x.nombre }); if (nuevas.length === 1) elegida = nuevas[0].nombre
    }
    // ---- lo que se ve: las fotos del evento (o las libres), una por corte; las que subió la persona, con su portada
    IslaPlantillaLibres { id: libres }
    readonly property var muestra: ({ "nombre": "muestra", "dur": 24, "cortes": [0.13, 0.23, 0.31, 0.375, 0.42, 0.455, 0.485, 0.57, 0.67, 0.76, 0.82, 0.88] })
    readonly property var fotos: i && (i.e.fotos || []).length > 2 ? i.e.fotos : libres.lista
    readonly property bool suya: pl.auto === false && !!pl.portada
    function foto(j) { return String(fotos[(Math.max(0, idx) * 3 + j) % fotos.length]) }
    property string portada: ""
    property int funde: 520                      // ms: un corte es un corte; al elegir otra, se funde
    function _pinta() { var x = suya ? String(pl.portada) : foto(regla.n); if (x !== portada) { funde = regla.n > 0 ? 90 : 520; portada = x } }
    onPlChanged: Qt.callLater(_pinta)
    onFotosChanged: Qt.callLater(_pinta)
    Component.onCompleted: _pinta()
    Connections { target: regla; function onNChanged() { Qt.callLater(h._pinta) } }
    Repeater { model: h.vive && !h.suya ? 2 : 0      // las dos que siguen, ya leídas: el corte no espera
        Image { required property int index; visible: false; asynchronous: true; autoTransform: true; mipmap: true; sourceSize.width: 1100; source: h.foto(regla.n + 1 + index) } }
    IslaPlantillaGesto { z: -1; x: i.ex(180); y: i.ey(100); width: 832 * k; height: 468 * k; vivo: h.activa && h.lista.length > 1; onPasa: function (n) { h.mueve(n) } }
    IslaRedondo { x: i.ex(596) - width / 2; y: i.ey(334) - height / 2; k: h.k; lado: 92; blanco: true; icono: "play"; z: 2; opacity: h.hay && h.pl.ejemplo && !hace.va ? h.g(2) : 0; visible: opacity > 0.01; onClic: h.mira() }

    // ---- la intro y el final, hechos con las fotos
    readonly property string intro: String((d.intros || [])[d.intro] || "")
    readonly property string cierre: String(d.final_nombre || "")
    property bool _vista: false                  // la intro se enseña sola la primera vez que se llega
    property string _que: ""
    IslaMotionIntro { id: hace; donde: i.novios; x: i.ex(180); y: i.ey(100); width: 832 * k; height: 468 * k; k: h.k; fotos: { var r = [], j; if (!h.vive || !h.hay) return r; for (j = 7; j >= 0; j--) r.push(j === 0 && h.suya ? String(h.pl.portada) : h.foto(j)); return r } }
    readonly property bool tapa: hace.tapa       // (Isla.qml: mientras, la foto grande no se pinta debajo)
    Timer { id: turnoIntro; interval: 950; onTriggered: if (h.vive && h.hay) hace.haz(h._que === "Como la intro" ? h.intro : h._que) }
    function _haz(q, ms) { if (!vive || !q) return; _que = q; turnoIntro.interval = ms; turnoIntro.restart() }
    onIntroChanged: if (_vista) _haz(intro, 420)
    onCierreChanged: if (_vista) _haz(cierre, 420)
    onViveChanged: { if (!vive) { hace.calla(); turnoIntro.stop() } else if (!_vista && intro !== "") { _vista = true; _haz(intro, 1000) } }
    onElegidaChanged: hace.calla()

    // ---- (29-dic, mejora 3280) al ponerla en uso, una luz le da la vuelta a la foto desde abajo
    readonly property bool enUso: hay && !!pl.marcada
    property string _mirada: ""
    readonly property string _cual: String(pl.nombre || "")
    on_CualChanged: Qt.callLater(function () { if (h) h._mirada = h._cual })
    onEnUsoChanged: if (enUso && vive && _mirada === _cual && _cual !== "") { filoH.da(); barreH.da(280) }
    Item { x: i.ex(180); y: i.ey(100); width: 832 * k; height: 468 * k; z: 3
        Item { anchors.fill: parent; anchors.margins: 20 * k; Barrido { id: barreH; anchors.fill: parent; vivo: h.vive; luz: "white"; fuerza: 0.26 } }
        Filo { id: filoH; anchors.fill: parent; radio: 70 * k; vivo: h.vive; uno: "white"; dos: "white"; linea: Math.max(2, 3.4 * k) } }

    // ---- cuánto dura, cómo se llama y si se usa
    IslaLlega { pg: h; n: 0; x: i.ex(1050); y: i.ey(92); width: 378 * k; height: 143 * k; visible: h.hay
        IslaPlantillaCifra { anchors.verticalCenter: parent.verticalCenter; width: parent.width; k: h.k; familia: i.familia; tam: 132; rueda: h.vive; valor: h.hay ? h.dur(h.pl.dur || 0) : ""; unidad: valor.indexOf(":") < 0 ? "min" : "" } }
    IslaLlega { pg: h; n: 1; x: i.ex(1058); y: i.ey(236); width: 364 * k; height: 34 * k; visible: h.hay
        Text { anchors.fill: parent; verticalAlignment: Text.AlignVCenter; text: qsTr(h.pl.titulo || h.pl.nombre || ""); elide: Text.ElideRight; color: "#9A9AA1"; font { family: i.familia; pixelSize: Math.max(1, 26 * k); weight: Font.Medium } } }
    IslaLlega { pg: h; n: 1; x: i.ex(1056); y: i.ey(294); width: 366 * k; height: 84 * k; visible: h.hay
        IslaBoton { anchors.fill: parent; k: h.k; familia: i.familia; tam: 32; texto: h.pl.marcada ? qsTr("En uso") : qsTr("Usar"); icono: h.pl.marcada ? "ok" : ""; encendido: !!h.pl.marcada; gris: "white"; onClic: h.usa() } }
    // ---- lo que lleva: lo que se enciende y lo que se escoge (los nombres llegan de Python: qsTr(valor) los traduce igual)
    IslaLlega { pg: h; n: 2; x: i.ex(1056); y: i.ey(394); width: 366 * k; height: 288 * k; visible: h.hay
        Column { spacing: 6 * k
            IslaPlantillaLlave { width: 366 * k; k: h.k; familia: i.familia; icono: "captions"; texto: "Captions"; fija: !!h.pl.trae_captions; apagada: !fija && h.pl.captions_ok === false; si: !apagada && (fija || (h.d.captions || []).indexOf(h.pl.nombre) >= 0); onClic: i.pide("h:captions", h.pl.nombre) }
            IslaPlantillaLlave { width: 366 * k; k: h.k; familia: i.familia; icono: "cruz"; texto: qsTr("Cristiana"); si: !!h.d.cristiana; onClic: i.pide("h:cristiana", !h.d.cristiana) }
            IslaPlantillaLlave { width: 366 * k; k: h.k; familia: i.familia; icono: "foto"; abre: true; texto: qsTr("Intro"); valor: qsTr(h.intro); onClic: i.pide("h:mas_intros", 0) }
            IslaPlantillaLlave { width: 366 * k; k: h.k; familia: i.familia; icono: "final"; abre: true; visible: h.cierre !== ""; texto: qsTr("Final"); valor: qsTr(h.cierre); onClic: i.pide("h:mas_finales", 0) } } }
    IslaLlega { pg: h; n: 1; x: i.ex(1056); y: i.ey(118); width: 366 * k; height: 432 * k; visible: !h.hay && h.d.propias !== undefined
        IslaPlantillaInvita { anchors.verticalCenter: parent.verticalCenter; width: parent.width; k: h.k; familia: i.familia; prepara: h.d.prepara || ""; vivo: h.vive; onClic: h.sube() } }

    // ---- cómo corta (el video empieza por la intro: mientras la hace, el punto espera en el principio)
    IslaLlega { pg: h; n: 3; x: i.ex(204); y: i.ey(588); width: 784 * k; height: 34 * k
        IslaPlantillaRegla { id: regla; anchors.fill: parent; k: h.k; vivo: h.vive && !hace.ocupada && !turnoIntro.running; plantilla: h.hay ? h.pl : h.muestra } }
    // ---- todas, debajo de la foto (con el borde de la regla)
    IslaLlega { pg: h; n: 4; x: i.ex(196); y: i.ey(630); width: 816 * k; height: 84 * k; visible: h.hay
        IslaPlantillaTira { id: fila; width: Math.min(largo, parent.width - 80 * k); height: parent.height; k: h.k; vivo: h.vive; sobre: pastillas.count > 0 && h.idx >= 0 ? pastillas.itemAt(h.idx) : null
            Repeater { id: pastillas; model: h.lista.length
                IslaPlantillaPastilla { required property int index; readonly property var o: h.lista[index] || ({}); k: h.k; familia: i.familia; texto: h.dur(o.dur || 0); cara: o.auto === false ? o.portada || "" : ""; encendido: !!o.marcada; onClic: h.elegida = o.nombre } } }
        IslaBoton { x: fila.width + 6 * k; anchors.verticalCenter: parent.verticalCenter; k: h.k; familia: i.familia; icono: "mas"; tam: 28; height: 68 * k; aire: 0; gris: "white"; onClic: h.sube() } }
}
