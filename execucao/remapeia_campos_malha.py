#!/usr/bin/env python3
"""Leva campos de uma malha para outra com as mesmas celulas e outro particionamento
dos patches de contorno.

As faces sao pareadas por (celula dona, conjunto de pontos), nunca por indice,
nome de patch ou ordem; o pareamento e total ou o script aborta. Cada patch da
malha de destino deve vir de um unico patch da origem. Listas ``nonuniform`` do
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


def remapeia_texto(texto, mapa, patches_o, patches_d):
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
        origens = set(patch_de(patches_o, mapa[inicio + i])[0] for i in range(quantidade))
        if quantidade == 0:
            origens = {nome} if nome in blocos else set()
        if len(origens) != 1:
            raise ValueError("patch {} vem de {} patches da origem".format(
                nome, len(origens)))
        origem = origens.pop()
        if origem not in blocos:
            raise ValueError("campo sem bloco para o patch de origem " + origem)
        locais = [patch_de(patches_o, mapa[inicio + i])[1] for i in range(quantidade)]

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


def remapeia(origem, destino, campo, saida):
    mapa, patches_o, patches_d = mapa_de_faces(origem, destino)
    with open(campo) as arquivo:
        texto = arquivo.read()
    with open(saida, "w") as arquivo:
        arquivo.write(remapeia_texto(texto, mapa, patches_o, patches_d))


def main():
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    remapeia(*(os.path.abspath(p) for p in sys.argv[1:]))


if __name__ == "__main__":
    main()
