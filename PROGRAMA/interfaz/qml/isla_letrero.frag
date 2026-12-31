#version 440
// (31-dic, mejora 3309, estilo «Isla») UN LETRERO: la toma se ve dentro de las letras y, al final, se quedan en blanco (IslaEscenaTitulo.qml).
// `a` es la toma y `b` las letras ya escritas (blanco sobre nada).
// Se compila con  python PROGRAMA/herramientas/sombreador.py PROGRAMA/interfaz/qml/isla_letrero.frag
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float width;
    float height;
    float razonA;      // ancho / alto de la toma (0 = no hay: en blanco)
    float t;           // 0-1, toda la pasada
    float lleno;       // 0 = la toma, 1 = blanco
    float luz;         // por dónde va la luz que las llena (0-1 de lado a lado)
};
layout(binding = 1) uniform sampler2D a;
layout(binding = 2) uniform sampler2D b;
void main() {
    vec2 u = qt_TexCoord0;
    float r = width / max(height, 1.0), z = 1.16 - 0.12 * t, tinta = texture(b, u).a;
    vec2 f = razonA > r ? vec2(r / max(razonA, 0.01), 1.0) : vec2(1.0, razonA / r);
    // la toma pasa despacio por detrás de las letras: se agranda, se corre y se posa
    vec2 q = clamp(vec2(0.5, 0.44) + (u - 0.5) * f / z + vec2(0.05 * (t - 0.5), 0.0) * f, 0.002, 0.998);
    vec3 c = razonA > 0.0 ? texture(a, q).rgb : vec3(1.0);
    float g = dot(c, vec3(0.3, 0.59, 0.11));
    c = mix(vec3(g), c, 1.45);
    c = 0.21 + 0.55 * clamp(c, 0.0, 1.0);                 // (ni tan oscura que no se lea sobre lo negro, ni tan clara que parezca ya blanca)
    float x = u.x + (u.y - 0.5) * 0.12, d = x - luz;
    float blanco = max(lleno, 1.0 - smoothstep(-0.10, 0.02, d)), filo = exp(-d * d * 420.0);
    c = mix(c, vec3(1.0), clamp(blanco + 0.8 * filo * step(0.001, luz), 0.0, 1.0));
    fragColor = vec4(clamp(c, 0.0, 1.0) * tinta, tinta) * qt_Opacity;
}
