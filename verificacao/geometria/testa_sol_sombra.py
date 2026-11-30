#!/usr/bin/env python3
"""Testa classificacao solar e, opcionalmente, raios em dois casos E4."""
import os
import shutil
import sys
import tempfile

ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), "../.."))
sys.path.insert(0, os.path.join(ROOT, "geometria"))
import gera_geometria as gg
import gera_vistas_sol_sombra as vistas


def sub(a, b):
    return tuple(a[i] - b[i] for i in range(3))


def cruz(a, b):
    return (a[1]*b[2] - a[2]*b[1],
            a[2]*b[0] - a[0]*b[2],
            a[0]*b[1] - a[1]*b[0])


def produto(a, b):
    return sum(a[i]*b[i] for i in range(3))


def intercepta(origem, direcao, tri):
    a, b, c = tri
    e1, e2 = sub(b, a), sub(c, a)
    h = cruz(direcao, e2)
    det = produto(e1, h)
    if abs(det) < 1e-12:
        return False
    inv = 1.0 / det
    s = sub(origem, a)
    u = inv * produto(s, h)
    q = cruz(s, e1)
    v = inv * produto(direcao, q)
    t = inv * produto(e2, q)
    return -1e-10 <= u <= 1 + 1e-10 and v >= -1e-10 and u + v <= 1 + 1e-10 and t > 1e-4


def testa_controle(caso, horarios):
    pontos, faces, direcao, _, _ = vistas.le_faces(caso, "0.2", 0.2)
    p = gg.le_parametros()
    dim = gg.dimensoes(p)
    casas = gg.le_casas()
    obstaculos = {}
    for nome in "ABCD":
        casa = gg.casa_geometria(nome, casas[nome], p, dim)
        obstaculos[nome] = [t for grupo in gg.superficies_casa(casa).values()
                            for t in grupo]
    raio = tuple(-x for x in direcao)
    for patch, classe, bloqueador in horarios:
        selecionadas = [f for f in faces if f[0] == patch]
        if len(selecionadas) != 4:
            raise AssertionError("numero inesperado de faces: " + patch)
        for nome, face, valor, medida in selecionadas:
            centro = tuple(sum(pontos[i][k] for i in face) / len(face)
                           for k in range(3))
            casa = nome.split("_")[1]
            bloqueios = {outro for outro, triangulos in obstaculos.items()
                         if outro != casa and any(intercepta(centro, raio, t)
                                                  for t in triangulos)}
            if medida != classe or (bloqueador and bloqueador not in bloqueios):
                raise AssertionError("{}: classe {}, obstaculos {}".format(
                    patch, medida, bloqueios))
            if bloqueador is None and bloqueios:
                raise AssertionError("{}: sol esperado, bloqueado por {}".format(
                    patch, bloqueios))


def main():
    if vistas.classifica(-1, (1, 0, 0), (1, 0, 0)) != vistas.SOL:
        raise AssertionError("face iluminada")
    if vistas.classifica(0, (1, 0, 0), (1, 0, 0)) != vistas.SOMBRA:
        raise AssertionError("sombra")
    if vistas.classifica(0, (-1, 0, 0), (1, 0, 0)) != vistas.NAO_VOLTADA:
        raise AssertionError("face oposta nao deve ser sombra")
    for q, normal in ((1.0, (1, 0, 0)), (-1.0, (-1, 0, 0)),
                      (float("nan"), (1, 0, 0))):
        try:
            vistas.classifica(q, normal, (1, 0, 0))
        except ValueError:
            continue
        raise AssertionError("fluxo inconsistente foi aceito")
    if len(sys.argv) not in (1, 3):
        raise ValueError("uso: testa_sol_sombra.py [CASO_08 CASO_17]")
    if len(sys.argv) == 3:
        try:
            vistas.direcao_caso(sys.argv[1], 0.2)
        except ValueError:
            pass
        else:
            raise AssertionError("instante solar desconhecido foi aceito")
        with tempfile.TemporaryDirectory() as pasta:
            for subdir in ("constant", "system"):
                os.mkdir(os.path.join(pasta, subdir))
            for arquivo in ("caso_janelas.json", "constant/radiationProperties",
                            "constant/boundaryRadiationProperties", "system/controlDict"):
                shutil.copyfile(os.path.join(sys.argv[1], arquivo),
                                os.path.join(pasta, arquivo))
            caminho = os.path.join(pasta, "constant", "boundaryRadiationProperties")
            with open(caminho) as f:
                propriedades = f.read()
            alterado = propriedades.replace("absorptivity (0.50);",
                                             "absorptivity (0);", 1)
            if alterado == propriedades:
                raise AssertionError("teste nao encontrou absortividade")
            with open(caminho, "w") as f:
                f.write(alterado)
            try:
                vistas.direcao_caso(pasta, 0.2, 0.2)
            except ValueError:
                pass
            else:
                raise AssertionError("absortividade nula foi aceita")
        testa_controle(sys.argv[1], (
            ("casa_A_janela_leste", vistas.SOMBRA, "C"),
            ("casa_B_janela_leste", vistas.SOL, None)))
        testa_controle(sys.argv[2], (
            ("casa_C_janela_oeste_terreo", vistas.SOMBRA, "A"),
            ("casa_C_janela_oeste_superior", vistas.SOL, None),
            ("casa_D_janela_oeste", vistas.SOMBRA, "B")))
    print("OK: classificacao e verificacao geometrica independente")


if __name__ == "__main__":
    main()
