#version 440
// (29-dic, mejora 3260) UN ESTALLIDO: un aro que se abre, rayos que salen y chispas que vuelan. Todo en un solo cuadro que pinta la tarjeta: ni una pieza
// que crear, así que no hay tirón aunque salte uno tras otro. «t» va de 0 a 1 una vez y no queda nada corriendo.
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float t;           // 0-1
    float n;           // cuántos rayos
    float aro;         // 0-1: lo que se ve el aro
    float semilla;
    float fino;        // un punto de la pantalla, en radios
    float grueso;      // 1; menos en los grandes: ahí las mismas rayas salían como palos
    float arriba;      // hasta dónde hay sitio, en radios: se desvanece antes de la orilla (cortado a regla se veía mal)
    float abajo;
    float lados;
    vec4 uno;
    vec4 dos;
};
float azar(float x) { return fract(sin(x * 91.7 + semilla * 13.1) * 43758.5453); }
float sale(float x) { return 1.0 - pow(1.0 - clamp(x, 0.0, 1.0), 3.0); }
float en(float d, float w) { return 1.0 - smoothstep(w - fino, w + fino, d); }
void main() {
    vec2 p = (qt_TexCoord0 - 0.5) * 2.0;
    float r = length(p), a = atan(p.y, p.x), paso = 6.2831853 / n, va = 1.0 - t;
    vec4 c = vec4(0.0);
    for (int j = 0; j < 2; j++) {                          // los rayos y, entre ellos, las chispas
        float k = floor(a / paso + 0.5 * float(j)), g = (k + 0.5 - 0.5 * float(j)) * paso, h = azar(k + 40.0 * float(j) + n), s = sale(t * (0.8 + 0.5 * h));
        vec2 q = vec2(cos(g) * p.x + sin(g) * p.y, cos(g) * p.y - sin(g) * p.x);
        float de = 0.24 + (0.50 + 0.18 * h) * s, la = j == 0 ? 0.17 * va * va + 0.004 : 0.0, w = (j == 0 ? 0.0085 * va + 0.002 : (0.012 + 0.012 * h) * va) * grueso;
        float m = en(length(q - vec2(clamp(q.x, de - la, de), 0.0)), w) * min(1.0, va * 2.2) * (j == 0 ? 1.0 : step(0.35, h));
        c += mix(uno, dos, step(0.5, azar(k * 3.0 + float(j)))) * m * (1.0 - c.a);
    }
    float ra = mix(0.16, 0.80, sale(t * 1.15)), m = en(abs(r - ra), (0.016 * va * va + 0.001) * grueso) * va * aro;
    c += uno * m * (1.0 - c.a);
    c += dos * exp(-r * r * 26.0) * pow(va, 5.0) * 0.55 * (1.0 - c.a);      // la luz del centro, un instante
    c *= smoothstep(arriba, arriba * 0.8, -p.y) * smoothstep(abajo, abajo * 0.8, p.y) * smoothstep(lados, lados * 0.86, abs(p.x));
    fragColor = c * qt_Opacity;
}
