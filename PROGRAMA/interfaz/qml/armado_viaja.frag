#version 440
// (31-dic, mejora 3308) DE UNA TOMA A OTRA (ArmadoMomento.qml): la primera se va de un barrido y entra la segunda; después un anillo de
// luz se abre en medio y por dentro ya está la primera. Debajo, las dos en la línea y la chispa de su unión
// Se compila con  python PROGRAMA/herramientas/sombreador.py PROGRAMA/interfaz/qml/armado_viaja.frag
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
    float anchoL;      // la línea: su ancho y su altura en la escena
    float altoL;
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

vec3 una(vec2 p, float r) { return razonA > 0.0 ? texture(a, recorte(razonA, r, p)).rgb : vec3(0.05); }
vec3 otra(vec2 p, float r) { return razonB > 0.0 ? texture(b, recorte(razonB, r, p)).rgb : vec3(0.05); }
void main() {
    vec2 p = qt_TexCoord0 * vec2(width, height), m = caja.zw * 0.5, q = p - caja.xy - m, u = q / caja.zw + 0.5;
    float r = caja.z / caja.w, d = curvo(q, m, radio);
    // el barrido: las dos corren juntas, estiradas por la prisa
    float x = clamp((t - 0.75) / 0.72, 0.0, 1.0), corre = x < 0.5 ? 4.0 * x * x * x : 1.0 - pow(2.0 - 2.0 * x, 3.0) * 0.5;
    float prisa = x > 0.0 && x < 1.0 ? 0.30 * pow(sin(x * 3.14159), 2.0) : 0.0;
    vec3 c = vec3(0.0);
    float azar = fract(sin(dot(floor(p), vec2(12.9898, 78.233))) * 43758.5453);                          // (sin escalones entre copia y copia)
    for (int i = 0; i < 18; i++) {
        float z = u.x + corre + prisa * ((float(i) + azar) / 18.0 - 0.5);
        c += z < 1.0 ? una(vec2(z, u.y), r) : otra(vec2(z - 1.0, u.y), r);
    }
    c /= 18.0;
    c += 0.10 * prisa / 0.30 * mix(vec3(1.0), oro.rgb, 0.2);
    // el anillo que se abre
    float an = va(2.35, 3.25, t), R = an * an * length(m) * 1.12, k = length(q) - R;
    if (t > 2.35) {
        float cerca = 1.22 - 0.22 * va(2.35, 3.6, t);
        c = mix(una((u - 0.5) / cerca + 0.5, r), c * (1.0 - 0.35 * exp(-max(k, 0.0) / 60.0)), clamp(k + 0.5, 0.0, 1.0));
        float luz = 1.0 - va(0.9, 1.0, an);
        c = 1.0 - (1.0 - c) * (1.0 - mix(vec3(1.0), oro.rgb, 0.7) * 0.42 * exp(-abs(k) / 13.0) * luz);
        c = mix(c, mix(oro.rgb, vec3(1.0, 0.95, 0.85), 0.45), clamp(trazo * 0.6 + 0.5 - abs(k), 0.0, 1.0) * luz);
    }
    vec4 o = vec4(0.0);
    pon(o, c, 0.5 - d);
    // la línea: sus dos trozos y, en la unión, una chispa por cada paso
    vec2 L = vec2(width * 0.5, altoL), w = p - L;
    float medio = anchoL * 0.25, sep = 5.0;
    float A = curvo(w + vec2(medio, 0.0), vec2(medio - sep, 5.0), 5.0), B = curvo(w - vec2(medio, 0.0), vec2(medio - sep, 5.0), 5.0);
    float en = t < 2.8 ? corre : 1.0 - an;                                                                // cuál se ve: 0 la primera, 1 la segunda
    pon(o, mix(vec3(0.30), blanco.rgb, 1.0 - en), 0.5 - A);
    pon(o, mix(vec3(0.30), blanco.rgb, en), 0.5 - B);
    float ch = max(exp(-abs(t - 1.11) * 5.0), exp(-abs(t - 2.8) * 4.0));
    float rombo = abs(w.x) + abs(w.y) - (6.0 + 5.0 * ch);
    pon(o, mix(blanco.rgb, oro.rgb, clamp(ch * 2.0, 0.0, 1.0)), 0.7 - rombo * 0.7);
    o += vec4(oro.rgb, 0.0) * 0.55 * ch * exp(-length(w) / 15.0);
    fragColor = o * qt_Opacity;
}
