// (22-dic, mejoras 2620-2623) El paso «Armar» en tres escenas: EL JUEZ mira las tomas (ArmadoJuez), DAVINCI se prepara y
// escucha (ArmadoPrepara) y LA LÍNEA se llena sobre su canción (ArmadoLinea). `datosArmado.fase` dice qué hace el
// programa; aquí se le da a cada escena el tiempo de acabar lo que está enseñando antes de pasar a la siguiente.
import QtQuick

Item {
    id: ar
    anchors.fill: parent
    property var pagina: null
    property bool toca: false
    readonly property var datos: pagina && pagina.datosArmado ? pagina.datosArmado : ({})
    readonly property string pide: datos.fase ? String(datos.fase) : ""
    function con(n) { return typeof pulido === "undefined" || pulido["m" + n] !== false }
    property string fase: ""
    property double _desde: 0
    readonly property var esta: fase === "juez" ? juez.item : fase === "prepara" ? prepara.item : fase === "linea" ? linea.item : fase === "momento" ? momento.item : null
    readonly property bool ocupa: !!esta && !!esta.ocupa
    readonly property string luz: esta && esta.luz ? String(esta.luz) : ""
    opacity: toca && ocupa ? 1 : 0
    Behavior on opacity { enabled: !!ar.pagina && ar.pagina.vivo; NumberAnimation { duration: 380; easing.type: Easing.InOutQuad } }

    // las que hacen falta, creadas antes de que les toque: cambiar de una a otra no cuesta nada
    readonly property bool nJuez: con(2621)
    readonly property bool nPrepara: con(2622)
    readonly property bool nLinea: con(2623)
    readonly property bool nMomento: nLinea && con(3170)
    // (27-dic, mejora 3170) con la línea ya puesta, lo que se le hace a cada toma, en el segundo en que se le hace (ArmadoMomento)
    readonly property string quiere: pide === "linea" && momento.item && momento.item.dentro ? "momento" : pide
    property bool seguido: false             // el cambio es de la línea a un momento, o de vuelta
    onQuiereChanged: _ver()
    onTocaChanged: if (toca) _ver()
    function _ver() {
        if (quiere === "") { fase = ""; espera.stop(); return }
        if (quiere === fase) { espera.stop(); return }
        if (fase === "") { fase = quiere; _desde = Date.now(); return }
        espera.restart()
    }
    Timer {
        id: espera
        interval: 200; repeat: true
        property int van: 0
        onRunningChanged: van = 0
        onTriggered: {
            van++
            // 8 s como mucho; (23-dic, mejora 2826) dos y medio: la página va con lo que se hace, no con lo que ya pasó
            if (ar.esta && ar.esta.ocupado && van < (ar.datos.con && ar.datos.con.m2826 === true ? 12 : 40)) return
            stop(); ar.seguido = ar.fase === "momento" || ar.quiere === "momento"; ar.fase = ar.quiere; ar._desde = Date.now()
        }
    }
    // una detrás de otra, y cada una se enciende UNA vez. (23-dic; VISTO en la boda 62: la regla, los rombos y el cabezal, dobles)
    // con «active» atado a cómo iba la de antes, se encendía, se apagaba y se volvía a encender a medio crear, y quedaban DOS
    // líneas vivas, una encima de otra y cada una con su acercamiento
    function _crea() {
        var en = [[nJuez, juez], [nPrepara, prepara], [nLinea, linea], [nMomento, momento]]
        for (var i = 0; i < en.length; i++) {
            if (!en[i][0]) continue
            if (!en[i][1].turno) { en[i][1].turno = true; return }
            if (en[i][1].status === Loader.Loading) return
        }
    }
    Component.onCompleted: _crea()
    component Parte: Loader {
        property string cual: ""
        property bool turno: false
        active: turno
        onStatusChanged: if (status === Loader.Ready || status === Loader.Error) ar._crea()
        anchors.fill: parent
        asynchronous: true
        opacity: ar.fase === cual ? 1 : 0
        visible: opacity > 0.01
        // (23-dic) se va una y luego entra la otra: a la vez, sus títulos se leían encimados
        Behavior on opacity { id: bParte; enabled: !!ar.pagina && ar.pagina.vivo; SequentialAnimation {
            PauseAnimation { duration: bParte.targetValue > 0.5 ? (ar.seguido ? 30 : 200) : 0 }      // (con un momento no hay títulos que se encimen: sin hueco)
            NumberAnimation { duration: bParte.targetValue > 0.5 ? 320 : 190; easing.type: Easing.InOutQuad } } }
        onLoaded: {
            var p = this
            item.pagina = Qt.binding(function () { return ar.pagina })
            item.toca = Qt.binding(function () { return ar.toca && ar.fase === p.cual })
        }
    }
    Parte { id: juez; cual: "juez"; source: "ArmadoJuez.qml" }
    Parte { id: prepara; cual: "prepara"; source: "ArmadoPrepara.qml" }
    Parte { id: linea; cual: "linea"; source: "ArmadoLinea.qml" }
    Parte { id: momento; cual: "momento"; source: "ArmadoMomento.qml" }
    Binding { target: momento.item; property: "libre"; when: momento.item !== null; value: ar.toca && ar.pide === "linea" && linea.item !== null && linea.item.libre }
}
