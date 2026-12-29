// (24-dic, la persona: «sigue puliendo sin tanto texto que abruma, en vez de texto motion graphics en la interfaz y sus procesos») LA
// PANTALLA del armado: la misma, en el mismo sitio y del mismo tamaño en todas las escenas (la historia, la línea, lo que se oye, el
// pase); lo que cambia es lo que se ve en ella. Para un video de pie se angosta delante de uno y deja ver la toma de antes y la que
// sigue. Encima, solo el capítulo con su dibujo y, en la esquina, el dibujo de lo que tiene esa toma (en vivo, en cámara lenta).
//   ArmadoVisor { url: …; parado: false; titulo: "La ceremonia"; tinte: "9FB7FF"; insignia: "movida"; pulso: 0-1 (el golpe de la canción) }
import QtQuick
import QtQuick.Effects

Item {
    id: vi
    property bool vivo: true
    property string letra: "Segoe UI"
    property real alto: 475
    property bool parado: false
    property alias url: cu.url
    property alias cuadro: cu                // ArmadoCuadro: funde, acerca, gris, luz…
    property string antes: ""                // de pie, sus vecinas
    property string sigue: ""
    property string titulo: ""
    property string tinte: "E2B04F"
    property string insignia: ""
    property string insigniaDice: ""
    property real pulso: 0
    property real sombra: 1                  // la de abajo, para leer encima
    property color marco: "#38FFFFFF"
    property real grueso: 1
    default property alias encima: capa.data
    readonly property bool hay: cu.hay && !tarde
    // si la imagen que toca no está o no llega, a los 0,6 s se retira la de antes: ni un hueco negro ni una toma que no es la de ese segundo
    property bool tarde: false
    Timer { interval: 600; running: (cu.url === "" || cu._espera !== "") && !vi.tarde; onTriggered: vi.tarde = true }
    property real an: parado ? alto * 0.5625 : alto * 1.7778
    Behavior on an { enabled: vi.vivo; NumberAnimation { duration: 520; easing.type: Easing.InOutCubic } }
    readonly property real x0: (width - an) / 2
    width: 1150; height: alto
    signal entro()

    // el dibujo de cada capítulo, por su nombre
    function deCapitulo(t) {
        t = String(t || "").toLowerCase()
        return t === "" ? "" : /preparativ|maquill|arregl/.test(t) ? "pincel" : /voto|anillo|compromiso/.test(t) ? "anillo" : /ceremonia|iglesia|misa|altar/.test(t) ? "iglesia"
             : /brind|copa/.test(t) ? "copa" : /palabra|discurso|declara|mensaje/.test(t) ? "microfono" : /bail|vals|canci/.test(t) ? "nota" : /pastel/.test(t) ? "pastel"
             : /ramo|novios|sesi|amor|entrada|salida/.test(t) ? "corazon" : /dron|aire/.test(t) ? "dron" : /corona|tiara/.test(t) ? "tiara"
             : /fiesta|celebra|recepci|hora loca/.test(t) ? "fiesta" : "pelicula"
    }

    // las vecinas (solo de pie)
    Repeater {
        model: 2
        ArmadoCuadro {
            required property int index
            width: vi.alto * 0.44; height: width * 1.7778; radio: 14; vivo: vi.vivo; funde: 220; luz: 0.36
            x: vi.width / 2 + (index ? 1 : -1) * (vi.alto * 0.5625 / 2 + 22 + width / 2) - width / 2; y: (vi.alto - height) / 2
            url: !vi.parado ? "" : index ? vi.sigue : vi.antes
            opacity: vi.parado && hay && (index ? vi.sigue : vi.antes) !== "" ? 1 : 0; visible: opacity > 0.01
            Behavior on opacity { enabled: vi.vivo; NumberAnimation { duration: 240; easing.type: Easing.InOutQuad } }
        }
    }
    RectangularShadow { x: vi.x0; width: vi.an; height: vi.alto; radius: 18; blur: 50; spread: 2; color: "#E2B04F"; opacity: 0.36 * vi.pulso; visible: opacity > 0.01 }
    // en su lugar, el dibujo del capítulo, apagado (si tarda: uno por capítulo y para nada costaba más que la imagen)
    Rectangle { x: vi.x0; width: vi.an; height: vi.alto; radius: 18; color: "#8C0D1315"; border.width: 1; border.color: "#1FFFFFFF"; visible: !vi.hay
        Image { anchors.centerIn: parent; width: 120; height: 120; opacity: 0.16; smooth: true; sourceSize: Qt.size(240, 240)
            source: parent.visible && vi.tarde ? "image://icono/" + (vi.deCapitulo(vi.titulo) || "pelicula") + "/FFFFFF/120" : "" } }
    ArmadoCuadro {
        id: cu
        x: vi.x0; width: vi.an; height: vi.alto; radio: 18; entera: 1; vivo: vi.vivo; visible: vi.hay
        funde: 300; acerca: 5200; cuanto: 1.07
        borde: vi.grueso + 1.5 * vi.pulso
        colorBorde: Qt.rgba(vi.marco.r + (0.886 - vi.marco.r) * vi.pulso, vi.marco.g + (0.69 - vi.marco.g) * vi.pulso, vi.marco.b + (0.31 - vi.marco.b) * vi.pulso, vi.marco.a + (0.9 - vi.marco.a) * vi.pulso)
        onEntro: { vi.tarde = false; vi.entro() }
    }
    Rectangle {
        x: vi.x0 + 1; width: vi.an - 2; height: vi.alto * 0.42; y: vi.alto - height - 1; radius: 17
        opacity: vi.sombra * (vi.titulo !== "" ? 1 : 0); visible: opacity > 0.01 && cu.visible
        Behavior on opacity { enabled: vi.vivo; NumberAnimation { duration: 300 } }
        gradient: Gradient { GradientStop { position: 0; color: "#00040A0C" } GradientStop { position: 1; color: "#CC040A0C" } }
    }
    EscenaTitulo {
        x: vi.x0 + (vi.parado ? 16 : 28); y: vi.alto - height - (vi.parado ? 14 : 20); width: vi.an - (vi.parado ? 30 : 150); tam: vi.parado ? 26 : 42
        letra: vi.letra; vivo: vi.vivo; texto: vi.titulo; icono: vi.deCapitulo(vi.titulo); tinte: vi.tinte
    }
    // lo que tiene esa toma
    Item {
        id: chapa
        x: vi.x0 + vi.an - width - 18; y: 18; width: 48; height: 48
        property string puesta: ""
        readonly property bool si: vi.insignia !== "" && cu.visible
        Component.onCompleted: puesta = vi.insignia
        Connections { target: vi; function onInsigniaChanged() { if (vi.insignia !== "") chapa.puesta = vi.insignia } }
        opacity: si ? 1 : 0; scale: si ? 1 : 0.6; visible: opacity > 0.01
        Behavior on opacity { enabled: vi.vivo; NumberAnimation { duration: 180 } }
        Behavior on scale { enabled: vi.vivo; NumberAnimation { duration: 260; easing.type: Easing.OutBack } }
        Rectangle { anchors.fill: parent; radius: 24; color: "#B3080B0C"; border.width: 1; border.color: "#33FFFFFF" }
        Image { anchors.centerIn: parent; width: 26; height: 26; smooth: true; sourceSize: Qt.size(52, 52); source: chapa.puesta === "" ? "" : "image://icono/" + chapa.puesta + "/E2B04F/26" }
        Pista { texto: chapa.si ? vi.insigniaDice : "" }
    }
    Item { id: capa; x: vi.x0; width: vi.an; height: vi.alto }
    // (29-dic, 3260) el capítulo que empieza, con una chispa en su dibujo
    onTituloChanged: if (titulo !== "") chispaV.da(160)
    Estallido { id: chispaV; x: vi.x0 + 46 - width / 2; y: vi.alto - 44 - height / 2; width: 230; height: width; n: 12; dura: 800; uno: "#" + vi.tinte; abajo: 44; vivo: vi.vivo }
}
