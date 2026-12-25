// (25-dic, estilo «Isla») SE ESTÁ ABRIENDO (DaVinci, el proyecto, el material): el diafragma de una cámara gira y se abre despacio sobre una foto del
// evento, se cierra y se abre en otra. Un gesto cada varios segundos: entre uno y otro no se mueve nada.
import QtQuick

IslaEscena {
    id: r
    readonly property var fotos: p ? p.delEvento : []
    readonly property real dura: 9400
    property int n: p ? p.vuelta : 0
    property real abre: 0
    property real giro: 0
    property bool abierto: false
    readonly property string fuente: fotos.length ? String(fotos[n % fotos.length]) : ""
    Component.onCompleted: if (quieta) abre = 0.94
    SequentialAnimation {
        running: r.vivo && !r.quieta; loops: Animation.Infinite
        ParallelAnimation {
            NumberAnimation { target: r; property: "abre"; from: 0; to: 0.94; duration: 2300; easing.type: Easing.InOutCubic }
            NumberAnimation { target: r; property: "giro"; from: -0.9; to: 0.25; duration: 2300; easing.type: Easing.InOutCubic } }
        PauseAnimation { duration: 1500 }
        ParallelAnimation {
            NumberAnimation { target: r; property: "abre"; to: 0; duration: 900; easing.type: Easing.InOutCubic }
            NumberAnimation { target: r; property: "giro"; to: -0.9; duration: 900; easing.type: Easing.InOutCubic } }
        ScriptAction { script: r.n++ }
        PauseAnimation { duration: 120 }
    }
    Image { id: im; visible: false; mipmap: true; autoTransform: true; source: r.fuente; sourceSize.width: 900 }
    ShaderEffect {
        property var a: im
        width: 400 * r.k; height: width; anchors.centerIn: parent
        readonly property real abre: r.abre
        readonly property real giro: r.giro
        readonly property real grosor: Math.max(1.4, 2.4 * r.k)
        readonly property real hay: im.status === Image.Ready ? 1 : 0
        readonly property real hojas: 1
        readonly property vector4d ra: { var iw = Math.max(1, im.implicitWidth), ih = Math.max(1, im.implicitHeight), l = Math.min(iw, ih) * (1.0 - 0.10 * r.abre), w = l / iw, h = l / ih; return Qt.vector4d((1 - w) / 2, Math.max(0, Math.min(1 - h, 0.44 - h / 2)), w, h) }
        fragmentShader: "isla_iris.frag.qsb"
    }
}
