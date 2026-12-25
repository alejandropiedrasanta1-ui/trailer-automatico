// (25-dic, estilo «Isla») RENDERIZANDO: la imagen se hace cuadro a cuadro. Lo que ya salió, entero; el que sale ahora se llena; los que faltan, solo su filo
// (isla_revela.frag). Arriba, los videos que son: el que ya está, lleno. Solo se mueve cuando avanza. (datosArmado.render y .fotos)
import QtQuick

IslaEscena {
    id: r
    readonly property real dura: 12000
    readonly property string fuente: p ? p.toma : ""
    // (DaVinci tiene la tarjeta llena: el avance no se pinta a cada tanto por ciento, sino de un gesto cada cuatro segundos)
    readonly property real va: p ? Math.max(0, Math.min(1, (p.da.render || {}).p || 0)) : 0
    property real f: 0
    Behavior on f { enabled: r.vivo; NumberAnimation { duration: 1100; easing.type: Easing.InOutQuad } }
    onVaChanged: if (quieta || va < f || va >= 1) f = va
    Timer { interval: 4000; repeat: true; running: r.vivo; onTriggered: r.f = r.va }
    property real entra: quieta ? 1 : 0
    Component.onCompleted: { f = va; if (!quieta) llega.start() }
    NumberAnimation { id: llega; target: r; property: "entra"; from: 0; to: 1; duration: 1500; easing.type: Easing.OutCubic; paused: running && !r.vivo }
    IslaEscenaFoto { id: fo; visible: false; width: r.width; height: r.height; fuente: r.fuente; funde: r.quieta ? 0 : 700 }
    ShaderEffect {
        anchors.fill: parent
        readonly property var _im: fo.imagenes
        property var a: _im[0]
        property var b: _im[1]
        readonly property real radio: 74 * r.k
        readonly property real chico: 15 * r.k
        readonly property real hueco: 9 * r.k
        readonly property real grosor: Math.max(1.4, 2 * r.k)
        readonly property real n: 12
        readonly property real f: r.f
        readonly property real entra: r.entra
        readonly property real mezcla: fo.mezcla
        readonly property real hayA: _im[0].status === Image.Ready ? 1 : 0
        readonly property real hayB: _im[1].status === Image.Ready ? 1 : 0
        readonly property vector4d ra: fo._trozo(_im[0])
        readonly property vector4d rb: fo._trozo(_im[1])
        fragmentShader: "isla_revela.frag.qsb"
    }
    // ---- los videos que son
    Row {
        x: 30 * r.k; y: 30 * r.k; spacing: 9 * r.k; visible: (r.p ? r.p.videos : []).length > 1
        Repeater { model: r.p ? r.p.videos.length : 0
            Rectangle { id: v; required property int index; readonly property var modelData: (r.p ? r.p.videos : [])[index] || ({ v: false, s: "" }); readonly property real lleno: modelData.s === "ya" ? 1 : modelData.s === "va" ? r.f : 0
                width: (modelData.v ? 18 : 40) * r.k; height: (modelData.v ? 32 : 24) * r.k; anchors.verticalCenter: parent ? parent.verticalCenter : undefined; radius: 6 * r.k; antialiasing: true; color: "#A6101012"; border { width: Math.max(1.4, 2 * r.k); color: "white" }
                Rectangle { x: 4.5 * r.k; y: x; height: parent.height - 2 * y; width: Math.max(0, (parent.width - 2 * x) * v.lleno); radius: 2.5 * r.k; antialiasing: true; color: "white" } } }
    }
}
