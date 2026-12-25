// (25-dic, estilo «Isla») EL JUEZ mira cada cuadro antes de armar: un aro se cierra con su nota rodando y deja su sello; al que no sirve se le va el
// color. (datosArmado.cuadros: su imagen, su nota y por qué no)
import QtQuick

IslaEscena {
    id: j
    readonly property var d: p ? p.cuadro : ({}) // {id, u: imagen, nota: 1-10, mal, icono: por qué no}
    readonly property real dura: 7000
    property real malo: 0
    property string _de: ""
    function _pon() { if (_de === String(d.id)) return; _de = String(d.id); cae.stop(); malo = 0; if (d.mal) { if (quieta) malo = 1; else cae.start() } }
    onDChanged: _pon()
    Component.onCompleted: _pon()
    SequentialAnimation { id: cae; paused: running && !j.vivo; PauseAnimation { duration: 1250 } NumberAnimation { target: j; property: "malo"; from: 0; to: 1; duration: 520; easing.type: Easing.InOutQuad } }
    IslaEscenaFoto { anchors.fill: parent; radio: 74 * j.k; fuente: String(j.d.u || ""); enfoca: true; funde: j.quieta ? 0 : 420; gris: j.malo; oscuro: 0.42 * j.malo; pie: 0.8 }
    IslaEscenaNota { visible: !!j.d.id && opacity > 0.01; k: j.k; lado: 138; familia: j.letra; nota: j.d.nota || 0; sello: j.d.mal ? "x" : "ok"; cuenta: j.d.id || 0; quieta: j.quieta; vivo: j.vivo; x: 30 * j.k; y: j.height - height - 30 * j.k }
    Rectangle { visible: opacity > 0.01; opacity: j.d.icono ? j.malo : 0; x: 186 * j.k; y: j.height - 30 * j.k - 138 * j.k / 2 - height / 2; width: 78 * j.k; height: width; radius: width / 2; antialiasing: true; color: "#D9101012"; scale: 0.8 + 0.2 * j.malo
        IslaEscenaIcono { anchors.centerIn: parent; nombre: j.p ? j.p.dibujo(j.d.icono) : ""; tam: 38 * j.k; dibuja: j.malo } }
}
