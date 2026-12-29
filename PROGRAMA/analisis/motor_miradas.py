# -*- coding: utf-8 -*-
"""motor_miradas.py - A dónde mira cada cara de una foto (29-dic, mejora 3242). Corre en el Python de las IA (DATOS/ia/motor), aparte
del programa; lo llama miradas_ia.py. Solo necesita torch, numpy y OpenCV: ni timm ni torchvision ni nada que instalar.

    python motor_miradas.py <carpeta del modelo>

Líneas JSON por stdin / stdout: {"f": foto, "caras": [[x, y, ancho, alto], ...]} (de 0 a 1) -> {"m": [[x, y, fuerza, dentro], ...]}, a dónde
mira cada una: el punto de la foto, lo claro que está (0-1) y si lo que mira sale en la foto (0-1). {"error": ...} si no se pudo.
La primera línea que sale es {"listo": 1}.

Gaze-LLE (Ryan, Bati, Lee, Bolya, Hoffman y Rehg, CVPR 2025; https://github.com/fkryan/gazelle), licencia MIT, sobre DINOv2 ViT-L/14
(Meta, Apache-2.0). Las capas llevan los nombres de sus pesos; el código es el suyo reducido a lo que se usa. Los pesos se leen con
weights_only: no pueden ejecutar nada."""
import json
import math
import os
import sys

LADO = 448
PARCHE = 14
N = LADO // PARCHE             # 32 x 32 parches


def modelo(carpeta, torch):
    import torch.nn as nn
    F = nn.functional

    class Atencion(nn.Module):
        def __init__(self, d, cabezas, sesgo):
            super().__init__()
            self.h, self.qkv, self.proj = cabezas, nn.Linear(d, 3 * d, bias=sesgo), nn.Linear(d, d)

        def forward(self, x):
            b, n, c = x.shape
            q, k, v = self.qkv(x).reshape(b, n, 3, self.h, c // self.h).permute(2, 0, 3, 1, 4)
            return self.proj(F.scaled_dot_product_attention(q, k, v).transpose(1, 2).reshape(b, n, c))

    class Mlp(nn.Module):
        def __init__(self, d):
            super().__init__()
            self.fc1, self.fc2 = nn.Linear(d, 4 * d), nn.Linear(4 * d, d)

        def forward(self, x):
            return self.fc2(F.gelu(self.fc1(x)))

    class Escala(nn.Module):
        def __init__(self, d):
            super().__init__()
            self.gamma = nn.Parameter(torch.ones(d))

        def forward(self, x):
            return x * self.gamma

    class Bloque(nn.Module):
        def __init__(self, d, cabezas, eps, sesgo, escala):
            super().__init__()
            self.norm1, self.attn = nn.LayerNorm(d, eps=eps), Atencion(d, cabezas, sesgo)
            self.norm2, self.mlp = nn.LayerNorm(d, eps=eps), Mlp(d)
            self.ls1, self.ls2 = (Escala(d), Escala(d)) if escala else (nn.Identity(), nn.Identity())

        def forward(self, x):
            x = x + self.ls1(self.attn(self.norm1(x)))
            return x + self.ls2(self.mlp(self.norm2(x)))

    class Dino(nn.Module):                       # DINOv2 ViT-L/14
        def __init__(self, d=1024, capas=24, cabezas=16):
            super().__init__()
            self.cls_token, self.pos_embed = nn.Parameter(torch.zeros(1, 1, d)), nn.Parameter(torch.zeros(1, 1370, d))
            self.mask_token = nn.Parameter(torch.zeros(1, d))
            self.patch_embed = nn.Module()
            self.patch_embed.proj = nn.Conv2d(3, d, PARCHE, PARCHE)
            self.blocks = nn.ModuleList(Bloque(d, cabezas, 1e-6, True, True) for _ in range(capas))
            self.norm = nn.LayerNorm(d, eps=1e-6)

        def lugar(self):
            """La posición de cada parche, de 37 x 37 (con que se entrenó) a 32 x 32."""
            p, m = self.pos_embed.float(), 37
            q = F.interpolate(p[:, 1:].reshape(1, m, m, -1).permute(0, 3, 1, 2), scale_factor=((N + 0.1) / m, (N + 0.1) / m), mode="bicubic")
            return torch.cat([p[:, :1], q.permute(0, 2, 3, 1).reshape(1, N * N, -1)], 1)

        def forward(self, x):
            b = x.shape[0]
            x = self.patch_embed.proj(x).flatten(2).transpose(1, 2)
            x = torch.cat([self.cls_token.expand(b, -1, -1), x], 1) + self.lugar().to(x.dtype)
            for c in self.blocks:
                x = c(x)
            return self.norm(x)[:, 1:].transpose(1, 2).reshape(b, -1, N, N)

    class Miradas(nn.Module):
        def __init__(self, d=256):
            super().__init__()
            self.linear = nn.Conv2d(1024, d, 1)
            self.head_token, self.inout_token = nn.Embedding(1, d), nn.Embedding(1, d)
            self.register_buffer("pos_embed", lugares(d))
            self.transformer = nn.Sequential(*[Bloque(d, 8, 1e-5, False, False) for _ in range(3)])
            self.heatmap_head = nn.Sequential(nn.ConvTranspose2d(d, d, 2, 2), nn.Conv2d(d, 1, 1, bias=False), nn.Sigmoid())
            self.inout_head = nn.Sequential(nn.Linear(d, 128), nn.ReLU(), nn.Dropout(0.1), nn.Linear(128, 1), nn.Sigmoid())

        def forward(self, rasgos, caras):
            """rasgos: los de UNA foto; caras: [(x0, y0, x1, y1)] -> (mapa 64 x 64 de cada una, si lo que mira sale en la foto)."""
            x = (self.linear(rasgos) + self.pos_embed).expand(len(caras), -1, -1, -1)
            m = torch.zeros(len(caras), 1, N, N, device=x.device, dtype=x.dtype)
            for j, (x0, y0, x1, y1) in enumerate(caras):
                m[j, 0, round(y0 * N):round(y1 * N), round(x0 * N):round(x1 * N)] = 1
            x = (x + m * self.head_token.weight[:, :, None, None]).flatten(2).transpose(1, 2)
            x = self.transformer(torch.cat([self.inout_token.weight[None].expand(len(caras), -1, -1), x], 1))
            mapa = self.heatmap_head(x[:, 1:].transpose(1, 2).reshape(len(caras), -1, N, N))[:, 0]
            return mapa, self.inout_head(x[:, 0])[:, 0]

    def lugares(d):
        pe, m = torch.zeros(d, N, N), d // 2
        div = torch.exp(torch.arange(0., m, 2) * -(math.log(10000.0) / m))
        p = torch.arange(0., N)[:, None] * div
        pe[0:m:2], pe[1:m:2] = p.sin().T[:, None, :].expand(-1, N, -1), p.cos().T[:, None, :].expand(-1, N, -1)
        pe[m::2], pe[m + 1::2] = p.sin().T[:, :, None].expand(-1, -1, N), p.cos().T[:, :, None].expand(-1, -1, N)
        return pe

    def pesos(nombre):
        return torch.load(os.path.join(carpeta, nombre), map_location="cpu", weights_only=True)
    base, cabeza = Dino(), Miradas()
    base.load_state_dict(pesos("dinov2_vitl14_pretrain.pth"))
    falta = cabeza.load_state_dict({k: v for k, v in pesos("gazelle_dinov2_vitl14_inout.pt").items() if not k.startswith("backbone")}, strict=False)
    if [k for k in falta.missing_keys if k != "pos_embed"] or falta.unexpected_keys:
        raise RuntimeError("los pesos no son los de este modelo")
    return base, cabeza


def main():
    import cv2
    import numpy as np
    import torch
    cuda = torch.cuda.is_available() and os.environ.get("TRAILER_MIRADAS_CPU") != "1"
    dev, tipo = ("cuda", torch.float16) if cuda else ("cpu", torch.float32)
    base, cabeza = modelo(sys.argv[1], torch)
    base, cabeza = base.to(dev, tipo).eval(), cabeza.to(dev).float().eval()
    media, desv = np.float32([.485, .456, .406]), np.float32([.229, .224, .225])
    sal = sys.stdout
    sal.write(json.dumps({"listo": 1}) + "\n")
    sal.flush()
    for linea in sys.stdin:
        try:
            p = json.loads(linea)
            im = cv2.imdecode(np.fromfile(p["f"], np.uint8), cv2.IMREAD_REDUCED_COLOR_2)      # (derecha: OpenCV aplica el giro del EXIF)
            x = ((cv2.resize(im, (LADO, LADO), interpolation=cv2.INTER_AREA)[..., ::-1].astype(np.float32) / 255 - media) / desv).transpose(2, 0, 1)
            caras = [(max(0.0, c[0]), max(0.0, c[1]), min(1.0, c[0] + c[2]), min(1.0, c[1] + c[3])) for c in p["caras"]]
            with torch.inference_mode():
                rasgos = base(torch.from_numpy(x.copy())[None].to(dev, tipo)).float()
                mapa, dentro = cabeza(rasgos, caras)
            mapa, dentro, out = mapa.cpu().numpy(), dentro.cpu().numpy(), []
            for m, d in zip(mapa, dentro):
                f, c = np.unravel_index(int(m.argmax()), m.shape)
                out.append([round((c + .5) / m.shape[1], 3), round((f + .5) / m.shape[0], 3), round(float(m.max()), 3), round(float(d), 3)])
            r = {"m": out}
        except Exception as ex:
            r = {"error": str(ex)[:160]}
        sal.write(json.dumps(r) + "\n")
        sal.flush()


if __name__ == "__main__":
    main()
