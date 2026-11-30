#!/usr/bin/env python3
"""Exercita a transferencia conservativa usando geometria MPI real."""
import math
import os
import sys
import tempfile
from unittest import mock

RAIZ = os.path.normpath(os.path.join(os.path.dirname(__file__), "../.."))
sys.path.insert(0, os.path.join(RAIZ, "termica"))
import external_coupled_python as ext
import external_coupled_quadrantes as acoplamento
import gera_quadrantes
import quadrantes_superficie


def main(caso):
    origem = os.path.join(caso, "comms", "casasCoupled")
    blocos = ext.le_blocos_geometria(os.path.join(origem, "patchFaces"))
    pontos = acoplamento.le_geometria(os.path.join(origem, "patchPoints"), True)
    faces = acoplamento.le_geometria(os.path.join(origem, "patchFaces"), False)
    pesos, areas_geometricas = acoplamento.prepara_pesos(origem, blocos)
    contrato = gera_quadrantes.gera(caso)
    estado = acoplamento.inicializa(contrato)
    entradas = []
    real = acoplamento.multizona_quadrantes.resolve

    def captura(casa, **kwargs):
        entradas.append(casa)
        return real(casa, **kwargs)

    with tempfile.TemporaryDirectory() as pasta:
        linhas_t, linhas_qr, linhas_sol = [], [], []
        potencia_cfd = 0.0
        cruzadas = 0
        for patch, _ in blocos:
            for i, face in enumerate(faces[patch]):
                vertices = [pontos[patch][j] for j in face]
                area = sum(quadrantes_superficie.area(t)
                           for t in quadrantes_superficie.triangula(vertices))
                qdot = 0.5 + (i % 7)
                temperatura = 293.15 + (i % 5) * 0.01
                potencia_cfd += area * qdot
                linhas_t.append("{} {} {} 1".format(area, temperatura, qdot))
                linhas_qr.append("-10 0")
                linhas_sol.append("-10 0")
                cruzadas += sum(w > 0 for w in pesos[patch][i]) > 1
        for nome, linhas in (("T.out", linhas_t), ("qr.out", linhas_qr),
                             ("qprimaryRad_0.out", linhas_sol)):
            with open(os.path.join(pasta, nome), "w") as arquivo:
                arquivo.write("\n".join(linhas) + "\n")
        with mock.patch.object(acoplamento.multizona_quadrantes, "resolve",
                               side_effect=captura):
            resultado = acoplamento.processa(
                pasta, blocos, pesos, areas_geometricas, contrato, estado,
                0.2, 0.2, 1, pasta)
        if cruzadas == 0:
            raise AssertionError("teste sem faces divididas")
        potencia_zonas = sum(
            -c["area_m2"] * c["fluxo_conveccao_externo_para_superficie_W_m2"]
            for casa in entradas for zona in casa["zonas"]
            for c in zona["componentes"] if "patch_cfd" in c)
        if not math.isclose(potencia_zonas, potencia_cfd, rel_tol=1e-12):
            raise AssertionError("fluxo convectivo nao conservado")
        alvos = {}
        for casa, saida in zip(entradas, resultado["casas"]):
            for zona, zona_saida in zip(casa["zonas"], saida["zonas"]):
                superficies = {s["nome"]: s for s in zona_saida["superficies"]}
                q = int(zona["nome"].rsplit("_q", 1)[1])
                for c in zona["componentes"]:
                    if "patch_cfd" in c:
                        alvos[(c["patch_cfd"], q)] = superficies[c["nome"]][
                            "temperatura_face_externa_K"]
        recebidas = ext.separa_por_patch(
            blocos, ext.le_linhas_numericas(os.path.join(pasta, "T.in"), 3))
        indice = 0
        for patch, quantidade in blocos:
            for i in range(quantidade):
                anterior = float(linhas_t[indice].split()[1])
                alvo = sum(w * alvos[(patch, q)]
                           for q, w in enumerate(pesos[patch][i]) if w > 0)
                esperado = anterior + 0.2 * (alvo - anterior)
                if abs(recebidas[patch][i][0] - esperado) > 1e-8:
                    raise AssertionError("retorno incorreto por face")
                indice += 1
        linhas_t[0] = "999 293.15 1 1"
        with open(os.path.join(pasta, "T.out"), "w") as arquivo:
            arquivo.write("\n".join(linhas_t) + "\n")
        try:
            acoplamento.processa(pasta, blocos, pesos, areas_geometricas,
                                 contrato, estado, 0.2, 0.2, 2, pasta)
        except ValueError as erro:
            if "area por face inconsistente" not in str(erro):
                raise
        else:
            raise AssertionError("area por face inconsistente foi aceita")
    print("OK: {} faces divididas, fluxo e retorno conservativos".format(cruzadas))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("uso: testa_acoplamento_quadrantes.py CASO")
    main(sys.argv[1])
