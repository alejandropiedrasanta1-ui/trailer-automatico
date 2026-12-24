#version 440
// (23-dic) EL MOSAICO, mitad 2: cómo se ve cada cuadro. Su foto con las esquinas curvas y, según lo que dijo la IA: apagado (ya
// lo tiene y aún no contesta), a color (sirve), con su raya de oro (un momento clave) u oscuro con la raya roja (no sirve). Los
// que se quedan atrás pierden luz y foco. Con `retrato`, entre todos forman una foto: cada uno toma el color del pedazo que le toca.
// Lo de cada uno lo trae mosaico.vert; el bloque de números es el mismo en los dos.
layout(location = 0) in vec2 esq;
layout(location = 1) in vec4 lleva;
layout(location = 2) in vec4 donde;
layout(location = 3) in vec4 como;
layout(location = 4) in float brillo;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float n;
    float g;
    float reparte;
    float cw;
    float ch;
    float dx;
    float dw;
    float dy;
    float dp;
    float dh;
    float mx;
    float my;
    float mw;
    float curva;
    float gira;
    float tw;
    float pc;
    float pf;
    float capa;
    float retrato;
    float rx;
    float ry;
    float rw;
    float rh;
    vec4 oro;
    vec4 rojo;
};
layout(binding = 2) uniform sampler2D h0;
layout(binding = 3) uniform sampler2D h1;
layout(binding = 4) uniform sampler2D h2;
layout(binding = 5) uniform sampler2D h3;
layout(binding = 6) uniform sampler2D foto;

// (color, cuánto tapa): 1 visto sin contestar · 2 sirve · 3 momento clave · 4 no sirve (mosaico_dia: VISTO, SIRVE, CLAVE, FUERA)
vec4 estado(float k, vec3 c, float hay) {
    if (k < 0.5) return vec4(0.0);
    if (hay < 0.5) return vec4(1.0, 1.0, 1.0, 0.055);
    float gris = dot(c, vec3(0.30, 0.59, 0.11));
    if (k < 1.5) return vec4(mix(vec3(gris), c, 0.35) * 0.34, 1.0);
    if (k < 3.5) return vec4(c, 1.0);
    return vec4(mix(vec3(gris), c, 0.28) * vec3(0.44, 0.28, 0.26), 1.0);
}

void main() {
    // cuántos píxeles de pantalla mide el cuadro (aunque vaya girado). Las derivadas, antes de soltar nada
    float ancho = como.w, alto = ancho * ch / cw;
    float px = 1.0 / max(length(vec2(dFdx(esq.x), dFdy(esq.x))), 0.00001);
    if (abs(lleva.x - floor(lleva.x + 0.5)) > 0.002) discard;         // el hueco entre dos cuadros
    float fino = px / max(ancho, 0.01);                               // píxeles por punto del lienzo
    // las esquinas curvas y un respiro entre uno y otro, a cualquier tamaño
    vec2 t = vec2(ancho, alto), q = abs(esq - 0.5) * t;
    float aire = clamp(ancho * 0.024, 0.5, 3.0), r = clamp(ancho * 0.07, 1.2, 9.0);
    vec2 d = q - (t * 0.5 - aire - r);
    float borde = length(max(d, 0.0)) + min(max(d.x, d.y), 0.0) - r;
    float cob = clamp(0.5 - borde * fino, 0.0, 1.0);
    if (cob <= 0.0) discard;

    float lod = max(0.0, log2(tw / px)) + 2.2 * clamp(1.0 - brillo * 2.2, 0.0, 1.0);      // (los de atrás, también fuera de foco)
    vec2 dentro = donde.zw * 0.75 * exp2(min(lod, 3.0)) / vec2(tw, tw * ch / cw);          // sin tocar la foto de al lado
    vec2 uv = donde.xy + clamp(esq * donde.zw, dentro, donde.zw - dentro);
    vec4 f = lleva.y < 0.5 ? textureLod(h0, uv, lod) : lleva.y < 1.5 ? textureLod(h1, uv, lod)
           : lleva.y < 2.5 ? textureLod(h2, uv, lod) : textureLod(h3, uv, lod);
    vec3 v = f.a > 0.01 ? f.rgb / f.a : vec3(0.0);
    float hay = step(0.5, f.a);
    vec4 c = mix(estado(como.x < 0.5 ? como.y : como.x, v, hay), estado(como.y, v, hay), como.z);

    // su raya: de oro (momento clave) o roja (no sirve). En los muy chicos no se lee: solo ensucia
    float raya = max(1.1, alto * 0.06);
    float pone = step(2.5, como.y) * hay * smoothstep(26.0, 44.0, ancho) * (como.x == como.y ? 1.0 : smoothstep(0.55, 1.0, como.z));
    float en = clamp((esq.y * alto - (alto - aire - raya)) * fino + 0.5, 0.0, 1.0) * pone;
    c = mix(c, vec4(como.y > 3.5 ? rojo.rgb : oro.rgb, 1.0), en);

    if (retrato > 0.001) {
        vec2 en_foto = (lleva.zw - vec2(rx, ry)) / vec2(rw, rh);
        vec3 pide = textureLod(foto, clamp(en_foto, 0.0, 1.0), 0.0).rgb;
        float suyo = dot(v, vec3(0.30, 0.59, 0.11));
        c = mix(c, vec4(pide * (0.66 + 0.68 * suyo), 1.0), retrato);
    }
    c.rgb *= brillo;
    float a = c.a * cob * qt_Opacity * min(1.0, 0.18 + brillo);
    fragColor = vec4(c.rgb * a, a);
}
