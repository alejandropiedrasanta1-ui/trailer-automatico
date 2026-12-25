#version 440
// (23-dic) LA ONDA de una toma (la dibuja datos_analisis._partitura): apagada lo que falta por oír, encendida lo ya oído y, al
// pasar la cabeza, las barras de ese segundo se levantan y brillan y se van asentando detrás, como cuando algo suena de verdad.
// La usan AnalisisOido.qml y AnalisisVoz.qml.
// Se compila con  python PROGRAMA/herramientas/sombreador.py PROGRAMA/interfaz/qml/analisis_onda.frag
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float width;
    float pos;          // por dónde va la cabeza (0 a 1)
    float corte;        // hasta qué parte del alto llega la onda; debajo, los carriles
    float apagada;      // cuánto se ve lo que falta por oír
    float salta;        // cuánto se levantan las barras (0: nada)
};
layout(binding = 1) uniform sampler2D hoja;

void main() {
    vec2 p = qt_TexCoord0;
    float d = (pos - p.x) * width;                                      // puntos por detrás de la cabeza
    float ola = d > 0.0 ? exp(-d / 46.0) : exp(d / 7.0);
    vec2 uv = p;
    if (p.y < corte) {
        float m = corte * 0.5;
        uv.y = m + (p.y - m) / (1.0 + 0.30 * salta * ola);
    }
    vec4 c = texture(hoja, uv);
    float oida = clamp(0.5 + d, 0.0, 1.0);
    c *= mix(apagada, 1.0, oida);
    if (p.y < corte) c.rgb += c.a * salta * ola * oida * 0.42 * (1.0 - c.rgb);      // (brilla sin salirse de su color)
    fragColor = c * qt_Opacity;
}
