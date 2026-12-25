#version 440
// (25-dic, estilo «Isla») UNA TOMA PEQUEÑA de las escenas (IslaEscenaMini.qml): una sola imagen, recortada, con las esquinas redondas y su filo.
// La que aún no está puesta es solo el filo.
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float width;
    float height;
    float radio;
    float hay;         // 0-1: cuánto se ve la imagen (0 = solo el filo)
    float oscuro;
    float gris;
    float filo;        // 0-1: lo que se ve el filo blanco
    float grosor;      // px
    vec4 ra;
};
layout(binding = 1) uniform sampler2D a;
void main() {
    vec2 t = qt_TexCoord0, m = vec2(width, height) * 0.5, p = (t - 0.5) * vec2(width, height);
    vec3 c = texture(a, ra.xy + t * ra.zw).rgb;
    c = mix(c, vec3(dot(c, vec3(0.299, 0.587, 0.114))), gris) * (1.0 - oscuro);
    vec2 q = abs(p) - m + radio;
    float d = min(max(q.x, q.y), 0.0) + length(max(q, 0.0)) - radio, e = max(0.0001, fwidth(d));
    float o = clamp(0.5 - d / e, 0.0, 1.0), l = o * clamp(0.5 + (d + grosor) / e, 0.0, 1.0) * filo;
    vec4 x = vec4(c, 1.0) * hay * o;
    fragColor = (x * (1.0 - l) + vec4(l)) * qt_Opacity;
}
