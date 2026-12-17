#!/usr/bin/env python3
"""Vista isometrica da temperatura do ar nos dois planos horizontais da rodada.

Usa os mesmos planos (z = 1,5 e 4,5 m) e a mesma escala fixa de temperatura dos
videos de `gera_videos_vento_termico.py`; a escala e lida da linha
`Escalas fixas` do log do job de planos, ou passada em --escala. O plano
superior e semitransparente para deixar ver o inferior. Os planos recortam a mesma janela
(x -30 a 30 m, y -40 a 70 m). Casas, garagens e solo
entram em cinza, so como referencia de posicao.

Uso (pvpython, sem DISPLAY):
    pvpython --opengl-window-backend=OSMesa geometria/gera_vista_isometrica_planos.py \
        CASO DESTINO.png --tempo 36000

Cor do solo por fluxo radiativo (opcional, so visual; nao altera a fisica do
caso): `--solo-fluxo` pinta o solo com o campo `qr` do OpenFOAM, no sinal do
solver, e a escala vem de `--escala-fluxo=MIN,MAX` (W/m2), fixa para os quadros
de um video serem comparaveis. Sem a opcao o solo continua cinza. So `qr`: o
OpenFOAMReader do ParaView nao lista `qprimaryRad_0`, entao `qr - 2*qprimaryRad_0`
(o fluxo solar absorvido do acoplamento) nao esta disponivel aqui.

Sequencia para video (um quadro por tempo gravado, de PASSO em PASSO segundos;
`--particao I/N` renderiza so os quadros de indice I mod N, para rodar N
processos em paralelo; os quadros saem como DIRETORIO/quadro_<tempo>.png e o
mp4 e montado por `execucao/video_isometrica_planos.slurm`):
    pvpython ... gera_vista_isometrica_planos.py CASO DIRETORIO --sequencia \
        --passo 288 --fim 86400 --particao 0/10
"""
import argparse
import datetime
import glob
import json
import math
import os
import re
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)

ALTURAS = (1.5, 4.5)
# Mesma janela amostrada pelos videos de planos.
X0, X1, Y0, Y1 = -30.0, 30.0, -40.0, 70.0
OPACIDADE_SUPERIOR = 0.5
ESPACAMENTO_SEMENTES = 1.5
MARGEM_ENTRADA = 0.5
# O recorte em planta e identico ao dos videos de vento. Em projecao isometrica,
# 46 ocupa melhor a tela 16:9 sem cortar casas ou terreno desse mesmo recorte.
ESCALA_CAMERA_PADRAO = 46.0


def escala_dos_planos(caso):
    for log in sorted(glob.glob(os.path.join(caso, "log.slurm_vidplan.*.out"))):
        with open(log, errors="replace") as arquivo:
            for linha in arquivo:
                achado = re.search(r"Escalas fixas:.*temperatura \(([-0-9.]+), ([-0-9.]+)\)", linha)
                if achado:
                    return float(achado.group(1)), float(achado.group(2))
    raise ValueError("escala nao encontrada nos logs de planos; use --escala")


def direcao_do_escoamento(caso):
    """Vetor unitario (x, y) para onde o vento sopra; `direcao_de_graus` e de onde vem."""
    with open(os.path.join(caso, "caso_janelas.json")) as arquivo:
        graus = json.load(arquivo)["vento"]["direcao_de_graus"]
    rad = math.radians(graus)
    return -math.sin(rad), -math.cos(rad)


def horario(caso, tempo):
    with open(os.path.join(caso, "caso_janelas.json")) as arquivo:
        instante = json.load(arquivo)["instante"]
    inicio = datetime.datetime.strptime(
        instante["data"] + " " + instante["hora_local"], "%Y-%m-%d %H:%M:%S")
    return (inicio + datetime.timedelta(seconds=tempo)).strftime("%d/%m/%Y %H:%M:%S")


def executa(caso, saidas, escala, resolucao, escala_camera=ESCALA_CAMERA_PADRAO,
            linhas=True, solo_fluxo=False, escala_fluxo=None):
    """`saidas` e uma lista de (tempo, arquivo.png); o pipeline e montado uma vez."""
    tempo = saidas[0][0]
    from paraview.simple import (OpenFOAMReader, CellDatatoPointData, Slice, Show,
                                 GetActiveViewOrCreate, Render, SaveScreenshot,
                                 GetColorTransferFunction, GetScalarBar, Text, GetAnimationScene,
                                 MergeBlocks, ColorBy, Calculator, Clip, ResampleToImage,
                                 StreamTracerWithCustomSource, Transform, Line)

    leitor = OpenFOAMReader(FileName=os.path.join(caso, "case.foam"))
    leitor.UpdatePipelineInformation()
    disponiveis = set(float(t) for t in leitor.TimestepValues)
    ausentes = [t for t, _ in saidas if t not in disponiveis]
    if ausentes:
        raise ValueError("tempo ausente na rodada: {:g} s".format(ausentes[0]))
    regioes = list(leitor.MeshRegions.Available)
    superficies = [r for r in regioes if r.startswith("patch/") and
                   (r.startswith("patch/casa_") or r.startswith("patch/garagem_"))]
    solo = [r for r in regioes if r in ("patch/terreno_grama", "patch/rua_asfalto", "patch/calcada")]
    if "internalMesh" not in regioes or not superficies:
        raise ValueError("regioes esperadas ausentes: " + str(regioes[:8]))
    leitor.MeshRegions = ["internalMesh"]
    leitor.CellArrays = ["T", "U"]
    leitor.UpdatePipeline(tempo)

    def leitor_de(nomes, campos=()):
        novo = OpenFOAMReader(FileName=os.path.join(caso, "case.foam"))
        novo.UpdatePipelineInformation()
        novo.MeshRegions = nomes
        novo.CellArrays = list(campos)
        novo.UpdatePipeline(tempo)
        return novo

    vista = GetActiveViewOrCreate("RenderView")
    vista.ViewSize = list(resolucao)
    vista.ViewTime = tempo
    vista.Background = [1.0, 1.0, 1.0]
    # A legenda textual ja declara os eixos; retirar o triedro libera o canto
    # para a cena e evita margem visual adicional.
    vista.OrientationAxesVisibility = 0
    vista.UseColorPaletteForBackground = 0
    vista.EnableRenderOnInteraction = 0
    vista.CameraParallelProjection = 1
    vista.DepthPeeling = 1
    vista.MaximumNumberOfPeels = 8

    def bloco(nomes, cor, recorta=False):
        fonte = MergeBlocks(Input=leitor_de(nomes))
        if recorta:
            fonte = Clip(Input=fonte, ClipType="Box")
            fonte.ClipType.Position = [X0, Y0, -10.0]
            fonte.ClipType.Length = [X1 - X0, Y1 - Y0, 20.0]
            fonte.Invert = 1
            fonte.Exact = 1
        exibe = Show(fonte, vista)
        exibe.ColorArrayName = ["POINTS", ""]
        exibe.AmbientColor = exibe.DiffuseColor = cor

    def desenha_linhas(fonte, altura, vista):
        # Linhas de corrente instantaneas do vetor horizontal (Ux, Uy) no plano de
        # altura `altura`: grade de 0,25 m. Pontos dentro de casas amostram U = 0 e interrompem a linha.
        grade = ResampleToImage(Input=fonte)
        grade.UseInputBounds = 0
        grade.SamplingBounds = [X0, X1, Y0, Y1, altura, altura]
        grade.SamplingDimensions = [int((X1 - X0) / 0.25) + 1, int((Y1 - Y0) / 0.25) + 1, 1]
        horizontal = Calculator(Input=grade)
        horizontal.Function = "U_X*iHat+U_Y*jHat"
        horizontal.ResultArrayName = "Uh"
        # Sementes uniformes na entrada do ar: segmento perpendicular ao vento, rente a
        # borda de montante da janela, e integracao so a favor do vento.
        dx, dy = direcao_do_escoamento(caso)
        cx, cy = 0.5 * (X0 + X1), 0.5 * (Y0 + Y1)
        meio_ao_longo = 0.5 * (abs(dx) * (X1 - X0) + abs(dy) * (Y1 - Y0)) - MARGEM_ENTRADA
        meio_atraves = 0.5 * (abs(dy) * (X1 - X0) + abs(dx) * (Y1 - Y0)) - MARGEM_ENTRADA
        base = (cx - dx * meio_ao_longo, cy - dy * meio_ao_longo)
        sementes = Line(Point1=[base[0] + dy * meio_atraves, base[1] - dx * meio_atraves, altura],
                        Point2=[base[0] - dy * meio_atraves, base[1] + dx * meio_atraves, altura],
                        Resolution=int(round(2 * meio_atraves / ESPACAMENTO_SEMENTES)))
        rastro = StreamTracerWithCustomSource(Input=horizontal, SeedSource=sementes)
        rastro.Vectors = ["POINTS", "Uh"]
        rastro.IntegrationDirection = "FORWARD"
        rastro.MaximumStreamlineLength = 2.0 * (meio_ao_longo + MARGEM_ENTRADA) + 10.0
        rastro.IntegratorType = "Runge-Kutta 4-5"
        elevado = Transform(Input=rastro)
        elevado.Transform.Translate = [0.0, 0.0, 0.08]
        exibe = Show(elevado, vista)
        exibe.ColorArrayName = ["POINTS", ""]
        exibe.AmbientColor = exibe.DiffuseColor = [0.05, 0.05, 0.05]
        exibe.LineWidth = 1.3
        exibe.Ambient = 1.0
        exibe.Diffuse = 0.0

    if not solo_fluxo:
        bloco(solo, [0.80, 0.80, 0.80], recorta=True)
    else:
        fonte = MergeBlocks(Input=leitor_de(solo, ["qr"]))
        recorte = Clip(Input=fonte, ClipType="Box")
        recorte.ClipType.Position = [X0, Y0, -10.0]
        recorte.ClipType.Length = [X1 - X0, Y1 - Y0, 20.0]
        recorte.Invert = 1
        recorte.Exact = 1
        exibe = Show(recorte, vista)
        ColorBy(exibe, ("CELLS", "qr"))
        mapa = GetColorTransferFunction("qr")
        mapa.ApplyPreset("Inferno (matplotlib)", True)
        mapa.AutomaticRescaleRangeMode = "Never"
        mapa.RescaleTransferFunction(escala_fluxo[0], escala_fluxo[1])
        exibe.LookupTable = mapa
        barra_solo = GetScalarBar(mapa, vista)
        barra_solo.Title = "Solo: qr (W/m²)"
        barra_solo.ComponentTitle = ""
        barra_solo.TitleColor = barra_solo.LabelColor = [0, 0, 0]
        barra_solo.WindowLocation = "Any Location"
        barra_solo.Orientation = "Vertical"
        barra_solo.Position = [0.84, 0.15]
        barra_solo.ScalarBarLength = 0.66
        barra_solo.Visibility = 1
    bloco(superficies, [0.45, 0.45, 0.50])

    pontos = Calculator(Input=CellDatatoPointData(Input=leitor))
    pontos.Function = "T-273.15"
    pontos.ResultArrayName = "T_C"
    funcao = GetColorTransferFunction("T_C")
    funcao.ApplyPreset("Cool to Warm", True)
    funcao.AutomaticRescaleRangeMode = "Never"
    funcao.RescaleTransferFunction(escala[0], escala[1])
    for altura in ALTURAS:
        corte = Slice(Input=pontos)
        corte.SliceType = "Plane"
        corte.SliceType.Normal = [0, 0, 1]
        corte.SliceType.Origin = [0, 0, altura]
        janela = Clip(Input=MergeBlocks(Input=corte), ClipType="Box")
        janela.ClipType.Position = [X0, Y0, altura - 1.0]
        janela.ClipType.Length = [X1 - X0, Y1 - Y0, 2.0]
        janela.Invert = 1
        janela.Exact = 1
        exibe = Show(janela, vista)
        ColorBy(exibe, ("POINTS", "T_C"))
        exibe.LookupTable = funcao
        exibe.Opacity = OPACIDADE_SUPERIOR if altura == max(ALTURAS) else 1.0
        exibe.Ambient = 0.6
        exibe.Diffuse = 0.4
        if linhas:
            desenha_linhas(pontos, altura, vista)

    funcao.RescaleTransferFunction(escala[0], escala[1])
    barra = GetScalarBar(funcao, vista)
    barra.Title = "Temperatura do ar (°C)"
    barra.ComponentTitle = ""
    barra.TitleColor = barra.LabelColor = [0, 0, 0]
    barra.WindowLocation = "Any Location"
    barra.Orientation = "Vertical"
    barra.Position = [0.92, 0.15]
    barra.ScalarBarLength = 0.66
    barra.RangeLabelFormat = "%-#6.1f"
    barra.Visibility = 1

    def texto(conteudo, x, y, tamanho):
        t = Text(Text=conteudo)
        e = Show(t, vista)
        e.Color = [0, 0, 0]
        e.FontSize = tamanho
        e.WindowLocation = "Any Location"
        e.Position = [x, y]
        return t

    titulo = texto("", 0.015, 0.965, 19)
    texto("z = 4,5 m (transparente, {:.0f} %) sobre z = 1,5 m. "
          "Escala fixa {:g} a {:g} °C (a mesma dos videos de planos).".format(
              100 * OPACIDADE_SUPERIOR, escala[0], escala[1]), 0.015, 0.937, 12)
    if linhas:
        texto("Linhas pretas: linhas de corrente instantaneas do vetor horizontal em cada plano, "
              "semeadas uniformemente na entrada do ar (nao sao trajetorias).", 0.015, 0.915, 11)
    texto("Isometrica vista do sudeste; eixos: x leste, y norte, z cima. Piloto experimental "
          "nao validado.", 0.015, 0.012, 10)

    # O primeiro Render inicializa a camera automaticamente. Configurar a
    # projecao depois dele impede que esse reset anule o zoom padronizado.
    Render(vista)
    vista.CameraFocalPoint = [0.5 * (X0 + X1), 0.5 * (Y0 + Y1), 3.0]
    vista.CameraPosition = [0.5 * (X0 + X1) + 200.0, 0.5 * (Y0 + Y1) - 200.0, 3.0 + 200.0]
    vista.CameraViewUp = [0, 0, 1]
    vista.CameraParallelScale = escala_camera
    cena = GetAnimationScene()
    cena.UpdateAnimationUsingDataTimeSteps()
    for t, destino in saidas:
        if os.path.exists(destino):
            raise ValueError("destino ja existe: " + destino)
        cena.AnimationTime = t
        vista.ViewTime = t
        titulo.Text = "Temperatura do ar em dois planos - {} BRT".format(horario(caso, t))
        Render(vista)
        SaveScreenshot(destino, vista, ImageResolution=list(resolucao))
        print("Vista gravada em " + destino, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("caso")
    parser.add_argument("destino")
    parser.add_argument("--tempo", type=float, help="tempo fisico (s); imagem unica")
    parser.add_argument("--sequencia", action="store_true",
                        help="destino e um diretorio; grava um quadro por tempo")
    parser.add_argument("--passo", type=float, default=288.0, help="intervalo entre quadros (s)")
    parser.add_argument("--fim", type=float, default=86400.0, help="ultimo tempo (s)")
    parser.add_argument("--particao", default="0/1", help="I/N: so os quadros de indice I mod N")
    parser.add_argument("--sem-linhas", action="store_true",
                        help="omite as linhas de corrente")
    parser.add_argument("--solo-fluxo", action="store_true",
                        help="pinta o solo pelo qr do OpenFOAM (so visual)")
    parser.add_argument("--escala-fluxo", metavar="MIN,MAX",
                        help="escala fixa do fluxo do solo, W/m2, na forma "
                        "--escala-fluxo=-350,100 (o pvpython reescreve '-350' solto)")
    parser.add_argument("--escala", type=float, nargs=2, metavar=("TMIN_C", "TMAX_C"))
    parser.add_argument("--resolucao", type=int, nargs=2, default=(2000, 1300))
    parser.add_argument("--escala-camera", type=float, default=ESCALA_CAMERA_PADRAO,
                        help="escala paralela isometrica; padrao 46 para o mesmo recorte dos planos")
    args = parser.parse_args()
    if bool(args.solo_fluxo) != bool(args.escala_fluxo):
        parser.error("--solo-fluxo e --escala-fluxo andam juntos")
    if args.escala_fluxo:
        args.escala_fluxo = [float(v) for v in args.escala_fluxo.split(",")]
        if len(args.escala_fluxo) != 2 or args.escala_fluxo[0] >= args.escala_fluxo[1]:
            parser.error("--escala-fluxo espera MIN,MAX com MIN < MAX")
    if args.escala_camera <= 0:
        parser.error("--escala-camera deve ser positiva")
    caso = os.path.abspath(args.caso)
    escala = tuple(args.escala) if args.escala else escala_dos_planos(caso)
    destino = os.path.abspath(args.destino)
    if args.sequencia:
        indice, total = (int(v) for v in args.particao.split("/"))
        n_quadros = int(round(args.fim / args.passo))
        # O tempo 0 nao e lido pelo OpenFOAMReader (SkipZeroTime): o primeiro quadro e o do primeiro passo.
        tempos = [i * args.passo for i in range(1, n_quadros + 1)]
        os.makedirs(destino, exist_ok=True)
        saidas = [(t, os.path.join(destino, "quadro_{:07d}.png".format(int(round(t)))))
                  for i, t in enumerate(tempos) if i % total == indice]
        saidas = [(t, f) for t, f in saidas if not os.path.exists(f)]
        if not saidas:
            print("nada a renderizar nesta particao")
            return
    else:
        if args.tempo is None:
            parser.error("--tempo e obrigatorio sem --sequencia")
        saidas = [(args.tempo, destino)]
    executa(caso, saidas, escala, tuple(args.resolucao), args.escala_camera,
           linhas=not args.sem_linhas, solo_fluxo=args.solo_fluxo,
           escala_fluxo=args.escala_fluxo)


if __name__ == "__main__":
    main()
