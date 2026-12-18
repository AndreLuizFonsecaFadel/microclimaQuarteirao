# Projeto do visualizador de resultados e geometria

## FATO

- O pedido foi registrar o projeto antes de implementar o programa.
- A identidade continua sendo a gramatica D101; nao houve renomeacao nem
  alteracao de geometria, casos CFD ou resultados.
- A consulta local encontrou VTK 9.0.1 e tkinter; PyQt5, PySide2, PySide6,
  PyVista e pygame nao estavam importaveis no Python 3.6 do projeto.
- Nenhuma janela grafica foi aberta e nenhum software foi instalado.

## HIPOTESE

- VTK e tkinter podem entregar uma primeira versao com controles nativos,
  navegacao, selecao e rotulos do dominio.
- MP4 depende de backend ainda nao testado; PNG e marco inicial independente.

## Entrega e pendencias

A especificacao esta em
[`arquitetura/visualizador_resultados_geometria.md`](../arquitetura/visualizador_resultados_geometria.md).
Faltam aprovar codigos curtos, testar sessao grafica e definir backend de MP4.
