#version 440
// (31-dic, mejora 3308) ENCUADRAR (ArmadoMomento.qml): el cuadro de la cámara busca por la toma, halla a los novios, se cierra sobre
// ellos y lo de dentro crece hasta llenar su sitio. Todo de una pasada: la ventana solo mueve `t`
// Se compila con  python PROGRAMA/herramientas/sombreador.py PROGRAMA/interfaz/qml/armado_encuadra.frag
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float width;
    float height;
    float t;           // s de esta pasada: lo mueve todo
    float mezcla;      // 0 = la imagen a, 1 = la imagen b
    float razonA;      // ancho / alto (0 = todavía no hay)
    float razonB;
    float trazo;       // px de las líneas
    float radio;
    vec4 caja;         // la toma entera: x, y, ancho, alto
    vec4 fin;          // donde acaba lo encuadrado
    vec2 cara;         // dónde están (0-1 de lo que se ve de la toma)
    vec2 parte;        // cuánto de la toma coge el cuadro (0-1)
    vec4 oro;
    vec4 blanco;
};
layout(binding = 1) uniform sampler2D a;
layout(binding = 2) uniform sampler2D b;
float sale(float x) { x = 1.0 - clamp(x, 0.0, 1.0); return 1.0 - x * x * x * x; }                      // llega rápido y se posa
float pasa(float x) { x = clamp(x, 0.0, 1.0) - 1.0; return 1.0 + 2.2 * x * x * x + 1.2 * x * x; }     // se pasa un poco y vuelve
float va(float a, float b, float x) { return smoothstep(a, b, x); }
float curvo(vec2 q, vec2 m, float r) { vec2 w = abs(q) - m + r; return length(max(w, 0.0)) + min(max(w.x, w.y), 0.0) - r; }
// el punto de la imagen que llena un hueco de proporción r; una de pie en un hueco acostado, un poco más arriba (ahí están las caras)
vec2 recorte(float razon, float r, vec2 p) {
    vec2 f = razon > r ? vec2(r / razon, 1.0) : vec2(1.0, razon / r), c = vec2(0.5, razon < 0.9 && r > 1.0 ? 0.36 : 0.5);
    return clamp(clamp(c, f * 0.5, 1.0 - f * 0.5) + (p - 0.5) * f, 0.0, 1.0);
}
void pon(inout vec4 o, vec3 c, float f) { f = clamp(f, 0.0, 1.0); o = vec4(c * f + o.rgb * (1.0 - f), f + o.a * (1.0 - f)); }      // encima, ya multiplicado
vec3 toma(vec2 p, float r) {
    vec3 A = razonA > 0.0 ? texture(a, recorte(razonA, r, p)).rgb : vec3(0.05), B = razonB > 0.0 ? texture(b, recorte(razonB, r, p)).rgb : vec3(0.05);
    return mix(A, B, mezcla);
}

void main() {
    vec2 p = qt_TexCoord0 * vec2(width, height);
    float cierra = va(0.45, 1.9, t), fija = pasa((t - 1.95) / 0.5), crece = va(2.45, 3.3, t);
    // el cuadro: dos miradas y se queda con ellos
    vec2 ta = mix(mix(vec2(1.0), parte * 1.28, cierra), parte, fija * step(1.95, t));
    ta = min(ta, vec2(1.0));                                                                             // (nunca más grande que la toma)
    vec2 donde = mix(mix(vec2(0.5), vec2(0.30, 0.44), va(0.45, 0.95, t)), vec2(0.70, 0.56), va(0.95, 1.4, t));
    donde = mix(donde, cara, va(1.4, 1.9, t));
    donde = clamp(donde, ta * 0.5, 1.0 - ta * 0.5);
    vec4 o = vec4(0.0);
    // la toma entera: lo de fuera se apaga y al final se va
    vec2 m = caja.zw * 0.5, q = p - caja.xy - m;
    pon(o, toma(q / caja.zw + 0.5, caja.z / caja.w) * (1.0 - 0.68 * cierra), (0.5 - curvo(q, m, radio)) * (1.0 - va(0.0, 0.7, crece)));
    // lo de dentro, que crece
    vec2 an = mix(ta * caja.zw, fin.zw, crece), ce = mix(caja.xy + donde * caja.zw, fin.xy + fin.zw * 0.5, crece), w = p - ce;
    float r = mix(mix(radio, 7.0, cierra), radio, crece), d = curvo(w, an * 0.5, r);
    float cerca = 1.0 + 0.035 * va(3.2, 4.4, t);
    vec2 u = (w / an) / cerca * ta + donde;
    pon(o, toma(u, caja.z / caja.w), 0.5 - d);
    // sus esquinas: blancas mientras busca, de oro cuando los tiene
    vec2 e = abs(w) - (an * 0.5 + mix(9.0, 0.0, crece));
    float l = va(1.95, 2.3, t), largo = 30.0;
    float esq = min(max(abs(e.x), max(e.y, -e.y - largo)), max(abs(e.y), max(e.x, -e.x - largo)));
    pon(o, mix(blanco.rgb, oro.rgb, l), (trazo * 0.5 + 0.5 - esq) * va(0.35, 0.6, t) * (1.0 - va(0.75, 1.0, crece)));
    // el destello de cuando los halla
    float on = t - 1.98;
    if (on > 0.0 && on < 0.8) { float x = on / 0.8; pon(o, oro.rgb, (1.6 - abs(curvo(w, an * 0.5 + 60.0 * sale(x), r + 60.0 * sale(x)))) * 0.8 * (1.0 - x)); }
    fragColor = o * qt_Opacity;
}
