#version 440
// (25-dic, estilo «Isla») LA PIEZA NEGRA: un rectángulo de esquinas de curva continua (no un arco de círculo pegado a una recta) con su
// sombra, de una pasada. Se compila con  python PROGRAMA/herramientas/sombreador.py PROGRAMA/interfaz/qml/isla_forma.frag
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float ancho;       // del lienzo (la pieza más el aire de la sombra)
    float alto;
    float cx;          // la pieza dentro del lienzo: centro y medio tamaño
    float cy;
    float mx;
    float my;
    float radio;
    float sombra;      // cuánto se extiende (px); 0 = sin sombra
    float fuerza;      // 0-1
    vec4 color;
};
float dist(vec2 p, vec2 b, float r) {
    float s = min(b.x, b.y);
    r = min(r, s);
    float f = clamp((s - r) / max(1.0, s * 0.30), 0.0, 1.0);      // una pastilla (radio = medio alto) queda redonda de verdad
    float n = mix(2.0, 2.4, f);
    r = min(r * mix(1.0, 1.12, f), s);
    vec2 q = abs(p) - b + r, m = max(q, 0.0);
    float l = f < 0.001 ? length(m) : pow(pow(m.x, n) + pow(m.y, n), 1.0 / n);
    return min(max(q.x, q.y), 0.0) + l - r;
}
void main() {
    vec2 p = qt_TexCoord0 * vec2(ancho, alto) - vec2(cx, cy), b = vec2(mx, my);
    float d = dist(p, b, radio);
    float a = clamp(0.5 - d / max(0.0001, fwidth(d)), 0.0, 1.0) * color.a;
    float h = 0.0;
    if (sombra > 0.0) {
        float e = max(0.0, dist(p - vec2(0.0, sombra * 0.30), b, radio) + sombra * 0.16);
        h = fuerza * exp(-pow(e / (sombra * 0.40), 1.12));
    }
    vec4 c = vec4(color.rgb * a, a) + vec4(0.0, 0.0, 0.0, h) * (1.0 - a);
    fragColor = c * qt_Opacity;
}
