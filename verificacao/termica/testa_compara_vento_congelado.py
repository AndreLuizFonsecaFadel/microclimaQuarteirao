#!/usr/bin/env python3
"""Testa selecao temporal e comparacao das 20 zonas."""
import json
import os
import tempfile

import compara_vento_congelado as compara


def escreve_caso(caso, diferenca):
    pasta = os.path.join(caso, "termica_trocas")
    os.makedirs(pasta)
    for indice, tempo in enumerate((0.2, 0.5, 0.8, 1.0), 1):
        casas = []
        for casa in ("A", "B", "C", "D"):
            casas.append({"nome": casa, "zonas": [
                {"nome": "q{}".format(i),
                 "temperatura_ar_interno_K": 293.0 + tempo + diferenca}
                for i in range(5)]})
        with open(os.path.join(pasta, "troca_{:04d}.json".format(indice)), "w") as f:
            json.dump({"tempo_transiente_s": tempo, "casas": casas}, f)
    for tempo in ("0.5", "1"):
        os.makedirs(os.path.join(caso, tempo))
        with open(os.path.join(caso, tempo, "T"), "w") as f:
            f.write("internalField nonuniform List<scalar> 2 ({} {});\n".format(
                293.0 + diferenca, 294.0 + diferenca))


def main():
    with tempfile.TemporaryDirectory() as pasta:
        referencia = os.path.join(pasta, "ref")
        congelado = os.path.join(pasta, "teste")
        escreve_caso(referencia, 0.0)
        escreve_caso(congelado, 0.25)
        resultado = compara.compara(referencia, congelado, 1.0, 0.5)
        assert len(resultado["amostras_zonas"]) == 40
        assert all(abs(z["diferenca_max_abs_K"] - 0.25) < 1e-12
                   for z in resultado["zonas"].values())
        assert all(abs(t["max_abs"] - 0.25) < 1e-12
                   for t in resultado["temperatura_externa"])
        try:
            list(compara.seleciona(compara.trocas(referencia), [0.6]))
        except ValueError:
            pass
        else:
            raise AssertionError("instante sem troca nao foi rejeitado")
    print("OK: comparacao em multiplos tempos e instante ausente")


if __name__ == "__main__":
    main()
