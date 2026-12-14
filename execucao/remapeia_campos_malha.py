#!/usr/bin/env python3
"""Leva campos de uma malha para outra com as mesmas celulas e outro particionamento
dos patches de contorno.

As faces sao pareadas por (celula dona, conjunto de pontos), nunca por indice,
nome de patch ou ordem; o pareamento e total ou o script aborta. Um patch de
destino pode vir de varios patches da origem (``rua_asfalto`` = faixa nova +
pegada antiga) so se as entradas dos blocos coincidirem fora das listas
``nonuniform``: o campo nao pode distinguir as origens por tipo nem por valor
uniforme, senao o script aborta. Com ``tolerante=True`` o bloco da origem com
mais faces vale como modelo (o tipo dos demais se perde, com aviso em stderr);
os valores por face continuam vindo de cada origem. Listas ``nonuniform`` do
campo (valores por face de contorno, e a lista interna de campos de face como
``phi``) sao reordenadas; as demais entradas do patch sao copiadas.
Nao altera nenhum arquivo da origem. Python 3.6.

Uso: remapeia_campos_malha.py MALHA_ORIGEM MALHA_DESTINO CAMPO_ORIGEM CAMPO_SAIDA
(MALHA_* = pasta com constant/polyMesh)
"""
import os
import re
import sys

RAIZ = os.path.normpath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(RAIZ, "malha"))
import confere_malha

LISTA = re.compile(r"nonuniform List<([^>]+)>\s*\n(\d+)\n\(\n(.*?)\n\)\n;", re.S)
# o OpenFOAM escreve listas curtas numa linha so: nonuniform List<T> N(a b c);
LISTA_CURTA = re.compile(r"nonuniform List<([^>]+)>\s*(\d+)\((.*?)\);", re.S)


def itens_curtos(conteudo):
    if "(" in conteudo:
        return re.findall(r"\([^()]*\)", conteudo)
    return conteudo.split()


def le_owner(pm):
    with open(os.path.join(pm, "owner")) as arquivo:
        linhas = arquivo.read().split("\n")
    for i, linha in enumerate(linhas):
        if linha.isdigit() and i + 1 < len(linhas) and linhas[i + 1] == "(":
            n = int(linha)
            return [int(x) for x in linhas[i + 2:i + 2 + n]]
    raise ValueError("owner ilegivel em " + pm)


def le_malha(pm):
    pm = os.path.join(pm, "constant", "polyMesh")
    owner = le_owner(pm)
    faces = confere_malha.le_todas_as_faces(pm)
    chaves = [(o, tuple(sorted(f))) for o, f in zip(owner, faces)]
    patches = confere_malha.le_boundary(pm)
    return chaves, patches


def mapa_de_faces(origem, destino):
    """Para cada face do destino, o indice da mesma face na origem."""
    chaves_o, patches_o = le_malha(origem)
    chaves_d, patches_d = le_malha(destino)
    indice = {}
    for i, chave in enumerate(chaves_o):
        if chave in indice:
            raise ValueError("face duplicada na origem")
        indice[chave] = i
    if len(chaves_o) != len(chaves_d):
        raise ValueError("numero de faces difere: {} x {}".format(
            len(chaves_o), len(chaves_d)))
    mapa = []
    for chave in chaves_d:
        if chave not in indice:
            raise ValueError("face do destino sem par na origem")
        mapa.append(indice[chave])
    if len(set(mapa)) != len(mapa):
        raise ValueError("pareamento nao e bijetor")
    return mapa, patches_o, patches_d


def patch_de(patches, face):
    for nome, inicio, n in patches:
        if inicio <= face < inicio + n:
            return nome, face - inicio
    return None, face


def esqueleto(corpo):
    sem = LISTA.sub("<L>", corpo)
    return LISTA_CURTA.sub("<L>", sem)


def bloco_de_varias_origens(nome, por_face, blocos, tolerante=False):
    origens = sorted(set(o for o, _ in por_face),
                     key=lambda o: (-sum(1 for x, _ in por_face if x == o), o))
    esq = set(esqueleto(blocos[o]) for o in origens)
    if len(esq) != 1 and tolerante:
        sys.stderr.write("AVISO: patch {} mistura blocos diferentes ({}); vale o de {}\n"
                         .format(nome, ", ".join(origens), origens[0]))
    elif len(esq) != 1:
        raise ValueError("patch {} vem de patches da origem com entradas diferentes: {}"
                         .format(nome, ", ".join(origens)))
    corpo = blocos[origens[0]]
    n_longas, n_curtas = len(LISTA.findall(corpo)), len(LISTA_CURTA.findall(corpo))
    if n_longas and n_curtas:
        raise ValueError("patch {}: listas longas e curtas no mesmo bloco".format(nome))
    if not n_longas and not n_curtas:
        return "    {}\n    {{\n{}\n    }}\n".format(nome, corpo)
    listas = {}
    for o in origens:
        achados = list(LISTA.finditer(blocos[o])) + list(LISTA_CURTA.finditer(blocos[o]))
        achados.sort(key=lambda m: m.start())
        listas[o] = [(m.group(1), m.group(3).split("\n") if m.re is LISTA
                      else itens_curtos(m.group(3))) for m in achados]
    n_listas = set(len(v) for v in listas.values())
    if len(n_listas) != 1:
        raise ValueError("patch {}: origens com numero de listas diferente".format(nome))
    k = [0]

    def troca(m):
        i = k[0]
        k[0] += 1
        itens = [listas[o][i][1][loc] for o, loc in por_face]
        return "nonuniform List<{}> \n{}\n(\n{}\n)\n;".format(
            m.group(1), len(por_face), "\n".join(itens))
    novo = LISTA_CURTA.sub(troca, LISTA.sub(troca, corpo))
    return "    {}\n    {{\n{}\n    }}\n".format(nome, novo)


def remapeia_texto(texto, mapa, patches_o, patches_d, tolerante=False):
    n_interno = patches_d[0][1] if patches_d else len(mapa)
    inicio_contorno = texto.index("boundaryField")
    cabeca, cauda = texto[:inicio_contorno], texto[inicio_contorno:]
    if "class       surfaceScalarField" in cabeca:
        def interna(m):
            itens = m.group(3).split("\n")
            if len(itens) != n_interno or int(m.group(2)) != n_interno:
                raise ValueError("lista interna de face com tamanho inesperado")
            novos = [itens[mapa[f]] for f in range(n_interno)]
            return "nonuniform List<{}> \n{}\n(\n{}\n)\n;".format(
                m.group(1), n_interno, "\n".join(novos))
        cabeca = LISTA.sub(interna, cabeca, count=1)
    blocos = {}
    for m in re.finditer(r"(?m)^    (\S+)\n    \{\n(.*?)\n    \}\n", cauda, re.S):
        blocos[m.group(1).strip('"')] = m.group(2)
    nomes_o = set(n for n, _, _ in patches_o)
    saida = []
    for nome, inicio, quantidade in patches_d:
        por_face = [patch_de(patches_o, mapa[inicio + i]) for i in range(quantidade)]
        origens = set(o for o, _ in por_face)
        if quantidade == 0:
            origens = {nome} if nome in blocos else set()
        if len(origens) == 0:
            raise ValueError("patch {} sem faces e sem bloco".format(nome))
        for origem in origens:
            if origem not in blocos:
                raise ValueError("campo sem bloco para o patch de origem " + origem)
        if len(origens) > 1:
            saida.append(bloco_de_varias_origens(nome, por_face, blocos, tolerante))
            continue
        origem = next(iter(origens))
        locais = [local for _, local in por_face]

        def lista(m):
            itens = m.group(3).split("\n")
            if len(itens) != int(m.group(2)):
                raise ValueError("lista de contorno inconsistente em " + origem)
            return "nonuniform List<{}> \n{}\n(\n{}\n)\n;".format(
                m.group(1), quantidade, "\n".join(itens[k] for k in locais))

        def curta(m):
            itens = itens_curtos(m.group(3))
            if len(itens) != int(m.group(2)):
                raise ValueError("lista curta de contorno inconsistente em " + origem)
            return "nonuniform List<{}> {}({});".format(
                m.group(1), quantidade, " ".join(itens[k] for k in locais))
        corpo = LISTA_CURTA.sub(curta, LISTA.sub(lista, blocos[origem]))
        saida.append("    {}\n    {{\n{}\n    }}\n".format(nome, corpo))
    extras = [(n, b) for n, b in blocos.items() if n not in nomes_o]
    for nome, corpo in extras:
        saida.append("    {}\n    {{\n{}\n    }}\n".format(nome, corpo))
    return cabeca + "boundaryField\n{\n" + "".join(saida) + "}\n\n\n" + \
        "// ************************************************************************* //\n"


def remapeia(origem, destino, campo, saida, tolerante=False):
    mapa, patches_o, patches_d = mapa_de_faces(origem, destino)
    with open(campo) as arquivo:
        texto = arquivo.read()
    with open(saida, "w") as arquivo:
        arquivo.write(remapeia_texto(texto, mapa, patches_o, patches_d, tolerante))


def main():
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    remapeia(*(os.path.abspath(p) for p in sys.argv[1:]))


if __name__ == "__main__":
    main()
