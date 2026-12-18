# Projeto: visualizador de resultados e geometria

**Estado:** proposta de arquitetura; nenhum executavel foi implementado.

## Objetivo

Abrir um PNG ou MP4 de resultado e, por comando explicito, abrir uma janela
3D da geometria correspondente. O visualizador nao executa CFD, nao modifica
casos e nao altera a identidade D101 dos objetos.

## FATO

- Os IDs canonicos sao definidos por
  [`geometria/identificadores_e4.py`](../geometria/identificadores_e4.py), por
  exemplo `zona:c/terreo/sudoeste`. `terreo_q0` e apelido legado de execucao.
- Um PNG ou MP4 aberto em aplicativo externo nao pode iniciar com seguranca
  outro programa de modo portavel.
- Neste ambiente: VTK 9.0.1 e tkinter estao disponiveis; PyQt5, PySide2,
  PySide6, PyVista e pygame nao estao. Isso nao prova que uma janela funcione
  sem um smoke em sessao grafica com `DISPLAY`.

## HIPOTESE

VTK incorporado em uma janela tkinter nativa e a menor dependencia para a
primeira entrega. Se o smoke falhar, uma camada Qt podera ser considerada apos
autorizacao explicita para instalar pacotes.

## Uso proposto

```bash
python3 geometria/visualizador_resultados.py [resultado.png|resultado.mp4]
```

Sem argumento, abre a janela de resultados e o comando nativo **Arquivo >
Abrir resultado...** mostra o seletor do sistema. Com argumento, abre o
arquivo diretamente. O comando **Exibir > Abrir geometria** cria a janela 3D
vinculada. Nenhum icone precisa ser desenhado dentro do resultado exportado.

## Janela nativa

A moldura, barra de titulo, minimizar, maximizar, fechar, movimento e
redimensionamento ficam a cargo do sistema operacional. A area 3D central nao
intercepta esses gestos. O rodape mostra arquivo, tempo fisico e objeto sob o
cursor ou selecionado.

| Controle na vista 3D | Acao |
|---|---|
| Mover mouse | guinada e inclinacao da camera |
| `W` / `S` | avanca / recua no plano horizontal da direcao da camera |
| `A` / `D` | desloca lateralmente, relativo a camera |
| `Q` / `E` | desce / sobe |
| `Shift` e roda | acelera / ajusta velocidade |
| Clique esquerdo | seleciona objeto atingido |
| `F` / `R` | enquadra selecao / restaura vista inicial |

A camera nao tem rolagem lateral e limita a inclinacao a menos de 90 graus. A
referencia e `x = leste`, `y = norte`, `z = cima`, com rosa dos ventos, grade
e unidade em metros.

## Rótulos progressivos

Em cada quadro, os objetos sao classificados por campo de visao, orientacao em
relacao a camera, ocultacao geometrica e distancia. Apenas os melhores, ate um
limite configuravel, recebem rotulo; os que ficam atras, ocultos ou distantes
somem. O objeto selecionado conserva seu rotulo.

O texto principal e o ID D101 legivel, por exemplo
`zona:c/superior/nordeste`. O painel de detalhes mostra tipo, pai, centro e
aliases. Codigos curtos como `Q01-E03-P02-Z04` somente entram depois que o
autor aprovar uma convencao e seu mapeamento inequivoco para D101.

## Vínculo resultado--geometria

Todo resultado novo que deva abrir a geometria tera um JSON lateral com o
mesmo nome-base:

```json
{
  "schema": "visualizador-contexto-1",
  "cenario": "E4",
  "malha": "snappy",
  "tempo_fisico_s": 43200,
  "camera": {"azimute_graus": -60, "elevacao_graus": 25},
  "geometria": "geometria/arquitetura_e4.json"
}
```

Para MP4, o contexto acrescenta tempo inicial/final e duracao; ao pausar, o
tempo fisico e interpolado. Sem JSON, o arquivo pode abrir, mas o aplicativo
deve informar que nao conhece com seguranca malha, instante e camera.

## Componentes e testes

```text
visualizador_resultados.py -> janela de resultado + leitor/validador JSON
  -> visualizador_geometria.py -> leitor D101 + VTK + selecao + FPS + rotulos
```

1. Smoke grafico: abre e fecha uma janela nativa; falha claramente sem DISPLAY.
2. E4: mostra casas, rua, calcadas, grama e garagens; seleciona objeto conhecido.
3. Navegacao: testa campo de visao, ocultacao e limite de rótulos.
4. Resultado: abre PNG, depois MP4; valida contexto, tempo e camera.

O suporte a PNG precede a declaracao de suporte a MP4: o backend de video deve
ser provado no ambiente alvo.

## Pendencias para autor

- Aprovar ou substituir os codigos curtos de apresentacao.
- Autorizar eventual instalacao de Qt ou backend de video.
- Definir quais diretorios de resultados exigirao o JSON de contexto.
- Decidir se resultado e geometria ficam em uma ou duas janelas nativas.
