#version 440
// (25-dic, estilo «Isla») EL DIAFRAGMA de una cámara (IslaEscenaIris.qml): ocho hojas de trazo fino que giran y se abren, y la foto por el hueco.
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float width;       // cuadrado
    float abre;        // 0 cerrado, 1 abierto del todo
    float giro;        // radianes
    float grosor;      // px
    float hay;         // 0-1: hay foto
    float hojas;       // 0-1: lo que se ven las hojas
    vec4 ra;
};
layout(binding = 1) uniform sampler2D a;
void main() {
    const float N = 8.0, S = 6.2831853 / N;
    vec2 p = (qt_TexCoord0 - 0.5) * width;
    float R = width * 0.5 - grosor * 1.5, r = R * mix(0.045, 0.965, abre), l = length(p);
    float g = atan(p.y, p.x) - giro, s = floor(0.5 + g / S) * S - g;
    float d = cos(s) * l - r;                                                 // al hueco (un octágono)
    float ds = 1e5, u0 = -tan(S * 0.5) * r, u1 = sqrt(max(0.0, R * R - r * r));
    for (int i = 0; i < 8; i++) {                                             // el filo de cada hoja: del hueco al borde
        float h = giro + S * float(i);
        vec2 n = vec2(cos(h), sin(h));
        float u = dot(p, vec2(-n.y, n.x)), v = dot(p, n) - r;
        ds = min(ds, length(vec2(max(max(u0 - u, u - u1), 0.0), v)));
    }
    float dentro = clamp(0.5 - (l - R), 0.0, 1.0);
    vec3 c = texture(a, ra.xy + qt_TexCoord0 * ra.zw).rgb;
    float foto = clamp(0.5 - d, 0.0, 1.0) * hay * dentro;
    float linea = clamp(0.5 + grosor * 0.5 - ds, 0.0, 1.0) * dentro * hojas * 0.62;
    float borde = clamp(0.5 + grosor * 0.5 - abs(l - R), 0.0, 1.0) * 0.95;
    float w = max(linea, borde);
    fragColor = (vec4(c, 1.0) * foto * (1.0 - w) + vec4(w)) * qt_Opacity;
}
