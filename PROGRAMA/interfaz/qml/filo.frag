#version 440
// (29-dic, mejora 3280) UNA LUZ QUE RECORRE EL BORDE de una tarjeta redondeada: sale de abajo al centro (donde está el botón), sube por
// los dos lados y se junta arriba. Un solo cuadro que pinta la tarjeta. «t» va de 0 a 1 una vez y no queda nada corriendo.
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float t;           // 0-1
    float radio;       // las esquinas, en puntos
    float aire;        // lo que sobresale el cuadro alrededor de la tarjeta (para el resplandor)
    float linea;       // grueso de la raya, en puntos
    float cola;        // lo larga que es la estela, en partes de media vuelta
    vec2 lado;         // ancho y alto del cuadro (con su aire)
    vec4 uno;
    vec4 dos;
};
void main() {
    vec2 p = (qt_TexCoord0 - 0.5) * lado, m = lado * 0.5 - aire;
    vec2 q = abs(p) - (m - radio);
    float d = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - radio;      // a cuánto está del borde
    // por dónde va: 0 abajo al centro, 1 arriba al centro
    float s = (m.y - abs(p.y) < m.x - abs(p.x)) ? (p.y > 0.0 ? abs(p.x) : 2.0 * m.x + 2.0 * m.y - abs(p.x)) : m.x + (m.y - p.y);
    s /= 2.0 * (m.x + m.y);
    float atras = t * (1.0 + cola) - s;                                   // lo que hace que pasó la cabeza
    float estela = atras < 0.0 ? 0.0 : pow(max(0.0, 1.0 - atras / cola), 1.7);
    float cabeza = smoothstep(0.05, 0.0, abs(atras - 0.004)) * step(0.0, atras);
    float raya = 1.0 - smoothstep(linea * 0.5, linea * 0.5 + 1.0, abs(d));
    float brillo = exp(-abs(d) * 0.30) * 0.42 + exp(-abs(d) * 0.10) * 0.12;
    brillo *= smoothstep(aire, aire * 0.35, max(d, 0.0));                 // se apaga antes de la orilla del cuadro
    float a = clamp((raya + brillo) * estela, 0.0, 1.0);
    fragColor = mix(uno, dos, clamp(cabeza * 0.9 + raya * estela * 0.25, 0.0, 1.0)) * a * qt_Opacity;
}
