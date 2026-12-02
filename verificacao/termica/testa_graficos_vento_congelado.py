#!/usr/bin/env python3
"""Verifica integridade e representacao das series de comparacao."""
import copy
from unittest.mock import patch

import graficos_vento_congelado as graficos


def main():
    amostras = []
    for casa, pavimento in (("A", "terreo"), ("B", "terreo"),
                             ("C", "terreo"), ("C", "superior"),
                             ("D", "terreo")):
        for q in range(4):
            for tempo in (1, 2):
                amostras.append({"zona": "{}/{}_q{}".format(casa, pavimento, q),
                                 "tempo_s": tempo, "referencia_K": 293.15,
                                 "congelado_K": 292.65, "diferenca_K": -0.5})
    dados = {"intervalo_s": 1, "fim_s": 2, "amostras_zonas": amostras,
             "temperatura_externa": [
                 {"tempo_s": t, "max_abs": 1.0, "rms": 0.5} for t in (1, 2)]}
    grupos, externo = graficos.organiza(dados)
    assert len(grupos) == 5 and len(externo) == 2
    casas = {"A": "NO", "B": "SO", "C": "NE", "D": "SE"}
    for diferencas in (False, True):
        with patch.object(graficos.plt.Figure, "savefig"), patch.object(graficos.plt, "close"):
            graficos.grafico_zonas(grupos, casas, "ignorado.png", diferencas)
            fig = graficos.plt.gcf()
        linhas = fig.axes[0].lines
        assert len(fig.axes) == 5
        assert len(linhas) == (5 if diferencas else 8)
        assert list(linhas[0].get_ydata()) == ([-0.5, -0.5] if diferencas else [20.0, 20.0])
        if not diferencas:
            assert list(linhas[1].get_ydata()) == [19.5, 19.5]
        graficos.plt.close(fig)
    for alteracao in ("ausente", "sinal", "nao_finito"):
        invalido = copy.deepcopy(dados)
        if alteracao == "ausente":
            invalido["amostras_zonas"].pop()
        elif alteracao == "sinal":
            invalido["amostras_zonas"][0]["diferenca_K"] = 0.5
        else:
            invalido["temperatura_externa"][0]["rms"] = float("nan")
        try:
            graficos.organiza(invalido)
        except ValueError:
            pass
        else:
            raise AssertionError("dados invalidos aceitos: " + alteracao)
    print("testa_graficos_vento_congelado: OK")


if __name__ == "__main__":
    main()
