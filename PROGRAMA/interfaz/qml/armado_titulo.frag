#version 440
// (31-dic, mejora 3308) EL TÍTULO (ArmadoMomento.qml): la toma se apaga un poco, una luz recorre el nombre del evento y lo deja escrito,
// un hilo de oro lo subraya y la toma vuelve. `b` es el nombre ya dibujado (blanco sobre nada)
// (31-dic, mejora 3309) y el de cada capítulo, abajo, sobre su toma: `bajo` = 1. Si detrás viene otro, este se va por lo oscuro y el otro sale de ahí
// Se compila con  python PROGRAMA/herramientas/sombreador.py PROGRAMA/interfaz/qml/armado_titulo.frag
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
    float viene;       // 1 = sale de lo oscuro (antes hubo otro letrero)
    float suelta;      // 1 = se va por lo oscuro (detrás hay otro)
    float bajo;        // 1 = el letrero va abajo: solo se apaga ahí
    vec4 caja;
    vec4 letra;        // el nombre: x, y, ancho, alto
    vec4 oro;
    vec4 blanco;
};
layout(binding = 1) uniform sampler2D a;
layout(binding = 2) uniform sampler2D b;
float sale(float x) { x = 1.0 - clamp(x, 0.0, 1.0); return 1.0 - x * x * x * x; }                      // llega rápido y se posa
float va(float a, float b, float x) { return smoothstep(a, b, x); }
float curvo(vec2 q, vec2 m, float r) { vec2 w = abs(q) - m + r; return length(max(w, 0.0)) + min(max(w.x, w.y), 0.0) - r; }
// el punto de la imagen que llena un hueco de proporción r; una de pie en un hueco acostado, un poco más arriba (ahí están las caras)
vec2 recorte(float razon, float r, vec2 p) {
    vec2 f = razon > r ? vec2(r / razon, 1.0) : vec2(1.0, razon / r), c = vec2(0.5, razon < 0.9 && r > 1.0 ? 0.36 : 0.5);
    return clamp(clamp(c, f * 0.5, 1.0 - f * 0.5) + (p - 0.5) * f, 0.0, 1.0);
}
void pon(inout vec4 o, vec3 c, float f) { f = clamp(f, 0.0, 1.0); o = vec4(c * f + o.rgb * (1.0 - f), f + o.a * (1.0 - f)); }      // encima, ya multiplicado

vec3 una(vec2 p, float r) { return razonA > 0.0 ? texture(a, recorte(razonA, r, p)).rgb : vec3(0.05); }
void main() {
    vec2 p = qt_TexCoord0 * vec2(width, height), m = caja.zw * 0.5, q = p - caja.xy - m, u = q / caja.zw + 0.5;
    float seva = suelta * va(3.62, 4.05, t), noche = max(suelta * va(3.75, 4.25, t), viene * (1.0 - va(0.0, 0.42, t)));
    float d = curvo(q, m, radio), apaga = va(0.3, 1.0, t) * (1.0 - 0.45 * va(3.5, 4.3, t)), cerca = 1.0 + 0.012 * t + 0.05 * viene * (1.0 - sale(t / 1.1));
    vec3 c = una((u - 0.5) / cerca + 0.5, caja.z / caja.w);
    float gris = dot(c, vec3(0.3, 0.59, 0.11));
    c = mix(c, mix(vec3(gris), c, 0.55) * 0.42, apaga * mix(1.0, va(0.30, 0.80, u.y), bajo));
    c *= 1.0 - 0.94 * noche;
    vec4 o = vec4(0.0);
    pon(o, c, 0.5 - d);
    // el nombre: la luz va delante y lo escrito se queda
    vec2 l = (p - letra.xy) / letra.zw;
    float van = va(0.8, 2.5, t) * 1.22 - 0.11, f = l.x + (l.y - 0.5) * 0.06 - van;
    float hay = step(0.0, l.x) * step(l.x, 1.0) * step(0.0, l.y) * step(l.y, 1.0);
    // al nacer está un poco borroso y se aclara
    float tinta = 0.0, bo = 0.010 * va(-0.13, 0.0, f);
    for (int i = -2; i <= 2; i++) tinta += texture(b, clamp(l + vec2(float(i) * bo, abs(float(i)) * bo * 0.5), 0.0, 1.0)).a;
    tinta = tinta * 0.2 * hay * (1.0 - va(-0.03, 0.03, f)) * (1.0 - seva);
    float brillo = exp(-f * f * 260.0) * step(0.02, van) * (1.0 - va(1.0, 1.1, van));
    pon(o, mix(blanco.rgb, oro.rgb, 0.75 * brillo), tinta);
    vec2 g = vec2((l.x - van) * letra.z, (l.y - 0.55) * letra.w);
    o.rgb += o.a * oro.rgb * 0.55 * exp(-length(g * vec2(1.0, 0.45)) / 26.0) * (1.0 - va(1.0, 1.1, van)) * va(0.8, 1.0, t);
    // el hilo, del centro hacia fuera; al irse, se recoge
    float hw = letra.z * 0.36 * sale((t - 2.35) / 0.9) * (1.0 - seva), y = letra.y + letra.w + 14.0;
    vec2 h = p - vec2(letra.x + letra.z * 0.5, y);
    float punta = 1.0 - va(hw * 0.55, hw + 0.01, abs(h.x));
    pon(o, oro.rgb, (trazo * 0.5 + 0.5 - abs(h.y)) * step(abs(h.x), hw) * (1.0 - seva) * punta * step(0.5, 0.5 - d));
    // y una luz que pasa por encima de todo
    float s = u.x + u.y * 0.35 - (t - 3.15) / 0.7 * 1.5 + 0.1;
    o.rgb += o.a * vec3(1.0, 0.95, 0.86) * (0.10 + 0.55 * tinta) * exp(-s * s * 110.0) * (1.0 - noche);
    fragColor = o * qt_Opacity;
}
