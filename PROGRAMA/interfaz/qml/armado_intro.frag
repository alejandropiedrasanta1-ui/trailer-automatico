#version 440
// (31-dic, mejora 3308) LA INTRO (ArmadoMomento.qml): donde estaban las tiras, cada una con una foto, una luz pasa y todas son la misma:
// el primer cuadro del video. Las tiras las pone el QML; aquí, la foto grande, tira por tira
// Se compila con  python PROGRAMA/herramientas/sombreador.py PROGRAMA/interfaz/qml/armado_intro.frag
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
    vec4 caja;
    float cuantas;       // cuántas
    float echadas;     // 1 = van acostadas (video de pie)
    float hueco;       // px entre tira y tira al empezar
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
    vec2 p = qt_TexCoord0 * vec2(width, height), m = caja.zw * 0.5, q = p - caja.xy - m;
    vec2 u = q / caja.zw + 0.5;
    float eje = echadas > 0.5 ? u.y : u.x, i = floor(clamp(eje, 0.0, 0.9999) * cuantas), f = fract(clamp(eje, 0.0, 0.9999) * cuantas);
    float lado = (echadas > 0.5 ? caja.w : caja.z) / cuantas;
    float s = t - 2.35 - i * 0.075, ya = sale(s / 0.55);
    // el hueco entre tiras se cierra cuando ya están todas
    float g = hueco * (1.0 - va(3.0, 3.45, t));
    float dentro = 0.5 - (abs(f - 0.5) * lado - (lado - g) * 0.5) + (1.0 - va(0.0, 1.0, g));                // (cerrado del todo, sin costura)
    vec2 corre = echadas > 0.5 ? vec2(1.0 - ya, 0.0) : vec2(0.0, 1.0 - ya);
    vec4 o = vec4(0.0);
    vec2 v = u + corre * (mod(i, 2.0) < 0.5 ? 1.0 : -1.0);
    float hay = step(0.0, v.x) * step(v.x, 1.0) * step(0.0, v.y) * step(v.y, 1.0) * step(0.0, s);
    float cerca = 1.10 - 0.10 * va(2.4, 4.4, t);
    vec3 c = toma((v - 0.5) / cerca + 0.5, caja.z / caja.w);
    c += 0.55 * exp(-s * 5.5) * vec3(1.0, 0.93, 0.8);                                                    // la luz que la enciende
    float d = curvo(q, m, radio);
    pon(o, c, min(0.5 - d, dentro) * hay);
    // y una luz que la recorre entera cuando ya es una
    float b = (u.x + u.y * 0.35) - (t - 3.35) / 0.75 * 1.5 + 0.1;
    o.rgb += o.a * vec3(1.0, 0.95, 0.86) * 0.32 * exp(-b * b * 90.0);
    pon(o, oro.rgb, (trazo * 0.5 + 0.5 - abs(d + 1.0)) * va(3.4, 3.7, t) * (1.0 - 0.75 * va(3.8, 4.3, t)));
    fragColor = o * qt_Opacity;
}
