// (25-dic, estilo «Isla») VERTICAL: la elegida, de pie y en grande, cambiando de foto justo donde corta; las demás esperan a su lado y al
// pulsarlas toman su sitio. Debajo, todas en pequeño (blancas, las que salen). A la derecha, Boda o XV, si se usa y lo que llevan.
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
            x: i.ex(vx); y: i.ey(vy); width: van * k; height: val * k; z: turno === 0 ? 20 : 12 - Math.min(9, turno)
            property real asoma: s[5]; Behavior on asoma { enabled: v.vive; NumberAnimation { duration: 300; easing.type: Easing.OutCubic } }
            opacity: asoma * v.g(Math.min(3, turno)) * (turno === 0 ? v.cabe : 1); visible: opacity > 0.01
            IslaFoto { anchors.fill: parent; lado: 1280; fuente: carta.toma; funde: carta.funde; radio: carta.vr * k
                viva: v.vive && carta.turno === 0 && !carta.cartel; oscuro: carta.turno === 0 ? 0 : v.hay ? 0.46 : 0.68; pie: v.hay ? 1 : 0.7; base: "#19191C"; Behavior on oscuro { NumberAnimation { duration: 460 } } }
            Text { id: tiempo; visible: v.hay; x: 30 * k; y: parent.height - height - carta.alza * k
                text: v.dur(carta.o.dur); color: "white"; opacity: carta.turno === 0 ? 1 : 0.75; font { family: i.familia; pixelSize: Math.max(1, 34 * k); weight: Font.DemiBold; letterSpacing: -0.6 * k } }
            Text { x: tiempo.x + tiempo.width + 16 * k; width: 310 * k - x; anchors.baseline: tiempo.baseline; horizontalAlignment: Text.AlignRight; elide: Text.ElideRight; text: qsTr(v.titulo(carta.o)); color: "white"; opacity: v.hay && carta.turno === 0 ? 0.8 : 0; visible: opacity > 0.01; Behavior on opacity { NumberAnimation { duration: carta.turno === 0 ? 420 : 120 } }
                font { family: i.familia; pixelSize: Math.max(1, 21 * k); weight: Font.Medium } }
            Rectangle { opacity: v.hay && carta.usa ? 1 : 0; visible: opacity > 0.01; scale: 0.7 + 0.3 * opacity; Behavior on opacity { NumberAnimation { duration: 240; easing.type: Easing.OutCubic } } x: parent.width - width - 20 * k; y: 20 * k; width: 42 * k; height: width; radius: width / 2; color: "white"; antialiasing: true; IslaIcono { anchors.centerIn: parent; nombre: "ok"; tam: 24 * k; color: "black"; grosor: 2.2 } }
            MouseArea { anchors.fill: parent; enabled: v.hay; cursorShape: Qt.PointingHandCursor; onClicked: if (carta.turno === 0) v.usa(); else v.elegida = carta.o.nombre }
            Accessible.role: Accessible.Button; Accessible.name: v.titulo(o); Accessible.onPressAction: if (v.hay) v.elegida = o.nombre
        }
    }
    // ---- cómo corta, sobre la elegida
    IslaLlega { pg: v; n: 1; z: 22; x: i.ex(212); y: i.ey(664); width: 276 * k; height: 22 * k
        IslaPlantillaRegla { id: regla; anchors.fill: parent; k: v.k; baja: 9; alta: 15; bola: 10; vivo: v.vive; plantilla: v.hay ? v.pl : v.muestra } }
    IslaRedondo { x: i.ex(350) - width / 2; y: i.ey(390) - height / 2; z: 24; k: v.k; lado: 84; blanco: true; icono: "play"; opacity: v.hay && v.conEjemplo(v.pl) ? v.g(2) : 0; visible: opacity > 0.01; onClic: v.mira() }
    IslaPlantillaGesto { z: -1; x: i.ex(180); y: i.ey(100); width: 898 * k; height: 530 * k; vivo: v.activa && v.lista.length > 1; onPasa: function (n) { v.mueve(n) } }
    // con una o dos, el sitio que sobra invita a la siguiente
    Repeater { model: v.hay && v.lista.length < 3 ? 1 : 0
        IslaLlega { pg: v; n: 2; x: i.ex(548 + (v.lista.length - 1) * 274); y: i.ey(174); width: 256 * k; height: 455 * k
            Rectangle { anchors.fill: parent; radius: 50 * k; antialiasing: true; color: otra.containsMouse ? "#1E1E21" : "#141416"; Behavior on color { ColorAnimation { duration: 140 } }
                IslaIcono { anchors.centerIn: parent; nombre: "mas"; tam: 54 * k; color: "#6E6E76"; grosor: 1.5 } }
            MouseArea { id: otra; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: v.sube() } } }
    // ---- todas, en pequeño
    IslaLlega { pg: v; n: 3; x: i.ex(542); y: i.ey(642); width: 536 * k; height: 64 * k; visible: v.hay
        IslaPlantillaTira { id: fila; width: Math.min(largo, parent.width - 72 * k - (juntas.visible ? juntas.width + 12 * k : 0)); height: parent.height; k: v.k; aire: 14; esquina: 12 * k; vivo: v.vive; sobre: telefonos.count > 0 && v.idx >= 0 ? telefonos.itemAt(v.idx) : null
            Repeater { id: telefonos; model: v.lista.length
                Rectangle { id: telefono; required property int index; readonly property var o: v.lista[index] || ({}); width: 27 * k; height: 48 * k; radius: 7.5 * k; antialiasing: true; color: "#37373D"
                    Rectangle { anchors.fill: parent; radius: parent.radius; antialiasing: true; color: "white"; opacity: v.usada(telefono.o) ? 1 : 0; Behavior on opacity { NumberAnimation { duration: 240 } } }
                    MouseArea { anchors { fill: parent; margins: -6 * k } cursorShape: Qt.PointingHandCursor; onClicked: v.elegida = telefono.o.nombre }
                    Accessible.role: Accessible.Button; Accessible.name: v.titulo(o); Accessible.onPressAction: v.elegida = o.nombre } } }
        IslaBoton { x: fila.width + 8 * k; anchors.verticalCenter: parent.verticalCenter; k: v.k; familia: i.familia; icono: "mas"; tam: 25; height: 56 * k; aire: 0; gris: "white"; onClic: v.sube() }
        IslaBoton { id: juntas; visible: v.lista.length > 1; anchors { right: parent.right; verticalCenter: parent.verticalCenter } k: v.k; familia: i.familia; tam: 22; aire: 22; height: 56 * k; texto: v.todas ? qsTr("Ninguna") : qsTr("Todas"); onClic: { if (v.hay) v.elegida = v.pl.nombre; i.pide("v:todas", !v.todas) } } }

    // ---- Boda o XV, si se usa y lo que llevan
    IslaLlega { pg: v; n: 0; opacity: f * v.cabe; x: i.ex(1108); y: i.ey(104); width: 312 * k; height: 70 * k
        IslaPlantillaTipo { anchors.fill: parent; k: v.k; familia: i.familia; opciones: v.d.categorias || []; puesta: v.d.categoria || "boda"; onElige: function (cual) { if (cual !== v.d.categoria) { v.elegida = ""; i.pide("v:categoria", cual) } } } }
    IslaLlega { pg: v; n: 1; x: i.ex(1108); y: i.ey(194); width: 312 * k; height: 88 * k; visible: v.hay
        IslaBoton { anchors.fill: parent; k: v.k; familia: i.familia; tam: 32; texto: v.enUso ? qsTr("En uso") : qsTr("Usar"); icono: v.enUso ? "ok" : ""; encendido: v.enUso; gris: "white"; onClic: v.usa() } }
    IslaLlega { pg: v; n: 1; x: i.ex(1112); y: i.ey(206); width: 304 * k; height: 400 * k; visible: !v.hay && v.d.lista !== undefined
        IslaPlantillaInvita { width: parent.width; tam: 48; k: v.k; familia: i.familia; prepara: v.d.prepara || ""; vivo: v.vive; onClic: v.sube() } }
    IslaLlega { pg: v; n: 2; x: i.ex(1108); y: i.ey(302); width: 312 * k; height: 400 * k
        Column { visible: v.hay; spacing: 8 * k
            IslaPlantillaLlave { k: v.k; familia: i.familia; icono: "captions"; texto: "Captions"; si: !!v.pl.trae_captions || (v.d.captions || []).indexOf(v.pl.nombre) >= 0; fija: !!v.pl.trae_captions; onClic: i.pide("v:captions", v.pl.nombre) }
            Repeater { model: (v.d.opciones || []).length
                IslaPlantillaLlave { required property int index; readonly property var o: (v.d.opciones || [])[index] || ({}); readonly property string cualEs: o.clave + " " + o.texto
                    readonly property int tipo: /tit|t[ií]t|text/i.test(cualEs) ? 0 : /dest|bril|efec/i.test(cualEs) ? 1 : 2
                    k: v.k; familia: i.familia; icono: ["titulo", "destello", "cruce"][tipo]; texto: [qsTr("Título"), qsTr("Destellos"), qsTr("Transiciones")][tipo]; si: !!o.si; onClic: i.pide("v:opcion", { "clave": o.clave, "si": !o.si }) } } }
        // (el video de 1 min del programa, de pie: sale aunque no haya plantillas)
        IslaPlantillaLlave { y: (v.hay ? 4 : 4.7) * 74 * k; visible: v.d.vertical1min !== undefined; k: v.k; familia: i.familia; icono: "reloj"; texto: qsTr("Vertical 1 min"); si: !!v.d.vertical1min; onClic: i.pide("v:vertical1min", !v.d.vertical1min) } }
}
