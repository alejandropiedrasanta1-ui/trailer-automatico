#version 440
// (23-dic) EL MOSAICO, mitad 1: dónde va cada cuadro. Una sola malla de 2·n − 1 columnas y una fila (GridMesh): las columnas
// pares son los cuadros (cada uno con sus cuatro esquinas) y las impares, el hueco entre uno y el siguiente, que el otro
// sombreador no pinta. Así los miles de cuadros del evento vuelan cada uno por su cuenta y a la ventana le cuestan lo mismo
// que mover un número. De dónde sale, a dónde va, su tamaño y cómo está vienen en la imagen «datos»
// (interfaz/mosaico_dia.py, viaja: un punto por cuadro, ocho renglones; los números grandes, en dos bytes).
// Se compila con  python PROGRAMA/herramientas/sombreador.py PROGRAMA/interfaz/qml/mosaico.vert
layout(location = 0) in vec4 qt_Vertex;
layout(location = 1) in vec2 qt_MultiTexCoord0;
layout(location = 0) out vec2 esq;           // la esquina, de 0 a 1 en cada lado
layout(location = 1) out vec4 lleva;         // su número (para saltarse los huecos) · su hoja · dónde está en el lienzo
layout(location = 2) out vec4 donde;         // su sitio en la hoja: x, y, ancho, alto
layout(location = 3) out vec4 como;          // cómo estaba · cómo queda · cuánto va · su ancho en puntos
layout(location = 4) out float brillo;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float n;             // cuántos cuadros
    float g;             // el viaje, de 0 a 1
    float reparte;       // cuánto se escalonan (0 todos a la vez)
    float cw;            // un cuadro a tamaño 1, en puntos del lienzo
    float ch;
    float dx;            // la tira del día: dónde empieza, cuánto mide, su primera fila, lo que baja cada una y su alto
    float dw;
    float dy;
    float dp;
    float dh;
    float mx;            // el centro y la mitad de lo ancho de lo que se curva
    float my;
    float mw;
    float curva;         // 0 pared recta · 1 curva, como dentro de un tambor
    float gira;          // a dónde mira la cámara (−1 a 1)
    float tw;            // el ancho de un cuadro en su hoja, en píxeles
    float pc;            // columnas y filas de cada hoja
    float pf;
    float capa;          // 0 los de atrás · 1 los que van delante
    float retrato;       // 0 cada cuadro con lo suyo · 1 entre todos forman una foto (en qué rectángulo: rx, ry, rw, rh)
    float rx;
    float ry;
    float rw;
    float rh;
    vec4 oro;
    vec4 rojo;
};
layout(binding = 1) uniform sampler2D datos;
out gl_PerVertex { vec4 gl_Position; };

const vec4 CAJA = vec4(-290.0, -160.0, 1730.0, 960.0);      // mosaico_dia.CAJA
vec3 lee(float i, float f) { return floor(textureLod(datos, vec2((i + 0.5) / n, (f + 0.5) / 8.0), 0.0).rgb * 255.0 + 0.5); }
float dos(vec3 v) { return (v.r * 256.0 + v.g) / 65535.0; }

void main() {
    float c = floor(qt_MultiTexCoord0.x * (2.0 * n - 1.0) + 0.5);
    float i = floor(c * 0.5);
    vec2 k = vec2(c - 2.0 * i, floor(qt_MultiTexCoord0.y + 0.5));

    vec3 d0 = lee(i, 0.0), d1 = lee(i, 1.0), d2 = lee(i, 2.0), d3 = lee(i, 3.0), d4 = lee(i, 4.0), d5 = lee(i, 5.0), d6 = lee(i, 6.0);
    vec3 d7 = lee(i, 7.0);
    float antes = d2.b, ahora = d5.b, tarda = d3.b / 255.0, azar = d6.b / 255.0 - 0.5, delante = d7.r;

    // cada uno a su hora, con salida suave y llegada más suave todavía
    float t = clamp(g * (1.0 + reparte) - tarda * reparte, 0.0, 1.0);
    float e = t < 0.5 ? 4.0 * t * t * t : 1.0 - pow(-2.0 * t + 2.0, 3.0) * 0.5;
    float vuela = sin(3.14159265 * e);

    vec2 de = CAJA.xy + vec2(dos(d1), dos(d2)) * CAJA.zw;
    vec2 a = CAJA.xy + vec2(dos(d4), dos(d5)) * CAJA.zw;
    if (mod(d7.b, 2.0) > 0.5) de.x = dx + dos(d1) * dw;              // (por horas: x va sobre la tira, de 0 a 1)
    if (d7.b > 1.5) a.x = dx + dos(d4) * dw;
    float sde = dos(d3) * 8.0, sa = dos(d6) * 8.0;                   // mosaico_dia.TAM_MAX
    if (antes < 0.5) {                       // nace: sale de su toma, en la tira del día
        de = vec2(dx + dos(d0) * dw, dy + d0.b * dp + 0.5 * dh);
        sde = dh * 0.7 / ch;
    }
    vec2 v = a - de;
    float lejos = length(v);
    // el camino, un arco (cada uno por su lado) y, a media vuelta, más cerca de quien mira
    vec2 centro = mix(de, a, e) + vec2(-v.y, v.x) * azar * 0.36 * vuela;
    float s = mix(sde, sa, e) * (1.0 + min(1.1, lejos / 420.0) * vuela * 0.8);
    float giro = azar * 1.1 * vuela * min(1.0, lejos / 260.0);
    if (antes < 0.5) s *= smoothstep(0.0, 0.06, t);                  // (quieto en la tira no se ve: esa es la de siempre)

    vec2 medio = vec2(cw, ch) * s * 0.5;
    vec2 p = (k * 2.0 - 1.0) * medio;
    p = vec2(p.x * cos(giro) - p.y * sin(giro), p.x * sin(giro) + p.y * cos(giro)) + centro;

    // la pared, curva: los lados se vienen hacia quien mira
    float u = (p.x - mx) / mw + gira * 0.30 * curva;
    float z = 1.0 + curva * 0.22 * (u * u - 0.45);
    p = vec2(mx, my) + (p - vec2(mx, my)) * z;

    if ((capa > 0.5 ? delante < 0.5 : delante > 0.5) || (ahora < 0.5 && antes < 0.5)) p = vec2(-9999.0);

    float por = pc * pf, hoja = floor(i / por), q = i - hoja * por;
    esq = k;
    lleva = vec4(i, hoja, p);
    donde = vec4(mod(q, pc) / pc, floor(q / pc) / pf, 1.0 / pc, 1.0 / pf);
    como = vec4(antes, ahora, e, 2.0 * medio.x * z);
    brillo = mix(antes < 0.5 ? d4.b : d1.b, d4.b, e) / 200.0;
    gl_Position = qt_Matrix * vec4(p, 0.0, 1.0);
}
