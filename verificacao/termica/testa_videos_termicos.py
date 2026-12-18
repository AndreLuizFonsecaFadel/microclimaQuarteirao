#!/usr/bin/env python3
"""Verifica integridade das series e escala fixa dos videos termicos."""
import json
import os
import sys
import tempfile
from unittest.mock import patch

RAIZ = os.path.normpath(os.path.join(os.path.dirname(__file__), "../.."))
sys.path.insert(0, os.path.join(RAIZ, "geometria"))
import gera_vistas_termicas_paralelas as vistas
import rosa_dos_ventos


def main():
    vertices = rosa_dos_ventos.vertices_rosa(0, 0, 10)
    assert len(vertices) == 16
    for indice in range(0, 16, 2):
        x, y = vertices[indice]
        assert abs((x * x + y * y) ** 0.5 - (10 if indice % 4 == 0 else 6.5)) < 1e-10
    assert [p[2] for p in rosa_dos_ventos.CARDINAIS] == ["N", "L", "S", "O"]
    superficies = [
        ("casa_A_parede", [(-10, 10, 0), (-4, 15, 2)], 20.0, 0.0),
        ("casa_B_parede", [(-10, -15, 0), (-4, -10, 2)], 20.0, 0.0),
        ("casa_C_parede", [(4, 10, 0), (10, 15, 2)], 20.0, 0.0),
        ("casa_D_parede", [(4, -15, 0), (10, -10, 2)], 20.0, 0.0),
    ]
    casas = vistas.identifica_casas(superficies)
    assert casas == {"A": "NO", "B": "SO", "C": "NE", "D": "SE"}
    assert vistas.identifica_casas(superficies + [
        ("terreno_grama", [(-20, -20, 0), (20, -20, 0)], 20.0, 0.0)]) == casas
    recorte = vistas.recorta_primeira_malha([
        ("garagem_A", [(30, 60, 0), (31, 60, 0)], 20.0, 0.0),
        ("terreno_grama", [(0, 0, 0), (1, 0, 0)], 20.0, 0.0),
        ("rua_asfalto", [(30, 60, 0), (31, 60, 0)], 20.0, 0.0)])
    assert [face[0] for face in recorte] == ["garagem_A", "terreno_grama"]
    assert [vistas.rotulo_zona("C terreo_q{}".format(i), casas) for i in range(4)] == [
        "NE-T/SO", "NE-T/NO", "NE-T/SE", "NE-T/NE"]
    assert vistas.rotulo_zona("C superior_q2", casas) == "NE-S/SE"
    assert vistas.rotulo_zona("D terreo_q3", casas) == "SE-T/NE"
    with tempfile.TemporaryDirectory() as caso:
        os.makedirs(os.path.join(caso, "0"))
        with open(os.path.join(caso, "0", "U"), "w") as f:
            f.write("boundaryField\n{\n sul\n {\n type atmBoundaryLayerInletVelocity;\n"
                    " flowDir (0 1 0); Uref 0.25; Zref 10;\n }\n}\n")
        assert vistas.vento_referencia(caso) == (
            "Vento de entrada: sul → norte | Uref = 0.25 m/s a 10 m")
        with open(os.path.join(caso, "vento_congelado.json"), "w") as f:
            json.dump({"tempo_vento_s": 36000}, f)
        assert vistas.vento_referencia(caso).endswith(
            "campo fixo da referencia em t = 36000 s")
        trocas = os.path.join(caso, "termica_trocas")
        os.makedirs(trocas)
        grafico = os.path.join(caso, "interno.png")
        for indice in (1, 2):
            dados = {"tempo_transiente_s": float(indice),
                     "casas": [{"nome": "A", "temperatura_ar_interno_K": 293.15}]}
            with open(os.path.join(trocas, "troca_{:04d}.json".format(indice)), "w") as f:
                json.dump(dados, f)
        vistas.desenha_temperaturas_internas(caso, 2, "teste", grafico)
        if not os.path.isfile(grafico):
            raise AssertionError("grafico ausente")
        try:
            vistas.desenha_temperaturas_internas(caso, 3, "teste", grafico)
        except ValueError as erro:
            if "final ausente" not in str(erro):
                raise
        else:
            raise AssertionError("serie incompleta aceita")
        for indice in (1, 2):
            dados = {"tempo_transiente_s": float(indice), "casas": [
                {"nome": nome, "zonas": [
                    {"nome": "terreo_q{}".format(q), "temperatura_ar_interno_K": 293.15}
                    for q in range(4)]}
                for nome in ("C", "D")]}
            with open(os.path.join(trocas, "troca_{:04d}.json".format(indice)), "w") as f:
                json.dump(dados, f)
        legendas = []
        legenda_original = vistas.plt.Axes.legend

        def verifica_legenda(eixo, *args, **kwargs):
            legendas.extend(linha.get_label() for linha in eixo.lines)
            return legenda_original(eixo, *args, **kwargs)

        with patch.object(vistas.plt.Axes, "legend", verifica_legenda):
            vistas.desenha_temperaturas_internas(caso, 2, "teste", grafico, superficies)
        assert set(legendas) == {
            "{}-T/{}".format(casa, quadrante)
            for casa in ("NE", "SE") for quadrante in ("SO", "NO", "SE", "NE")}
        face = [("casa_A_parede", [(0, 0, 0), (2, 0, 0), (0, 2, 3)], 20.0, 2.0)]
        with patch.object(vistas.plt, "close"):
            vistas.desenha(face, "temperatura", "teste", grafico)
            figura = vistas.plt.gcf()
        for eixo in figura.axes[:2]:
            intervalos = (eixo.get_xlim3d(), eixo.get_ylim3d(), eixo.get_zlim3d())
            tamanhos = [fim - inicio for inicio, fim in intervalos]
            assert max(tamanhos) - min(tamanhos) < 1e-10
        vistas.plt.close(figura)
        with patch.object(vistas.plt, "close"):
            vistas.desenha_comparativo(
                face, "teste", grafico,
                {"temperatura": (19.0, 21.0), "solar": (0.0, 3.0)},
                "vento de teste")
            figura = vistas.plt.gcf()
        assert len(figura.axes) == 5
        eixos_3d = [eixo for eixo in figura.axes if hasattr(eixo, "azim")]
        assert len(eixos_3d) == 2
        assert set(eixo.azim for eixo in eixos_3d) == {vistas.AZIMUTE_NORTE_ACIMA}
        assert set(eixo.elev for eixo in eixos_3d) == {vistas.ELEVACAO_OBSERVADOR}
        rosa = figura.axes[-1]
        assert rosa.get_xlim()[0] < rosa.get_xlim()[1]
        vistas.plt.close(figura)
        with patch.object(vistas.plt, "close"):
            vistas.desenha_comparativo(
                face, "teste", grafico,
                {"temperatura": (19.0, 21.0), "solar": (0.0, 3.0)},
                "vento de teste", invertida=True)
            figura = vistas.plt.gcf()
        eixos_3d = [eixo for eixo in figura.axes if hasattr(eixo, "azim")]
        assert set(eixo.azim for eixo in eixos_3d) == {vistas.AZIMUTE_SUL_ACIMA}
        assert figura.axes[-1].get_xlim()[0] > figura.axes[-1].get_xlim()[1]
        vistas.plt.close(figura)
        faces = [("casa_A", [(0, 0, 0), (1, 0, 0), (0, 1, 0)], 20.0, 2.0)]
        try:
            vistas.desenha(faces, "solar", "teste", grafico, (0.0, 1.0))
        except ValueError as erro:
            if "escala fixa" not in str(erro):
                raise
        else:
            raise AssertionError("escala que corta valores aceita")
    print("testa_videos_termicos: OK")


if __name__ == "__main__":
    main()
