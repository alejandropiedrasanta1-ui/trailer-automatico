// (22-dic) Una frase que entra palabra por palabra (cada una sube y se enciende): se acomoda UNA vez, al llegar; después solo
// cambian su opacidad y su sitio, así que ninguna palabra salta de renglón a media frase.
import QtQuick

Item {
    id: af
    property string texto: ""
    property bool vivo: true
    property string letra: "Segoe UI"
    property color tinta: "#F4F5F5"
    property int tam: 24
    property int peso: Font.Normal
    property int renglones: 3
    property bool centro: false
    property int dura: 260 + 55 * palabras.length      // ms de toda la frase
    property var palabras: []
    property real f: 1
    readonly property int hueco: Math.round(tam * 0.26)
    height: Math.min(flujo.height + hueco, renglones * Math.round(tam * 1.36))
    clip: flujo.height > height + 2
    onTextoChanged: {
        entra.stop()
        palabras = texto === "" ? [] : texto.split(" ").filter(function (p) { return p !== "" }).slice(0, 26)
        if (vivo && palabras.length) { f = 0; entra.restart() } else f = 1
    }
    NumberAnimation { id: entra; target: af; property: "f"; from: 0; to: 1; duration: af.dura }
    Flow {
        id: flujo
        width: af.centro ? Math.min(af.width, implicitWidth) : af.width
        x: af.centro ? (af.width - width) / 2 : 0
        spacing: af.hueco
        Repeater {
            model: af.palabras
            Text {
                required property int index
                required property string modelData
                readonly property real v: {
                    var n = Math.max(1, af.palabras.length), a = 0.7 * index / n
                    var x = Math.max(0, Math.min(1, (af.f - a) / 0.3))
                    return 1 - Math.pow(1 - x, 3)
                }
                text: modelData
                height: Math.round(af.tam * 1.36) - af.hueco       // el Flow pone el mismo hueco entre renglones
                opacity: v
                transform: Translate { y: 10 * (1 - v) }
                color: af.tinta; font.family: af.letra; font.pixelSize: af.tam; font.weight: af.peso
            }
        }
    }
}
