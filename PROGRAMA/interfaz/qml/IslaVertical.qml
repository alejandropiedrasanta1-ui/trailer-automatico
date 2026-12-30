// (25-dic, estilo «Isla») VERTICAL: la elegida, de pie y en grande, cambiando de foto justo donde corta; las demás esperan a su lado y al
// pulsarlas toman su sitio. Al llegar, la foto está acostada: un marco 9:16 busca a los novios y lo de los lados se cierra (`rec`). Debajo, todas en pequeño (blancas, las que salen). A la derecha, Boda o XV, si se usa y lo que llevan.
import QtQuick

IslaPagina {
    id: v
    readonly property var d: i ? i.dv || ({}) : ({})
    readonly property real k: i ? i.k : 1
    readonly property bool vive: activa && !!i && i.vivo
    readonly property var lista: d.lista || []
    readonly property bool hay: lista.length > 0
    readonly property var marcadas: d.marcadas || []
    function usada(o) { return !!o && marcadas.indexOf(o.nombre) >= 0 }
    property string elegida: ""
    readonly property int idx: { for (var j = 0; j < lista.length; j++) if (lista[j].nombre === elegida) return j; for (j = 0; j < lista.length; j++) if (usada(lista[j])) return j; return lista.length ? 0 : -1 }
    readonly property var pl: idx >= 0 ? lista[idx] : ({})
    readonly property bool enUso: hay && usada(pl)
    readonly property bool todas: { for (var j = 0; j < lista.length; j++) if (!usada(lista[j])) return false; return hay }
    // las del programa no traen video de ejemplo, y su portada es un cartel con letras: de ellas se enseñan fotos
    function automatica(o) { return o.auto !== undefined ? !!o.auto : /^autom[aá]tico\b/i.test(o.nombre || "") }
    function conEjemplo(o) { return o.ejemplo !== undefined ? !!o.ejemplo : !automatica(o) }
    function titulo(o) { var t = String(o.nombre || "").replace(/_/g, " "); if (t !== t.toUpperCase()) return t
        return t.toLowerCase().replace(/(^|\s)\S/g, function (m) { return m.toUpperCase() }).replace(/(^|\s)Xv(?=\s|$)/g, "$1XV").replace(/^Automatico(?=\s|$)/, "Automático") }
    function dur(s) { s = Math.round((s || 0) - 0.01); return Math.floor(s / 60) + ":" + ("0" + s % 60).slice(-2) }
    function mueve(n) { if (hay) elegida = lista[(idx + n + lista.length) % lista.length].nombre }
    function usa() { if (hay) { elegida = pl.nombre; i.pide("v:marcar", pl.nombre) } else sube() }
    function teclaUsa() { usa() }
    function mira() { if (hay && conEjemplo(pl)) i.pide("v:ver", pl.nombre) }
    function sube() { i.pide("v:agregar", 0) }
    property var _nombres: null
    property string _de: ""
    onListaChanged: {                            // la que acabas de subir, a la vista (no al pasar de Boda a XV)
        var antes = _de === (d.categoria || "") ? _nombres : null, nuevas = antes ? lista.filter(function (x) { return !v.automatica(x) && antes.indexOf(x.nombre) < 0 }) : []
        _de = d.categoria || ""; _nombres = d.lista === undefined ? null : lista.map(function (x) { return x.nombre }); if (nuevas.length === 1) elegida = nuevas[0].nombre
    }
    // mientras la pieza se abre, lo que toca sus esquinas espera a que quepa
    readonly property real cabe: i ? Math.max(0, Math.min(1, 1 - (i.isla.x - i.ex(150)) / (22 * k))) : 1
    // ---- las fotos: del evento o, si no, las libres que aguantan ir de pie
    IslaPlantillaLibres { id: libres }
    readonly property var fotos: i && (i.e.fotos || []).length > 2 ? i.e.fotos : libres.dePie
    readonly property var muestra: ({ "nombre": "muestra", "dur": 24, "cortes": [0.13, 0.23, 0.31, 0.375, 0.42, 0.455, 0.485, 0.57, 0.67, 0.76, 0.82, 0.88] })
    function foto(cual, corte) { return String(fotos[(cual * 2 + corte) % fotos.length]) }
    readonly property bool conFotos: !hay || automatica(pl) || !pl.portada
    Repeater { model: v.vive && v.conFotos ? 2 : 0       // las dos que siguen, ya leídas: el corte no espera
        Image { required property int index; visible: false; asynchronous: true; autoTransform: true; mipmap: true; sourceSize.width: 1280; source: v.foto(Math.max(0, v.idx), regla.n + 1 + index) } }
    // ---- al llegar, la acostada se recorta de pie: el marco busca a los novios (0,16-0,62 s) y los lados se cierran sobre él (0,62-1,2 s)
    property real rec: 1300                      // ms
    readonly property bool recorta: haceRec.running
    NumberAnimation { id: haceRec; target: v; property: "rec"; from: 0; to: 1300; duration: 1300 }
    onActivaChanged: if (activa && i && i.vivo) haceRec.restart(); else { haceRec.stop(); rec = 1300 }      // (al llegar; no al cerrarse un aviso)
    function _f(a, b) { return Math.max(0, Math.min(1, (rec - a) / (b - a))) }
    function _pasa(x) { return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(2 - 2 * x, 3) / 2 }
    readonly property real cierra: recorta ? _pasa(_f(560, 1240)) : 1
    readonly property var suCaja: i && i.novios ? i.novios(conFotos ? foto(Math.max(0, idx), 0) : String(pl.portada || "")) : null
    property real donde: suCaja ? suCaja[0] + suCaja[2] / 2 : 0.5; Behavior on donde { enabled: v.recorta; NumberAnimation { duration: 420; easing.type: Easing.InOutCubic } }
    readonly property real marcoA: Math.max(0, Math.min(558, donde * 898 - 170))          // dónde cae el marco en la acostada (898 de ancho)
    readonly property real marcoX: marcoA + (marcoA > 279 ? -1 : 1) * 210 * (1 - (1 - Math.pow(1 - _f(150, 640), 4)))
    // ---- dónde va cada una según su turno: 0 = la elegida; 1 y 2 = las que esperan; las demás, escondidas al lado que les toca
    function sitio(turno, n) {
        if (turno === 0) return [180, 100, 340, 604, 64, 1]
        if (turno < 3) return [548 + (turno - 1) * 274, 174, 256, 455, 50, 1]
        return turno > (n + 1) / 2 ? [92, 222, 190, 338, 42, 0] : [880, 236, 186, 331, 42, 0] }      // (sale de detrás de la última)
    Repeater {
        model: v.hay ? v.lista.length : 3        // (sin ninguna, tres de muestra)
        Item {
            id: carta; required property int index
            readonly property var o: v.lista[index] || ({})
            readonly property int cuantas: v.hay ? v.lista.length : 3
            readonly property int turno: (index - Math.max(0, v.idx) + cuantas) % cuantas
            readonly property bool usa: v.usada(o)
            readonly property bool cartel: v.hay && !!o.portada && !v.automatica(o)
            readonly property var s: v.sitio(turno, cuantas)
            property bool cerca: false           // se lee cuando le va a tocar
            property string toma: ""
            property int funde: 420
            function _pinta() {
                if (!v || !regla) return         // (llega tarde: la carta ya no está)
                if (turno < 4 || turno === cuantas - 1) cerca = true
                if (!cerca) return
                var x = cartel ? String(o.portada) : v.foto(index, turno === 0 ? regla.n : 0)
                if (x !== toma) { funde = turno === 0 && regla.n > 0 ? 90 : 460; toma = x }
            }
            onTurnoChanged: Qt.callLater(_pinta)
            onOChanged: Qt.callLater(_pinta)
            Component.onCompleted: _pinta()
            Connections { target: v; function onFotosChanged() { Qt.callLater(carta._pinta) } }
            Connections { target: regla; enabled: carta.turno === 0; function onNChanged() { Qt.callLater(carta._pinta) } }
            // (viaja en las medidas de Isla, 1600×900: al estirar la ventana va pegada a ella)
            property real vx: s[0]; Behavior on vx { enabled: v.vive; NumberAnimation { duration: 700; easing.type: Easing.OutQuint } }
            property real vy: s[1]; Behavior on vy { enabled: v.vive; NumberAnimation { duration: 700; easing.type: Easing.OutQuint } }
            property real van: s[2]; Behavior on van { enabled: v.vive; NumberAnimation { duration: 700; easing.type: Easing.OutQuint } }
            property real val: s[3]; Behavior on val { enabled: v.vive; NumberAnimation { duration: 700; easing.type: Easing.OutQuint } }
            property real vr: s[4]; Behavior on vr { enabled: v.vive; NumberAnimation { duration: 700; easing.type: Easing.OutQuint } }
            property real alza: turno === 0 ? 48 : 20; Behavior on alza { enabled: v.vive; NumberAnimation { duration: 700; easing.type: Easing.OutQuint } }
            readonly property bool abierta: turno === 0 && v.recorta
            x: i.ex(vx); y: i.ey(vy); width: (abierta ? 898 + (340 - 898) * v.cierra : van) * k; height: val * k; z: turno === 0 ? 20 : 12 - Math.min(9, turno)
            property real asoma: s[5]; Behavior on asoma { enabled: v.vive; NumberAnimation { duration: 300; easing.type: Easing.OutCubic } }
            opacity: asoma * (turno === 0 ? Math.max(v.g(0), v.recorta ? Math.min(1, v.rec / 90) : 0) * v.cabe : v.g(Math.min(3, turno)) * (v.recorta ? v._f(900 + 80 * Math.min(2, turno), 1240) : 1)); visible: opacity > 0.01
            IslaFoto { anchors.fill: parent; lado: 1280; fuente: carta.toma; funde: carta.funde; radio: carta.vr * k
                donde: i.novios; viva: v.vive && carta.turno === 0 && !carta.cartel && !v.recorta; oscuro: carta.turno === 0 ? 0 : v.hay ? 0.46 : 0.68; pie: v.hay ? 1 : 0.7; base: "#19191C"; Behavior on oscuro { NumberAnimation { duration: 460 } } }
            // el marco 9:16 que busca a los novios, y lo que se queda fuera
            Item { visible: carta.abierta && v.rec > 90; anchors.fill: parent; z: 1
                readonly property real corre: Math.max(0, Math.min(898 - carta.width / k, v.donde * 898 - carta.width / k / 2))
                readonly property real mx: (v.marcoX * (1 - v.cierra) + v.marcoA * v.cierra - corre) * k
                Rectangle { width: Math.max(0, parent.mx); height: parent.height; color: "black"; opacity: 0.58 * v._f(150, 420) }
                Rectangle { x: parent.mx + 340 * k; width: Math.max(0, parent.width - x); height: parent.height; color: "black"; opacity: 0.58 * v._f(150, 420) }
                Rectangle { x: parent.mx; width: 340 * k; height: parent.height; radius: 70 * k; antialiasing: true; color: "transparent"; border { width: Math.max(1.5, 3.4 * k); color: "white" } opacity: v._f(120, 300) * (1 - v._f(1120, 1290)) } }
            Text { id: tiempo; visible: v.hay; x: 30 * k; y: parent.height - height - carta.alza * k
                text: v.dur(carta.o.dur); color: "white"; opacity: (carta.turno === 0 ? v._f(1080, 1290) : 0.8); font { family: i.familia; pixelSize: Math.max(1, 32 * k); weight: Font.DemiBold; letterSpacing: -0.6 * k } }
            Text { x: tiempo.x + tiempo.width + 16 * k; width: 310 * k - x; anchors.baseline: tiempo.baseline; horizontalAlignment: Text.AlignRight; elide: Text.ElideRight; text: qsTr(v.titulo(carta.o)); color: "white"; opacity: v.hay && carta.turno === 0 && !v.recorta ? 0.86 : 0; visible: opacity > 0.01 && !v.recorta; Behavior on opacity { NumberAnimation { duration: carta.turno === 0 ? 420 : 120 } }
                font { family: i.familia; pixelSize: Math.max(1, 22 * k); weight: Font.Medium } }
            Rectangle { opacity: v.hay && carta.usa && !carta.abierta ? 1 : 0; visible: opacity > 0.01; scale: 0.7 + 0.3 * opacity; Behavior on opacity { NumberAnimation { duration: 240; easing.type: Easing.OutCubic } } x: parent.width - width - 20 * k; y: 20 * k; width: 42 * k; height: width; radius: width / 2; color: "white"; antialiasing: true; IslaIcono { anchors.centerIn: parent; nombre: "ok"; tam: 24 * k; color: "black"; grosor: 2.2 } }
            MouseArea { anchors.fill: parent; enabled: v.hay; cursorShape: Qt.PointingHandCursor; onClicked: if (carta.turno === 0) v.usa(); else v.elegida = carta.o.nombre }
            Accessible.ignored: true             // (para el teclado y el lector, cada una es su teléfono de abajo: hacen lo mismo, y salía dos veces)
        }
    }
    // ---- (29-dic, mejora 3280) al ponerla en uso, una luz le da la vuelta desde abajo
    property string _mirada: ""
    readonly property string _cual: String(pl.nombre || "")
    on_CualChanged: Qt.callLater(function () { if (v) v._mirada = v._cual })
    onEnUsoChanged: if (enUso && vive && !recorta && _mirada === _cual && _cual !== "") { filoV.da(); barreV.da(280) }
    Item { x: i.ex(180); y: i.ey(100); width: 340 * k; height: 604 * k; z: 23
        Item { anchors.fill: parent; anchors.margins: 18 * k; Barrido { id: barreV; anchors.fill: parent; vivo: v.vive; luz: "white"; fuerza: 0.26 } }
        Filo { id: filoV; anchors.fill: parent; radio: 64 * k; vivo: v.vive; uno: "white"; dos: "white"; linea: Math.max(2, 3.4 * k) } }
    // ---- cómo corta, sobre la elegida
    IslaLlega { pg: v; n: 1; z: 22; opacity: f * v._f(1080, 1290); x: i.ex(212); y: i.ey(664); width: 276 * k; height: 22 * k
        IslaPlantillaRegla { id: regla; anchors.fill: parent; k: v.k; baja: 9; alta: 15; bola: 10; vivo: v.vive; plantilla: v.hay ? v.pl : v.muestra } }
    IslaRedondo { x: i.ex(350) - width / 2; y: i.ey(390) - height / 2; z: 24; k: v.k; lado: 84; blanco: true; icono: "play"; opacity: v.hay && v.conEjemplo(v.pl) ? v.g(2) * v._f(1050, 1290) : 0; visible: opacity > 0.01; onClic: v.mira() }
    IslaPlantillaGesto { z: -1; x: i.ex(180); y: i.ey(100); width: 898 * k; height: 530 * k; vivo: v.activa && v.lista.length > 1; onPasa: function (n) { v.mueve(n) } }
    // con una o dos, el sitio que sobra invita a la siguiente
    Repeater { model: v.hay && v.lista.length < 3 ? 1 : 0
        IslaLlega { pg: v; n: 2; x: i.ex(548 + (v.lista.length - 1) * 274); y: i.ey(174); width: 256 * k; height: 455 * k
            Rectangle { anchors.fill: parent; radius: 50 * k; antialiasing: true; color: otra.containsMouse ? "#1E1E21" : "#141416"; Behavior on color { ColorAnimation { duration: 140 } }
                IslaIcono { anchors.centerIn: parent; nombre: "mas"; tam: 54 * k; color: otra.containsMouse ? "white" : "#7A7A82"; grosor: 1.5 } }
            Accessible.role: Accessible.Button; Accessible.name: qsTr("Elegir video"); Accessible.onPressAction: v.sube()
            MouseArea { id: otra; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: v.sube() } } }
    // ---- todas, en pequeño
    IslaLlega { pg: v; n: 3; opacity: f * v._f(1000, 1240); x: i.ex(542); y: i.ey(642); width: 536 * k; height: 64 * k; visible: v.hay
        IslaPlantillaTira { id: fila; width: Math.min(largo, parent.width - 72 * k - (juntas.visible ? juntas.width + 12 * k : 0)); height: parent.height; k: v.k; aire: 14; esquina: 12 * k; vivo: v.vive; sobre: telefonos.count > 0 && v.idx >= 0 ? telefonos.itemAt(v.idx) : null
            Repeater { id: telefonos; model: v.lista.length
                Rectangle { id: telefono; required property int index; readonly property var o: v.lista[index] || ({}); width: 27 * k; height: 48 * k; radius: 7.5 * k; antialiasing: true; color: "#37373D"
                    Rectangle { anchors.fill: parent; radius: parent.radius; antialiasing: true; color: "white"; opacity: v.usada(telefono.o) ? 1 : 0; Behavior on opacity { NumberAnimation { duration: 240 } } }
                    MouseArea { anchors { fill: parent; margins: -6 * k } cursorShape: Qt.PointingHandCursor; onClicked: v.elegida = telefono.o.nombre }
                    Accessible.role: Accessible.Button; Accessible.name: qsTr(v.titulo(o)); Accessible.onPressAction: v.elegida = o.nombre } } }
        IslaBoton { x: fila.width + 8 * k; anchors.verticalCenter: parent.verticalCenter; k: v.k; familia: i.familia; icono: "mas"; tam: 25; height: 56 * k; aire: 0; gris: "white"; onClic: v.sube() }
        IslaBoton { id: juntas; visible: v.lista.length > 1; anchors { right: parent.right; verticalCenter: parent.verticalCenter } k: v.k; familia: i.familia; tam: 22; aire: 22; height: 56 * k; texto: v.todas ? qsTr("Ninguna") : qsTr("Todas"); onClic: { if (v.hay) v.elegida = v.pl.nombre; i.pide("v:todas", !v.todas) } } }

    // ---- Boda o XV, si se usa y lo que llevan
    IslaLlega { pg: v; n: 0; opacity: f * v.cabe; x: i.ex(1108); y: i.ey(104); width: 312 * k; height: 70 * k
        IslaPlantillaTipo { anchors.fill: parent; k: v.k; familia: i.familia; opciones: v.d.categorias || []; puesta: v.d.categoria || "boda"; onElige: function (cual) { if (cual !== v.d.categoria) { v.elegida = ""; i.pide("v:categoria", cual) } } } }
    IslaLlega { pg: v; n: 1; x: i.ex(1108); y: i.ey(194); width: 312 * k; height: 88 * k; visible: v.hay
        IslaBoton { anchors.fill: parent; k: v.k; familia: i.familia; tam: 32; texto: v.enUso ? qsTr("En uso") : qsTr("Usar"); icono: v.enUso ? "ok" : ""; encendido: v.enUso; gris: "white"; onClic: v.usa() } }
    IslaLlega { pg: v; n: 1; x: i.ex(1112); y: i.ey(206); width: 304 * k; height: 400 * k; visible: !v.hay && v.d.lista !== undefined
        IslaPlantillaInvita { width: parent.width; tam: 48; k: v.k; familia: i.familia; prepara: v.d.prepara || ""; vivo: v.vive; onClic: v.sube() } }
    IslaLlega { pg: v; n: 2; x: i.ex(1108); y: i.ey(298); width: 312 * k; height: 400 * k
        Column { id: suyas; visible: v.hay; spacing: 6 * k
            IslaPlantillaLlave { k: v.k; familia: i.familia; icono: "captions"; texto: "Captions"; si: !!v.pl.trae_captions || (v.d.captions || []).indexOf(v.pl.nombre) >= 0; fija: !!v.pl.trae_captions; onClic: i.pide("v:captions", v.pl.nombre) }
            Repeater { model: (v.d.opciones || []).length
                IslaPlantillaLlave { required property int index; readonly property var o: (v.d.opciones || [])[index] || ({}); readonly property string cualEs: o.clave + " " + o.texto
                    readonly property int tipo: /tit|t[ií]t|text/i.test(cualEs) ? 0 : /dest|bril|efec/i.test(cualEs) ? 1 : 2
                    k: v.k; familia: i.familia; icono: ["titulo", "destello", "cruce"][tipo]; texto: [qsTr("Título"), qsTr("Destellos"), qsTr("Transiciones")][tipo]; si: !!o.si; onClic: i.pide("v:opcion", { "clave": o.clave, "si": !o.si }) } } }
        // (el video de 1 min del programa, de pie: no es de esta plantilla y sale aunque no haya ninguna; por eso va aparte)
        Rectangle { visible: v.hay && v.d.vertical1min !== undefined; x: 18 * k; y: suyas.height + 11 * k; width: 280 * k; height: Math.max(1, 2 * k); radius: height / 2; color: "#1E1E21" }
        IslaPlantillaLlave { y: v.hay ? suyas.height + 24 * k : 348 * k; visible: v.d.vertical1min !== undefined; k: v.k; familia: i.familia; icono: "reloj"; texto: qsTr("Vertical 1 min"); si: !!v.d.vertical1min; onClic: i.pide("v:vertical1min", !v.d.vertical1min) } }
}
