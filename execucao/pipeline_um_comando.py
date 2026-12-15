#!/usr/bin/env python3
"""Pipeline de um comando: caso de malha pronto -> CFD termico acoplado submetido.

Encadeia, parando no primeiro erro:
  0. pre-voo (nada e escrito): referencia e caso de malha existentes (este sem ``processor*``), destinos
     inexistentes, bibliotecas ``.so`` presentes, composicao termica valida
     (``--composicao``), OpenFOAM carregado e ``sbatch`` disponivel;
  1. ``prepara_solo_cad.py``   (omitido com ``--sem-solo``): chao acoplado;
  2. ``prepara_vento_congelado.py``: caso termico sobre o vento da referencia;
  2b. ``--solar-A``: troca o coeficiente A do ``fairWeather`` (W/m2) em
     ``constant/radiationProperties`` do caso novo (o caso de origem nao muda);
  3. ``submete_termico_adaptativo.sh``: simulacao MPI + reconstrucao (afterok).

Saidas: ``<prefixo>_malha`` (com solo) e ``<prefixo>_vento_congelado``; o
manifesto ``pipeline_um_comando.json`` do caso final guarda comandos, sha256 das
bibliotecas e os jobs. ``--simular`` roda so o pre-voo e imprime o plano.

Uso:
  source <raiz>/ativar_v2606.sh
  python3 execucao/pipeline_um_comando.py REFERENCIA CASO_MALHA PREFIXO \
      [--composicao composicao.json] [--tempo HH:MM:SS] [--simular]
"""
import argparse
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
BIBLIOTECAS_PADRAO = os.path.join(RAIZ, "workspace", "bibliotecas_microclima_solo")
SOS = ("libmicroclimaZonas.so", "libmicroclimaAcoplamentoEsparso.so",
       "libmicroclimaControlePasso.so")


class PreVoo(Exception):
    pass


def sha256(caminho):
    resumo = hashlib.sha256()
    with open(caminho, "rb") as arquivo:
        for bloco in iter(lambda: arquivo.read(1 << 20), b""):
            resumo.update(bloco)
    return resumo.hexdigest()


def valida_composicao(caminho):
    sys.path.insert(0, os.path.join(RAIZ, "termica"))
    import composicao_termica
    with open(caminho) as arquivo:
        doc = json.load(arquivo)
    contrato = composicao_termica.compoe(doc)
    return {"zonas": sum(len(c["zonas"]) for c in contrato["casas"]),
            "componentes": sum(len(z["componentes"]) for c in contrato["casas"]
                               for z in c["zonas"])}


def pre_voo(args, destino_malha, destino_cfd):
    problemas = []
    for rotulo, caminho in (("referencia", args.referencia), ("caso_malha", args.caso_malha)):
        if not os.path.isdir(caminho):
            problemas.append("{} nao existe: {}".format(rotulo, caminho))
        elif rotulo == "caso_malha" and glob.glob(os.path.join(caminho, "processor[0-9]*")):
            problemas.append("{} ja decomposto: {}".format(rotulo, caminho))
    if not os.path.isfile(os.path.join(args.caso_malha, "constant", "polyMesh", "boundary")):
        problemas.append("caso_malha sem constant/polyMesh/boundary")
    destinos = [destino_cfd] if args.sem_solo else [destino_malha, destino_cfd]
    for destino in destinos:
        if os.path.exists(destino):
            problemas.append("destino existe (nao sobrescrevo): " + destino)
    for so in SOS:
        if not os.path.isfile(os.path.join(args.bibliotecas, so)):
            problemas.append("biblioteca ausente: " + os.path.join(args.bibliotecas, so))
    resumo_composicao = None
    if args.composicao:
        try:
            resumo_composicao = valida_composicao(args.composicao)
        except (ValueError, OSError, KeyError) as erro:
            problemas.append("composicao invalida: {}".format(erro))
    if not args.simular:
        if "WM_PROJECT_DIR" not in os.environ:
            problemas.append("OpenFOAM nao carregado (source ativar_v2606.sh)")
        if shutil.which("sbatch") is None:
            problemas.append("sbatch indisponivel")
    if problemas:
        raise PreVoo("\n".join(problemas))
    return resumo_composicao


def ajusta_solar_a(caso, valor):
    """Troca a linha ``A <num>;`` do solarLoadCoeffs; recusa se nao houver exatamente uma."""
    caminho = os.path.join(caso, "constant", "radiationProperties")
    with open(caminho) as arquivo:
        texto = arquivo.read()
    padrao = re.compile(r"^(\s*A\s+)[-+0-9.eE]+(\s*;)", re.MULTILINE)
    if len(padrao.findall(texto)) != 1:
        raise ValueError("esperava uma unica linha 'A <valor>;' em " + caminho)
    anterior = padrao.search(texto).group(0).split()[1].rstrip(";")
    with open(caminho, "w") as arquivo:
        arquivo.write(padrao.sub(lambda m: m.group(1) + repr(valor) + m.group(2), texto))
    return anterior


def plano(args, destino_malha, destino_cfd):
    py = sys.executable
    passos = []
    origem_malha = args.caso_malha
    if not args.sem_solo:
        comando = [py, os.path.join(RAIZ, "execucao", "prepara_solo_cad.py"),
                   args.caso_malha, destino_malha,
                   "--temperatura-profunda", repr(args.temperatura_profunda)]
        if args.sem_faixas:
            comando.append("--sem-faixas")
        if args.fracao_evaporativa_grama:
            comando.extend(["--fracao-evaporativa-grama",
                            repr(args.fracao_evaporativa_grama)])
        if args.absortancia_telhado is not None:
            comando.extend(["--absortancia-telhado", repr(args.absortancia_telhado)])
        passos.append(("solo", comando))
        origem_malha = destino_malha
    comando = [py, os.path.join(RAIZ, "execucao", "prepara_vento_congelado.py"),
               args.referencia, destino_cfd, "--caso-malha", origem_malha,
               "--intervalo-trocas", str(args.intervalo_trocas),
               "--tempo-vento", repr(args.tempo_vento)]
    if not args.sem_solo or os.path.exists(os.path.join(args.caso_malha, "solo_cad.json")):
        comando.append("--remapa-tolerante")
    passos.append(("vento_congelado", comando))
    if args.solar_a is not None:
        passos.append(("ajuste_solar", ["A=" + repr(args.solar_a)]))
    envio = ["bash", os.path.join(RAIZ, "execucao", "submete_termico_adaptativo.sh"),
             "--tempo", args.tempo, destino_cfd]
    passos.append(("submissao", envio))
    return passos


def main():
    analisador = argparse.ArgumentParser(description=__doc__,
                                         formatter_class=argparse.RawDescriptionHelpFormatter)
    analisador.add_argument("referencia", help="caso de vento resolvido (ultimo tempo = vento)")
    analisador.add_argument("caso_malha", help="caso de malha preparado, sem processor*")
    analisador.add_argument("prefixo", help="<prefixo>_malha e <prefixo>_vento_congelado")
    analisador.add_argument("--composicao", help="composicao_termica JSON, validada no pre-voo")
    analisador.add_argument("--sem-solo", action="store_true")
    analisador.add_argument("--sem-faixas", action="store_true")
    analisador.add_argument("--temperatura-profunda", type=float, default=293.15)
    analisador.add_argument("--tempo-vento", type=float, default=36000.0)
    analisador.add_argument("--intervalo-trocas", type=int, default=100)
    analisador.add_argument("--tempo", default="06:00:00", help="walltime da simulacao")
    analisador.add_argument("--solar-a", type=float,
                            help="coeficiente A do fairWeather (W/m2) no caso novo")
    analisador.add_argument("--fracao-evaporativa-grama", type=float, default=0.0,
                            help="HIPOTESE opt-in: fracao da radiacao da grama removida como latente")
    analisador.add_argument("--absortancia-telhado", type=float,
                            help="HIPOTESE opt-in: absortancia de telha/laje de cobertura")
    analisador.add_argument("--bibliotecas", default=BIBLIOTECAS_PADRAO)
    analisador.add_argument("--simular", action="store_true")
    args = analisador.parse_args()
    for nome in ("referencia", "caso_malha", "prefixo", "bibliotecas", "composicao"):
        if getattr(args, nome):
            setattr(args, nome, os.path.abspath(getattr(args, nome)))
    destino_malha = args.prefixo + "_malha"
    destino_cfd = args.prefixo + "_vento_congelado"

    try:
        resumo = pre_voo(args, destino_malha, destino_cfd)
    except PreVoo as erro:
        print("PRE-VOO FALHOU:\n" + str(erro), file=sys.stderr)
        return 1
    print("pre-voo ok" + ("; composicao: {}".format(resumo) if resumo else ""))
    passos = plano(args, destino_malha, destino_cfd)
    if args.simular:
        for nome, comando in passos:
            print("[{}] {}".format(nome, " ".join(comando)))
        return 0

    ambiente = dict(os.environ, MQC_BIBLIOTECAS=args.bibliotecas)
    executados = []
    saida_submissao = ""
    for nome, comando in passos:
        print("[{}] {}".format(nome, " ".join(comando)), flush=True)
        if nome == "ajuste_solar":
            anterior = ajusta_solar_a(destino_cfd, args.solar_a)
            print("A: {} -> {!r}".format(anterior, args.solar_a))
            executados.append({"passo": nome, "comando": comando, "A_anterior": anterior})
            continue
        resultado = subprocess.run(comando, env=ambiente, stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, universal_newlines=True)
        print(resultado.stdout, end="")
        if resultado.returncode != 0:
            print("ERRO no passo {} (codigo {}); passos anteriores permanecem em disco".format(
                nome, resultado.returncode), file=sys.stderr)
            return resultado.returncode
        executados.append({"passo": nome, "comando": comando})
        if nome == "submissao":
            saida_submissao = resultado.stdout
    jobs = dict(linha.split("=", 1) for linha in saida_submissao.splitlines()
                if linha.startswith(("simulacao=", "reconstrucao=")))
    manifesto = {"versao": "pipeline-um-comando-0.1", "passos": executados, "jobs": jobs,
                 "bibliotecas": {so: sha256(os.path.join(args.bibliotecas, so)) for so in SOS},
                 "composicao": resumo}
    with open(os.path.join(destino_cfd, "pipeline_um_comando.json"), "x") as arquivo:
        json.dump(manifesto, arquivo, indent=2, sort_keys=True)
        arquivo.write("\n")
    print("jobs: {}".format(jobs))
    return 0


if __name__ == "__main__":
    sys.exit(main())
