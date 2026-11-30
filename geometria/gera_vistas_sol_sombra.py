#!/usr/bin/env python3
"""Gera vistas de incidencia solar direta dos pilotos termicos com janelas.

Uso com pvpython e ambiente OpenFOAM v2606 ativo:
  pvpython --opengl-window-backend=OSMesa geometria/gera_vistas_sol_sombra.py \
    CASO TEMPO DESTINO [TEMPO_SOLAR]

O caso deve ser produzido por prepara_caso_externo.py --janelas-reais.
Depois da primeira atualizacao, TEMPO_SOLAR e o instante efetivo da ultima
atualizacao solar, conferido no registro do solver.
"""
import datetime
import json
import math
import os
import re
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "malha"))
sys.path.insert(0, os.path.join(ROOT, "termica"))
import confere_malha as cm
import forcantes_solares

NAO_VOLTADA, SOMBRA, SOL = 0, 1, 2
CORES = {
    NAO_VOLTADA: (125, 130, 140),
    SOMBRA: (40, 75, 135),
    SOL: (255, 193, 45),
}


def campo_patches(caminho):
    with open(caminho) as f:
        texto = f.read()
    m = re.search(r"\bboundaryField\s*\{", texto)
    if not m:
        raise ValueError("boundaryField ausente: " + caminho)
    saida = {}
    for bloco in re.finditer(r"\b(\w+)\s*\{([^{}]*)\}", texto[m.end():], re.S):
        nome, corpo = bloco.groups()
        valor = re.search(
            r"\bvalue\s+(uniform\s+([^;]+)|nonuniform\s+List<scalar>\s+"
            r"(\d+)\s*\((.*?)\))\s*;", corpo, re.S)
        if not valor:
            continue
        if valor.group(2) is not None:
            saida[nome] = float(valor.group(2))
        else:
            valores = [float(x) for x in valor.group(4).split()]
            if len(valores) != int(valor.group(3)):
                raise ValueError("numero de valores incorreto: " + nome)
            saida[nome] = valores
    return saida


def entrada_unica(texto, chave):
    valores = re.findall(r"(?m)^\s*" + re.escape(chave) + r"\s+([^;]+);", texto)
    if len(valores) != 1:
        raise ValueError("entrada solar ausente ou ambigua: " + chave)
    return valores[0].strip()


def direcao_caso(caso, tempo, tempo_solar=None):
    with open(os.path.join(caso, "caso_janelas.json")) as f:
        instante = json.load(f)["instante"]
    with open(os.path.join(caso, "constant", "radiationProperties")) as f:
        rad = f.read()
    with open(os.path.join(caso, "system", "controlDict")) as f:
        control = f.read()
    with open(os.path.join(caso, "constant", "boundaryRadiationProperties")) as f:
        propriedades = f.read()
    if (instante["fuso_utc_h"] != -3 or
            entrada_unica(rad, "sunDirectionModel") != "tracking" or
            entrada_unica(rad, "sunLoadModel") != "fairWeather" or
            entrada_unica(rad, "gridUp") != "(0 0 1)" or
            entrada_unica(rad, "gridEast") != "(1 0 0)" or
            entrada_unica(rad, "spectralDistribution") != "(1)" or
            entrada_unica(rad, "solverFreq") != "1" or
            entrada_unica(control, "startFrom") != "startTime" or
            float(entrada_unica(control, "startTime")) != 0.0):
        raise ValueError("configuracao solar nao suportada")
    for padrao in ('"casa_.*parede.*"', '"casa_.*telhado.*"',
                   '"casa_.*laje_cobertura.*"', '"casa_.*_janela_.*"',
                   '"(terreno_grama|rua_asfalto|calcada|garagem_.*)"'):
        bloco = re.search(re.escape(padrao) + r"\s*\{(.*?)\}", propriedades, re.S)
        absorcao = (re.search(r"\babsorptivity\s*\(\s*([^\s()]+)\s*\)",
                              bloco.group(1)) if bloco else None)
        if (not bloco or not re.search(r"\btype\s+opaqueDiffusive\s*;", bloco.group(1))
                or not absorcao or not 0.0 < float(absorcao.group(1)) <= 1.0):
            raise ValueError("superficie opaca com absortividade positiva nao confirmada: " + padrao)
    data = datetime.datetime.strptime(instante["data"], "%Y-%m-%d")
    hora = datetime.datetime.strptime(instante["hora_local"], "%H:%M:%S")
    hora_decimal = hora.hour + hora.minute / 60.0 + hora.second / 3600.0
    comparacoes = (
        ("startDay", data.timetuple().tm_yday),
        ("startTime", hora_decimal),
        ("longitude", instante["longitude_graus"]),
        ("latitude", instante["latitude_graus"]),
        ("localStandardMeridian", instante["fuso_utc_h"]),
    )
    for chave, esperado in comparacoes:
        if abs(float(entrada_unica(rad, chave)) - esperado) > 1e-8:
            raise ValueError("contrato e radiationProperties divergem: " + chave)
    intervalo = float(entrada_unica(rad, "sunTrackingUpdateInterval"))
    if not math.isfinite(intervalo) or intervalo <= 0.0 or tempo < 0.0:
        raise ValueError("tempo ou intervalo solar invalido")
    if tempo_solar is None:
        if tempo >= intervalo:
            raise ValueError("informe o tempo efetivo da ultima atualizacao solar")
        solar_tempo = 0.0
    else:
        solar_tempo = float(tempo_solar)
        if (not math.isfinite(solar_tempo) or solar_tempo < 0 or
                solar_tempo > tempo or
                int(solar_tempo / intervalo) != int(tempo / intervalo)):
            raise ValueError("tempo solar inconsistente com o intervalo de atualizacao")
    altitude, direcao = forcantes_solares._posicao_solar(instante, solar_tempo)
    if altitude <= 0.001:
        raise ValueError("Sol ausente ou proximo do horizonte; classificacao nao suportada")
    data_hora = data + datetime.timedelta(hours=hora_decimal, seconds=solar_tempo)
    return direcao, data_hora, solar_tempo


def normal_face(pontos, face):
    origem = pontos[face[0]]
    area = [0.0, 0.0, 0.0]
    for i in range(1, len(face) - 1):
        a = [pontos[face[i]][k] - origem[k] for k in range(3)]
        b = [pontos[face[i + 1]][k] - origem[k] for k in range(3)]
        area[0] += a[1] * b[2] - a[2] * b[1]
        area[1] += a[2] * b[0] - a[0] * b[2]
        area[2] += a[0] * b[1] - a[1] * b[0]
    modulo = math.sqrt(sum(x * x for x in area))
    if modulo <= 1e-15:
        raise ValueError("face com area nula")
    return tuple(x / modulo for x in area)


def classifica(qdireto, normal, direcao):
    if not math.isfinite(qdireto):
        raise ValueError("fluxo solar nao finito")
    incidencia = sum(normal[i] * direcao[i] for i in range(3))
    if qdireto > 1e-6:
        raise ValueError("sinal inesperado em qprimaryRad_0")
    if qdireto < -1e-6:
        if incidencia <= 1e-6:
            raise ValueError("fluxo direto em face nao voltada ao sol")
        return SOL
    return SOMBRA if incidencia > 1e-6 else NAO_VOLTADA


def le_faces(caso, tempo, tempo_solar=None):
    caso = os.path.abspath(caso)
    t = float(tempo)
    if not math.isfinite(t):
        raise ValueError("tempo nao finito")
    direcao, horario, solar_tempo = direcao_caso(caso, t, tempo_solar)
    campos = campo_patches(os.path.join(caso, tempo, "qprimaryRad_0"))
    pm = os.path.join(caso, "constant", "polyMesh")
    pontos = cm.le_pontos(pm)
    faces = cm.le_todas_as_faces(pm)
    saida = []
    for nome, inicio, quantidade in cm.le_boundary(pm):
        if not (nome.startswith("casa_") or nome in (
                "terreno_grama", "rua_asfalto", "calcada") or
                nome.startswith("garagem_")) or not quantidade:
            continue
        if nome.startswith("casa_") and not any(
                re.fullmatch(padrao, nome) for padrao in (
                    r"casa_.*parede.*", r"casa_.*telhado.*",
                    r"casa_.*laje_cobertura.*", r"casa_.*_janela_.*")):
            raise ValueError("propriedade radiativa nao reconhecida: " + nome)
        if nome not in campos:
            raise ValueError("campo solar ausente em " + nome)
        valores = campos[nome]
        if isinstance(valores, float):
            valores = [valores] * quantidade
        if len(valores) != quantidade:
            raise ValueError("numero de faces diverge no patch " + nome)
        if inicio < 0 or inicio + quantidade > len(faces):
            raise ValueError("intervalo de faces invalido no patch " + nome)
        for face, valor in zip(faces[inicio:inicio + quantidade], valores):
            normal = normal_face(pontos, face)
            saida.append((nome, face, valor, classifica(valor, normal, direcao)))
    if not any("_janela_" in nome for nome, _, _, _ in saida):
        raise ValueError("nenhuma janela encontrada")
    return pontos, saida, direcao, horario, solar_tempo


def grava_vtp(caminho, pontos, faces):
    import vtk
    malha = vtk.vtkPolyData()
    vertices = vtk.vtkPoints()
    for ponto in pontos:
        vertices.InsertNextPoint(*ponto)
    malha.SetPoints(vertices)
    poligonos = vtk.vtkCellArray()
    cores = vtk.vtkUnsignedCharArray()
    cores.SetName("cor_solar")
    cores.SetNumberOfComponents(3)
    for nome, face, valor, classe in faces:
        ids = vtk.vtkIdList()
        for ponto in face:
            ids.InsertNextId(ponto)
        poligonos.InsertNextCell(ids)
        cores.InsertNextTuple3(*CORES[classe])
    malha.SetPolys(poligonos)
    malha.GetCellData().SetScalars(cores)
    escritor = vtk.vtkXMLPolyDataWriter()
    escritor.SetFileName(caminho)
    escritor.SetInputData(malha)
    if escritor.Write() != 1:
        raise IOError("falha ao gravar " + caminho)


def renderiza(superficie, janelas, destino, horario, lado):
    from paraview.simple import (CreateView, Delete, Render, SaveScreenshot,
                                 Show, Text, XMLPolyDataReader)
    view = CreateView("RenderView")
    view.ViewSize = [1600, 1000]
    view.Background = [1, 1, 1]
    view.UseColorPaletteForBackground = 0
    view.OrientationAxesVisibility = 1
    fontes = []
    for caminho, bordas in ((superficie, False), (janelas, True)):
        fonte = XMLPolyDataReader(FileName=[caminho])
        fontes.append(fonte)
        rep = Show(fonte, view)
        rep.Representation = "Surface With Edges" if bordas else "Surface"
        rep.ColorArrayName = ["CELLS", "cor_solar"]
        rep.MapScalars = 0
        rep.EdgeColor = [0.05, 0.05, 0.05]
        rep.LineWidth = 2.0
        rep.Ambient = 0.4
        rep.Diffuse = 0.6
    textos = (
        ("Sol direto e sombra - {} BRT".format(horario.strftime("%d/%m/%Y %H:%M")),
         0.94, 22, (0.08, 0.08, 0.08)),
        ("Amarelo: sol direto  |  Azul: sombra  |  Cinza: nao voltada ao sol",
         0.90, 16, (0.08, 0.08, 0.08)),
        ("Janelas contornadas em preto; teste sintetico, nao previsao fisica",
         0.05, 15, (0.08, 0.08, 0.08)),
    )
    for texto, y, tamanho, cor in textos:
        fonte = Text(Text=texto)
        fontes.append(fonte)
        rep = Show(fonte, view)
        rep.FontFamily = "File"
        rep.FontFile = "/usr/share/fonts/dejavu/DejaVuSans.ttf"
        rep.FontSize = tamanho
        rep.Color = list(cor)
        rep.WindowLocation = "Any Location"
        rep.Position = [0.035, y]
    view.CameraParallelProjection = 1
    Render(view)
    view.CameraFocalPoint = [0, 0, 2.5]
    view.CameraPosition = [lado * 75, lado * 95, 75]
    view.CameraViewUp = [0, 0, 1]
    view.CameraParallelScale = 20
    Render(view)
    SaveScreenshot(destino, view, ImageResolution=[1600, 1000])
    Delete(view)
    for fonte in fontes:
        Delete(fonte)


def main():
    if len(sys.argv) not in (4, 5):
        raise ValueError("uso: gera_vistas_sol_sombra.py CASO TEMPO DESTINO [TEMPO_SOLAR]")
    caso, tempo, destino = sys.argv[1:4]
    tempo_solar = sys.argv[4] if len(sys.argv) == 5 else None
    pontos, faces, direcao, horario, solar_tempo = le_faces(caso, tempo, tempo_solar)
    destino = os.path.abspath(destino)
    os.makedirs(destino, exist_ok=True)
    partes = {
        "superficies": [f for f in faces if "_janela_" not in f[0]],
        "janelas": [f for f in faces if "_janela_" in f[0]],
    }
    contagem = {str(c): sum(1 for f in faces if f[3] == c) for c in CORES}
    resumo = {"caso": os.path.relpath(os.path.abspath(caso), ROOT), "tempo": float(tempo),
              "tempo_solar_s": solar_tempo, "horario_local": horario.isoformat(),
              "direcao_raios": direcao, "faces_por_classe": contagem}
    with open(os.path.join(destino, "dados_sombra.json"), "w") as f:
        json.dump(resumo, f, indent=2, sort_keys=True)
        f.write("\n")
    with tempfile.TemporaryDirectory(prefix="vistas_solares_") as pasta:
        caminhos = {}
        for nome, subset in partes.items():
            caminhos[nome] = os.path.join(pasta, nome + ".vtp")
            grava_vtp(caminhos[nome], pontos, subset)
        for lado, nome in ((1, "nordeste"), (-1, "sudoeste")):
            caminho = os.path.join(destino, "sol_sombra_" + nome + ".png")
            renderiza(caminhos["superficies"], caminhos["janelas"], caminho, horario, lado)
            print("gerado: " + caminho)


if __name__ == "__main__":
    main()
    sys.stdout.flush()
    os._exit(0)
