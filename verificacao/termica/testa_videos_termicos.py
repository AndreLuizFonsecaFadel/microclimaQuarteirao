#!/usr/bin/env python3
"""Verifica integridade das series e escala fixa dos videos termicos."""
import json
import os
import sys
import tempfile

RAIZ = os.path.normpath(os.path.join(os.path.dirname(__file__), "../.."))
sys.path.insert(0, os.path.join(RAIZ, "geometria"))
import gera_vistas_termicas_paralelas as vistas


def main():
    with tempfile.TemporaryDirectory() as caso:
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
