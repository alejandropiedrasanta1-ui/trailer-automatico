// (22-dic) El sello del juez: cae de golpe sobre el cuadro. (24-dic, la persona: «menos texto es mejor, en vez de texto motion graphics»)
// Ya no dice «FUERA» ni «TODO BIEN»: es el DIBUJO de por qué esa toma no va y UNA palabra (tapada, movida, repetida, oscura…).
//   ArmadoSello { motivo: "algo delante"; tam: 150; palabra: true; … }   redondo, con su palabra dentro si es grande
//   ArmadoSello { motivo: "movida"; tam: 40; chapa: true; f: 1; … }      en una cápsula: el dibujo y al lado su palabra
//   poner() cae · quitar() · f: 1 = ya puesto, quieto
import QtQuick

Item {
    id: se
    property string motivo: ""
    property string icono: cual(motivo)
    property color tono: "#E5534B"
    property real tam: 64
    property string letra: "Segoe UI"
    property bool vivo: true
    property bool palabra: false
    property bool chapa: false
    property real f: 0                 // 0 = no está · 1 = puesto
    signal cayo()
    width: chapa ? dibujoS.width + dicho.implicitWidth + tam * 0.95 : tam; height: tam
    visible: f > 0.01
    opacity: Math.min(1, f * 1.6)
    scale: 1 + 0.9 * (1 - f)
    // lo que dicen el juez, la revisión y la IA, en su dibujo…
    function cual(m) {
        m = String(m || "").toLowerCase()
        return /igual|repetid|copia|misma toma|veces/.test(m) ? "repetida" : /delante|tapad|estorb|equipo/.test(m) ? "tapada"
             : /oscur|negro/.test(m) ? "luna" : /quemad|reventad/.test(m) ? "sol" : /borros|enfocad/.test(m) ? "enfoque"
             : /movid|barrid|tiembla|sin querer|acomodando|arranque|final malo/.test(m) ? "movida"
             : /espaldas|novios|importa|gente|cabeza|sin cara|festejad|piso/.test(m) ? "sinpersona"
             : /cortad|encuadr|ladead|al rev/.test(m) ? "encuadre" : /mejor/.test(m) ? "estrella" : /vio|vista/.test(m) ? "ojo" : "floja"
    }
    // …y en una palabra
    function dice(m) {
        var k = cual(m)
        m = String(m || "").toLowerCase()
        return k === "repetida" ? qsTr("Repetida") : k === "tapada" ? qsTr("Tapada") : k === "luna" ? qsTr("Oscura") : k === "sol" ? qsTr("Quemada") : k === "enfoque" ? qsTr("Borrosa")
             : k === "movida" ? qsTr("Movida") : k === "sinpersona" ? (/espaldas|cabeza/.test(m) ? qsTr("De espaldas") : /novios/.test(m) ? qsTr("Sin novios") : /gente|piso/.test(m) ? qsTr("Sin gente") : qsTr("No se ve"))
             : k === "encuadre" ? (/ladead|al rev/.test(m) ? qsTr("Ladeada") : qsTr("Cortada")) : k === "estrella" ? qsTr("Había mejor") : k === "ojo" ? qsTr("No gustó") : qsTr("Floja")
    }
    function poner() { chispaS.da(150); if (vivo) cae.restart(); else { f = 1; cayo() } }
    function quitar() { cae.stop(); f = 0 }
    SequentialAnimation {
        id: cae
        NumberAnimation { target: se; property: "f"; from: 0; to: 1; duration: 170; easing.type: Easing.InCubic }
        ScriptAction { script: se.cayo() }
    }
    readonly property real grande: palabra && !chapa ? Math.max(0, Math.min(1, (tam - 90) / 40)) : 0      // la palabra, solo mientras cabe dentro
    Rectangle { anchors.fill: parent; radius: height / 2; color: "#E8120D0C"; border.width: Math.max(1.5, se.tam * (se.chapa ? 0.05 : 0.045)); border.color: se.tono; antialiasing: true }
    Image {
        id: dibujoS
        x: se.chapa ? se.tam * 0.34 : (se.tam - width) / 2; y: (se.tam - height) / 2 - se.tam * 0.13 * se.grande
        width: Math.round(se.tam * (se.chapa ? 0.52 : 0.54 - 0.12 * se.grande)); height: width; smooth: true; sourceSize: Qt.size(width * 2, height * 2)
        source: se.visible ? "image://icono/" + se.icono + "/" + String(se.tono).slice(-6).toUpperCase() + "/" + Math.max(8, Math.round(se.tam * 0.54)) : ""
    }
    Text {
        id: dicho
        visible: se.chapa || se.grande > 0.02; opacity: se.chapa ? 1 : se.grande
        text: se.chapa || se.palabra ? se.dice(se.motivo) : ""
        x: se.chapa ? dibujoS.x + dibujoS.width + se.tam * 0.2 : (se.tam - width) / 2; y: se.chapa ? (se.tam - height) / 2 : se.tam * 0.62
        color: se.chapa ? "#F4F5F5" : se.tono; font.family: se.letra; font.weight: Font.Bold; font.pixelSize: Math.max(8, Math.round(se.tam * (se.chapa ? 0.44 : 0.12)))
    }
    Pista { texto: se.motivo }
    Estallido { id: chispaS; anchors.centerIn: parent; width: Math.max(110, parent.width * 3.2); height: width; n: 18; dura: 800; uno: "#E5534B"; dos: "#FFC2BC" }      // (29-dic, 3260)
}
