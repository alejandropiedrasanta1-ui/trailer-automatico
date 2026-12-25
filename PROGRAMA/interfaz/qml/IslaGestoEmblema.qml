// (25-dic, la persona: «agrega más motion graphics») EL EMBLEMA DE UN AVISO, con su gesto: lo que pasa lo hace el propio trazo (la palomita se traza,
// el candado se abre, el disco se llena, la descarga baja y encaja…), una vez y quieto. Lo usan los dos estilos de ventana (Popup.qml), cada uno con
// su color. Los dibujos, en isla_iconos.js; si uno no está ahí, su imagen de siempre.
//   IslaGestoEmblema { cual: "candado_abre"; hex: "FFFFFF" }     entra(ms): su gesto, a los ms
import QtQuick
import "isla_iconos.js" as I

Item {
    id: em
    property string cual: ""
    property string hex: "FFFFFF"
    property real lado: width * 0.5
    property real grosor: 1.7
    readonly property bool nuestro: I.hay(cual)
    // qué dibujo le toca a un aviso: el que dice de qué va (datos.icono) o el de su clase
    function de(tipo, icono, titulo) {
        if (icono === "candado") return /antivirus|bloque|block/i.test(titulo) ? "candado" : "candado_abre"      // (lo que me cierra el paso, se cierra)
        if (icono === "disco") return "disco_lleno"
        if (icono !== "") return icono
        if (tipo === "aviso") return /cancel/i.test(titulo) ? "cancela" : "alerta"
        return ({ ok: "bien", error: "fallo", pregunta: "pregunta" })[tipo] || "info"
    }
    function entra(espera) { ic.g = 0; ic.haz(Math.max(1, espera || 0)) }
    IslaIcono { id: ic; anchors.centerIn: parent; visible: em.nuestro; nombre: em.nuestro ? em.cual : ""; tam: em.lado; grosor: em.grosor; color: "#" + em.hex }
    Image { anchors.centerIn: parent; visible: !em.nuestro && em.cual !== ""; width: Math.round(em.lado * 0.96); height: width; sourceSize: Qt.size(width * 2, height * 2); smooth: true
        source: visible ? "image://icono/" + em.cual + "/" + em.hex + "/" + Math.max(8, width) : "" }
}
