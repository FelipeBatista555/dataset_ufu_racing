# Dataset da Telemetria – UFURacing

Dados do carro para testar o dashboard sem precisar ligar o carro.

Versão: `dataset-v0.1` (20/12/2026)

## O que tem aqui

| Pasta | O que é |
| --- | --- |
| `dataset/brutos/` | Logs originais da ECU (arquivos `.mlg`). Não mexa neles. |
| `dataset/reais/` | Os mesmos logs prontos para usar (planilha `.csv` e arquivo `.lp` do InfluxDB). |
| `dataset/sinteticos/` | Dados inventados para testar os alarmes (água quente, óleo baixo, bateria fraca, mistura pobre, perda de dados). |
| `dataset/dicionario.csv` | O que significa cada coluna e em que unidade está. |
| `dataset/indice.csv` | Lista de todos os arquivos e para que serve cada um. |
| `scripts/` | Programas que geram as pastas `reais/` e `sinteticos/`. Só para quem for adicionar logs novos. |

## Só quero ver os dados

Abra qualquer `.csv` de `dataset/reais/csv/` no Excel ou no Google Planilhas. Cada linha é uma leitura (15 por segundo) e cada coluna é um sensor.

## Quero ver os dados no Grafana

Precisa ter o InfluxDB e o Grafana instalados (veja o guia de instalação do dashboard).

1. Abra o InfluxDB no navegador: `http://localhost:8086`.
2. Vá em **Load Data → Buckets** e abra o bucket `telemetria`.
3. Clique em **Add Data → Line Protocol → Upload File**.
4. Escolha um arquivo `.lp` de `dataset/reais/line_protocol/` (ou de `sinteticos/`).
5. Em **Precision**, escolha **Milliseconds** e clique em **Write Data**.
6. No Grafana, ajuste o período para a data do log (26/07/2026 para os logs reais, 01/01/2027 para os sintéticos).

Se o gráfico aparecer vazio, quase sempre é o período errado no Grafana ou a precisão errada no passo 5.

## Quero adicionar um log novo

1. Copie o arquivo `.mlg` do TunerStudio para `dataset/brutos/`.
2. Peça a alguém da Telemetria para rodar `python scripts/build_dataset.py`.
3. Salve a nova versão no Git com a próxima tag (`dataset-v0.2`, `dataset-v0.3`…).

## Cuidados

- A velocidade de roda está descalibrada (chega a 276 km/h). Não use para análise até recalibrar.
- Lambda 1,38 significa que a sonda saiu da faixa, não que a mistura está pobre.
- O canal de marcha fica sempre em 0.
- As voltas ainda não estão marcadas (coluna `volta` = 0).

Detalhes técnicos da conversão (unidades, fuso horário, linhas descartadas) estão no relatório do projeto, seção 4.2.
