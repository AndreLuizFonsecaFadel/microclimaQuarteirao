#!/usr/bin/env python3
"""Checkpoint conjunto do piloto serial externalCoupled."""
import hashlib
import json
import math
import os
import re
import shutil
import tempfile


RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
CAMPOS = ("T", "U", "p", "p_rgh", "phi", "k", "epsilon", "nut",
          "alphat", "qr", "qprimaryRad_0", "qreflective_0", "uniform/time")
ENTRADAS = ("system/fvSchemes", "system/fvSolution",
            "constant/radiationProperties", "constant/boundaryRadiationProperties",
            "constant/thermophysicalProperties", "constant/turbulenceProperties",
            "constant/g", "constant/polyMesh/points", "constant/polyMesh/faces",
            "constant/polyMesh/owner", "constant/polyMesh/neighbour",
            "constant/polyMesh/boundary")
CODIGO = ("termica/modelo_zona.py", "termica/acopla_externo_interno.py",
          "termica/external_coupled_python.py", "termica/checkpoint_transiente.py",
          "termica/forcantes_solares.py", "geometria/gera_geometria.py",
          "geometria/parametros.json", "execucao/roda_transiente_termico.py")
MARCADOR = "termica_checkpoint.json"


def configuracao(caso):
    with open(os.path.join(caso, "system", "controlDict")) as f:
        texto = f.read()
    inicio = re.search(r"(?m)^[ \t]*functions\s*\{", texto)
    principal = texto[:inicio.start()] if inicio else texto
    funcoes = texto[inicio.start():] if inicio else ""
    chaves = ("application", "deltaT", "writeControl", "writeInterval",
              "writeFormat", "writePrecision", "writeCompression", "timeFormat",
              "timePrecision", "adjustTimeStep", "purgeWrite", "stopAt")
    resultado = {}
    for chave in chaves:
        valores = re.findall(r"(?m)^\s*" + chave + r"\s+([^;]+);", principal)
        if len(valores) > 1:
            raise ValueError("entrada ambigua no controlDict: " + chave)
        resultado[chave] = valores[0].strip() if valores else None
    principal = re.sub(r"(?m)^\s*(?:startFrom|startTime|endTime)\s+[^;]+;",
                       "", principal)
    texto = principal + funcoes
    if re.search(r"(?m)^\s*#(?:include|codeStream|calc|eval)", texto):
        raise ValueError("checkpoint nao suporta diretivas no controlDict")
    tokens = re.findall(r'"(?:\\.|[^"\\])*"|//[^\n]*|/\*[\s\S]*?\*/|'
                        r'[{}();]|[^\s{}();]+', texto)
    tokens = [t for t in tokens if not t.startswith("//") and not t.startswith("/*")]
    resultado["conteudo_sha256"] = hashlib.sha256(
        json.dumps(tokens).encode("utf-8")).hexdigest()
    return resultado


def digest(caminho):
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(1024 * 1024), b""):
            h.update(bloco)
    return h.hexdigest()


def grava_atomico(caminho, conteudo):
    temporario = caminho + ".tmp"
    with open(temporario, "wb") as f:
        f.write(conteudo)
        f.flush()
        os.fsync(f.fileno())
    os.replace(temporario, caminho)


def identidade(caso, entrada, delta_t, relaxacao):
    arquivos = {}
    for nome in ENTRADAS:
        caminho = os.path.join(caso, nome)
        if os.path.isfile(caminho):
            arquivos[nome] = digest(caminho)
    for nome in CODIGO:
        arquivos["codigo/" + nome] = digest(os.path.join(RAIZ, nome))
    solver = shutil.which("buoyantPimpleFoam")
    return {"arquivos": arquivos, "entrada": digest(entrada),
            "solver": digest(solver) if solver else None,
            "controlDict": configuracao(caso),
            "delta_t_s": delta_t, "relaxacao": relaxacao}


def tempos(caso):
    resultado = []
    for nome in os.listdir(caso):
        caminho = os.path.join(caso, nome)
        if not os.path.isdir(caminho) or os.path.islink(caminho):
            continue
        try:
            valor = float(nome)
        except ValueError:
            continue
        if math.isfinite(valor) and valor >= 0:
            resultado.append((valor, nome))
    return sorted(resultado)


def campo_retomada(texto, temperaturas):
    """Reaplica a resposta posterior a gravacao CFD, sem alterar internalField."""
    blocos = re.findall(r"(?m)^[ \t]*([A-Za-z0-9_]+)[ \t]*\n[ \t]*\{"
                        r"([^{}]*)(?:^[ \t]*\})", texto, re.S | re.M)
    patches = {nome for nome, bloco in blocos
               if re.search(r"(?m)^\s*type\s+externalCoupledTemperature\s*;", bloco)}
    if not patches or patches != set(temperaturas):
        raise ValueError("patches de T e resposta termica nao coincidem")
    for patch, temperatura in sorted(temperaturas.items()):
        if not re.match(r"^[A-Za-z0-9_]+$", patch) or not math.isfinite(temperatura):
            raise ValueError("patch ou temperatura invalida: " + patch)
        padrao = (r"(?m)^([ \t]*" + re.escape(patch) +
                  r"[ \t]*\n[ \t]*\{)([^{}]*)(^[ \t]*\})")
        achados = list(re.finditer(padrao, texto, re.S | re.M))
        if len(achados) != 1:
            raise ValueError("bloco de temperatura ausente ou ambiguo: " + patch)
        achado = achados[0]
        bloco = achado.group(2)
        for chave, valor in (("type", "externalCoupledTemperature"),
                             ("refGradient", "uniform 0"),
                             ("valueFraction", "uniform 1")):
            exp = r"(?m)^\s*" + chave + r"\s+" + re.escape(valor) + r"\s*;"
            if len(re.findall(exp, bloco)) != 1:
                raise ValueError("condicao {} invalida em {}".format(chave, patch))
        bloco, contagem = re.subn(
            r"(?m)^([ \t]*refValue[ \t]+)uniform[ \t]+[^;]+;",
            lambda m: m.group(1) + "uniform {:.12g};".format(temperatura), bloco)
        if contagem != 1:
            raise ValueError("refValue ausente ou ambiguo em " + patch)
        texto = texto[:achado.start(2)] + bloco + texto[achado.end(2):]
    return texto


def publica(caso, estado, retorno, blocos, temperaturas, identidade_atual):
    t = estado["tempo_s"]
    tolerancia = identidade_atual["delta_t_s"] * 0.25
    candidatos = [(valor, nome) for valor, nome in tempos(caso)
                  if abs(valor - t) <= tolerancia and valor > 0]
    if not candidatos:
        return False
    if len(candidatos) != 1:
        raise ValueError("tempos CFD ambiguos para checkpoint {}".format(t))
    valor, nome = candidatos[0]
    pasta = os.path.join(caso, nome)
    if os.path.exists(os.path.join(pasta, MARCADOR)):
        raise ValueError("checkpoint ja existe em " + pasta)
    campos = {}
    for campo in CAMPOS:
        caminho = os.path.join(pasta, campo)
        if not os.path.isfile(caminho):
            raise ValueError("campo CFD ausente no checkpoint: " + caminho)
        campos[campo] = digest(caminho)
    with open(os.path.join(pasta, "uniform/time")) as f:
        dados_tempo = f.read()
    encontrado = re.findall(r"(?m)^\s*value\s+([^;]+);", dados_tempo)
    indices = re.findall(r"(?m)^\s*index\s+([^;]+);", dados_tempo)
    if (len(encontrado) != 1 or abs(float(encontrado[0]) - t) > tolerancia or
            len(indices) != 1 or int(indices[0]) != estado["passos"]):
        raise ValueError("uniform/time nao coincide com o estado Python")
    with open(os.path.join(pasta, "T")) as f:
        original = f.read()
    preparado = campo_retomada(original, temperaturas).encode("utf-8")
    nomes = [patch for patch, numero in blocos]
    if len(nomes) != len(set(nomes)) or set(nomes) != set(temperaturas):
        raise ValueError("patches de retorno ausentes ou duplicados")
    linhas = ["# Values: refValue refGrad valueFraction"]
    for patch, numero in blocos:
        if patch not in temperaturas or numero <= 0:
            raise ValueError("blocos de retorno invalidos")
        linhas.append("# Patch: " + patch)
        linhas.extend(["{:.12g} 0 1".format(temperaturas[patch])] * numero)
    with open(retorno, "rb") as f:
        retorno_salvo = f.read()
    if retorno_salvo != ("\n".join(linhas) + "\n").encode("utf-8"):
        raise ValueError("T.in nao corresponde ao retorno por patch")
    grava_atomico(os.path.join(pasta, "termica_T.retomada"), preparado)
    grava_atomico(os.path.join(pasta, "termica_T.in"), retorno_salvo)
    campos["termica_T.retomada"] = digest(os.path.join(pasta, "termica_T.retomada"))
    campos["termica_T.in"] = digest(os.path.join(pasta, "termica_T.in"))
    estado_serializado = json.dumps(estado, sort_keys=True, allow_nan=False)
    dados = {"versao": 1, "tempo_diretorio": nome, "estado": estado,
             "estado_sha256": hashlib.sha256(estado_serializado.encode("utf-8")).hexdigest(),
             "identidade": identidade_atual, "sha256": campos}
    conteudo = (json.dumps(dados, indent=2, sort_keys=True, allow_nan=False) +
                "\n").encode("utf-8")
    grava_atomico(os.path.join(pasta, MARCADOR), conteudo)
    return True


def valida(caso, nome, identidade_atual):
    pasta = os.path.join(caso, nome)
    with open(os.path.join(pasta, MARCADOR)) as f:
        dados = json.load(f)
    estado = dados["estado"]
    estado_serializado = json.dumps(estado, sort_keys=True, allow_nan=False)
    if (dados["versao"] != 1 or dados["tempo_diretorio"] != nome or
            dados["identidade"] != identidade_atual or estado["versao"] != 1 or
            type(estado["passos"]) is not int or estado["passos"] <= 0 or
            not math.isfinite(estado["tempo_s"]) or
            not isinstance(estado["estado_termico"], dict) or
            not estado["estado_termico"] or
            dados["estado_sha256"] != hashlib.sha256(
                estado_serializado.encode("utf-8")).hexdigest() or
            abs(estado["tempo_s"] - estado["passos"] * identidade_atual["delta_t_s"]) >
            min(identidade_atual["delta_t_s"] * 1e-6, 1e-8) or
            abs(float(nome) - estado["tempo_s"]) >
            identidade_atual["delta_t_s"] * 0.25):
        raise ValueError("identidade ou estado incompativel")
    esperados = set(CAMPOS) | {"termica_T.retomada", "termica_T.in"}
    if set(dados["sha256"]) != esperados:
        raise ValueError("lista de campos incompleta")
    for campo in sorted(esperados):
        caminho = os.path.join(pasta, campo)
        atual = digest(caminho)
        if atual == dados["sha256"][campo]:
            continue
        if campo == "T" and atual == dados["sha256"]["termica_T.retomada"]:
            copia = os.path.join(pasta, "termica_T.original")
            if digest(copia) != dados["sha256"]["T"]:
                raise ValueError("copia original de T alterada")
        else:
            raise ValueError("campo alterado: " + campo)
    return dados


def seleciona(caso, identidade_atual):
    rejeitados = []
    for valor, nome in reversed(tempos(caso)):
        if valor == 0:
            continue
        try:
            return nome, valida(caso, nome, identidade_atual), rejeitados
        except (OSError, ValueError, KeyError, TypeError) as erro:
            rejeitados.append("{}: {}".format(nome, erro))
    raise ValueError("nenhum checkpoint conjunto valido; " + "; ".join(rejeitados))


def prepara_retomada(caso, nome, dados):
    """Arquiva tempos posteriores e restaura o estado e retorno do checkpoint."""
    posteriores = [(valor, n) for valor, n in tempos(caso)
                   if valor > float(nome)]
    troca_dir = os.path.join(caso, "termica_trocas")
    trocas = []
    if os.path.isdir(troca_dir):
        for n in os.listdir(troca_dir):
            m = re.match(r"^troca_(\d+)\.json$", n)
            if m and int(m.group(1)) > dados["estado"]["passos"]:
                trocas.append(n)
    antigos = [n for n in ("termica_estado.json", "termica_concluida.json")
               if os.path.isfile(os.path.join(caso, n))]
    arquivo = None
    if posteriores or trocas or antigos:
        arquivo = tempfile.mkdtemp(prefix="termica_retomada_arquivo_", dir=caso)
        for valor, n in posteriores:
            os.rename(os.path.join(caso, n), os.path.join(arquivo, n))
        if trocas:
            os.mkdir(os.path.join(arquivo, "termica_trocas"))
            for n in trocas:
                os.rename(os.path.join(troca_dir, n),
                          os.path.join(arquivo, "termica_trocas", n))
        for n in antigos:
            os.rename(os.path.join(caso, n), os.path.join(arquivo, n))
    pasta = os.path.join(caso, nome)
    t_cfd = os.path.join(pasta, "T")
    original = os.path.join(pasta, "termica_T.original")
    if not os.path.exists(original):
        with open(t_cfd, "rb") as f:
            grava_atomico(original, f.read())
    if digest(original) != dados["sha256"]["T"]:
        raise ValueError("copia original de T nao corresponde ao checkpoint")
    with open(os.path.join(pasta, "termica_T.retomada"), "rb") as f:
        grava_atomico(t_cfd, f.read())
    with open(os.path.join(pasta, "termica_T.in"), "rb") as f:
        grava_atomico(os.path.join(caso, "comms", "casasCoupled", "T.in"), f.read())
    estado = json.dumps(dados["estado"], indent=2, sort_keys=True,
                        allow_nan=False) + "\n"
    grava_atomico(os.path.join(caso, "termica_estado.json"), estado.encode("utf-8"))
    return arquivo
