#version 440
// (25-dic, estilo «Isla») LA FOTO DE LAS ESCENAS (IslaEscenaFoto.qml): como la de Isla (dos que se funden, recorte ya encuadrado, esquinas de curva
// continua) y, además, con foco: cada una con su desenfoque, y a blanco y negro la que no sirve.
// Se compila con  python PROGRAMA/herramientas/sombreador.py PROGRAMA/interfaz/qml/isla_escena.frag
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float width;
    float height;
    float radio;
    float mezcla;      // 0 = la primera, 1 = la segunda
    float hayA;
    float hayB;
    float nieblaA;     // desenfoque, en mitades de la imagen (0 nítida, 4 muy fuera de foco)
    float nieblaB;
    float pxA;         // lo que mide de ancho cada imagen, en píxeles
    float pxB;
    float razonA;      // ancho / alto
    float razonB;
    float gris;        // 0-1
    float oscuro;      // 0-1
    float pie;         // 0-1: sombra abajo
    vec4 ra;           // qué trozo de cada una (x, y, ancho, alto; de 0 a 1)
    vec4 rb;
    vec4 base;
};
layout(binding = 1) uniform sampler2D a;
layout(binding = 2) uniform sampler2D b;
vec3 toma(sampler2D s, vec2 uv, float niebla, float px, float razon) {
    if (niebla < 0.04) return texture(s, uv).rgb;
    vec2 r = 0.9 * exp2(niebla) * vec2(1.0, razon) / max(px, 1.0);      // un disco de trece puntos sobre la imagen ya reducida: sin cuadritos
    float n = max(0.0, niebla - 0.5);
    vec3 c = textureLod(s, uv, n).rgb * 0.16;
    for (int i = 0; i < 8; i++) { float g = 0.7853982 * float(i); c += textureLod(s, uv + r * vec2(cos(g), sin(g)), n).rgb * 0.07; }
    for (int i = 0; i < 4; i++) { float g = 1.5707963 * float(i) + 0.3926991; c += textureLod(s, uv + r * 0.5 * vec2(cos(g), sin(g)), n).rgb * 0.07; }
    return c;
}
float dist(vec2 p, vec2 m, float r) {
    float s = min(m.x, m.y);
    r = min(r, s);
    float f = clamp((s - r) / max(1.0, s * 0.30), 0.0, 1.0), n = mix(2.0, 2.4, f);
    r = min(r * mix(1.0, 1.12, f), s);
    vec2 q = abs(p) - m + r, w = max(q, 0.0);
    float l = f < 0.001 ? length(w) : pow(pow(w.x, n) + pow(w.y, n), 1.0 / n);
    return min(max(q.x, q.y), 0.0) + l - r;
}
void main() {
    vec2 t = qt_TexCoord0, m = vec2(width, height) * 0.5;
    vec3 c = vec3(0.0);
    if (mezcla < 0.999) c += (1.0 - mezcla) * mix(base.rgb, hayA > 0.5 ? toma(a, ra.xy + t * ra.zw, nieblaA, pxA, razonA) : base.rgb, hayA);
    if (mezcla > 0.001) c += mezcla * mix(base.rgb, hayB > 0.5 ? toma(b, rb.xy + t * rb.zw, nieblaB, pxB, razonB) : base.rgb, hayB);
    c = mix(c, vec3(dot(c, vec3(0.299, 0.587, 0.114))), gris);
    c *= (1.0 - oscuro) * (1.0 - pie * smoothstep(0.45, 1.0, t.y) * 0.68);
    float d = dist((t - 0.5) * vec2(width, height), m, radio);
    float o = clamp(0.5 - d / max(0.0001, fwidth(d)), 0.0, 1.0);
    fragColor = vec4(c, 1.0) * o * qt_Opacity;
}
