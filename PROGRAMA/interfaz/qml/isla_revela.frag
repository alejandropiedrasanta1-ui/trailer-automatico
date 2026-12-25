#version 440
// (25-dic, estilo «Isla») RENDERIZANDO (IslaEscenaRevela.qml): la imagen, en cuadros de pie. Los que ya salieron se juntan y se ven enteros; el que
// sale ahora se llena; los que faltan son solo su filo, con la imagen apenas.
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float width;
    float height;
    float radio;       // el de la imagen entera
    float chico;       // el de cada cuadro
    float hueco;       // px entre los que faltan
    float grosor;      // px del filo
    float n;           // cuántos cuadros
    float f;           // 0-1: por dónde va
    float entra;       // 0-1: los cuadros llegan de izquierda a derecha
    float mezcla;
    float hayA;
    float hayB;
    vec4 ra;
    vec4 rb;
};
layout(binding = 1) uniform sampler2D a;
layout(binding = 2) uniform sampler2D b;
float caja(vec2 p, vec2 m, float r) { vec2 q = abs(p) - m + r; return min(max(q.x, q.y), 0.0) + length(max(q, 0.0)) - r; }
void main() {
    vec2 t = qt_TexCoord0, T = vec2(width, height), p = t * T;
    vec3 c = mix(mix(vec3(0.09), texture(a, ra.xy + t * ra.zw).rgb, hayA), mix(vec3(0.09), texture(b, rb.xy + t * rb.zw).rgb, hayB), mezcla);
    float w = width / n, i = floor(p.x / w), va = f * n;
    float ya = clamp(va - i, 0.0, 1.0);                                       // cuánto lleva este cuadro
    float junto = smoothstep(0.0, 1.0, clamp((va - i - 1.0) * 4.0, 0.0, 1.0));      // ya salió: sin hueco con los de al lado
    float llega = smoothstep(0.0, 1.0, clamp(entra * (n * 0.10 + 1.0) - i * 0.10, 0.0, 1.0));
    float h = hueco * (1.0 - junto), al = height * (1.0 - 0.10 * (1.0 - junto) * step(ya, 0.999)) * mix(0.86, 1.0, llega);
    vec2 q = vec2(p.x - (i + 0.5) * w, p.y - height * 0.5);
    float d = caja(q, vec2((w - h) * 0.5 + junto, al * 0.5), chico * (1.0 - junto));
    float D = caja(p - T * 0.5, T * 0.5, radio);
    float o = clamp(0.5 - d, 0.0, 1.0) * clamp(0.5 - D, 0.0, 1.0) * llega;
    float claro = max(step(0.999, ya), step((q.x + w * 0.5) / w, ya) * step(0.0001, ya));
    float filo = clamp(0.5 + d + grosor, 0.0, 1.0) * (1.0 - junto) * mix(0.34, 0.95, step(0.0001, ya) * step(ya, 0.999)) * (1.0 - step(0.999, ya) * 0.6);
    float punta = clamp(1.2 - abs(p.x - va * w) / max(1.0, grosor), 0.0, 1.0) * step(0.0001, ya) * step(ya, 0.999);
    vec3 x = mix(c * mix(0.13, 1.0, claro), vec3(1.0), max(filo, punta));
    fragColor = vec4(x, 1.0) * o * qt_Opacity;
}
