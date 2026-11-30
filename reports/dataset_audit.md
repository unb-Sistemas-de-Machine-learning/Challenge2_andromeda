# Auditoria do Bank Transactions Dataset

Executada em 29/11/2026. Fonte local: `C:\Users\dvmrn\Repositórios\Challenge2_andromeda\Bank Transactions Dataset.zip` → `Bank Transactions Dataset/laramee26openBankTransactionData.xlsx` (XLSX, 459,445 B de ZIP). SHA-256 do ZIP: `b8642a264081aa8f3fddc62b8e5f803be35e05c5e7c8982b62f275b2534bbafd`. A aba `Anonymized Original with Catego` tem 8.314 linhas de dados na área usada: **6.567 linhas não vazias** e 1.747 linhas vazias. A segunda aba, `Description of Categories`, traz definições de categorias e citação. Não se alterou o arquivo original.

A planilha cita Firat et al., *MoneyVis* (EuroVis 2023). A [página do conjunto no Mendeley Data](https://data.mendeley.com/datasets/dnxtg6n4rv/1) o identifica como dados bancários anonimizados de varejo, versão 1, publicados em 14/01/2026, sob **CC BY 4.0**. O artigo descreve dados de um cliente real anonimizados para pesquisa; isso é uma declaração dos autores, não uma verificação independente de cada linha. O ZIP local não inclui arquivo de licença próprio nem checksum publicado para confirmação binária. Os dados são predominantemente do Reino Unido e as descrições estão em inglês; **não são dados brasileiros**. Não exponha descrições que possam conter nomes pessoais.

## Estrutura e qualidade

| Coluna | Tipo observado | Ausentes nas 6.567 linhas |
|---|---|---:|
| Transaction Number | inteiro sequencial | 0 |
| Transaction Date | data textual ou serial Excel | 0 |
| Transaction Type | código textual | 61 |
| Transaction Description | texto livre | 0 |
| Debit Amount | numérico ou vazio | 445 |
| Credit Amount | numérico ou vazio | 6122 |
| Balance | numérico | 0 |
| Category | rótulo textual ou vazio | 24 |
| Location City | texto ou vazio | 672 |
| Location Country | texto ou vazio | 686 |

Datas: 6,567 interpretáveis, de 09/01/2015 a 07/12/2022; o XLSX mistura datas em texto e números seriais Excel. Não houve linhas totalmente duplicadas entre as 6.567 não vazias. Há 905 descrições normalizadas distintas e 40 descrições associadas a mais de um rótulo original. Repetições de um mesmo estabelecimento em datas distintas são transações recorrentes, não duplicatas automáticas. Exemplo sem identificação pessoal: `LIDL GB NOTTINGHA` → Groceries; `VIRGIN MEDIA PYMTS` → Bills; `UBER *TRIP` → Travel.

## Distribuição e correspondência

Rótulo utilizado: `Category`. IDs 1–5 vêm de `config/categories.json`. O mapeamento é:

| Rótulo original | Linhas | Decisão / ID do aplicativo |
|---|---:|---|
| Savings | 1249 | Excluir: incompatível, ambíguo ou sem rótulo |
| Amazon | 1195 | Excluir: incompatível, ambíguo ou sem rótulo |
| Groceries | 492 | 1 |
| Bills | 474 | 3 |
| Cash | 453 | Excluir: incompatível, ambíguo ou sem rótulo |
| Dine Out | 448 | 1 |
| Others | 351 | Excluir: incompatível, ambíguo ou sem rótulo |
| Supplementary Income | 305 | Excluir: incompatível, ambíguo ou sem rótulo |
| Travel | 246 | 2 |
| Other Shopping | 221 | 5 |
| Services | 171 | Excluir: incompatível, ambíguo ou sem rótulo |
| Entertainment | 166 | 5 |
| Investment | 151 | Excluir: incompatível, ambíguo ou sem rótulo |
| Insurance | 143 | Excluir: incompatível, ambíguo ou sem rótulo |
| Home Improvement | 90 | Excluir: incompatível, ambíguo ou sem rótulo |
| Paycheck | 77 | Excluir: incompatível, ambíguo ou sem rótulo |
| Hotels | 64 | Excluir: incompatível, ambíguo ou sem rótulo |
| Interest | 61 | Excluir: incompatível, ambíguo ou sem rótulo |
| Clothes | 60 | 5 |
| Mortgage | 58 | 3 |
| Services/Home Improvement | 34 | Excluir: incompatível, ambíguo ou sem rótulo |
| Fitness | 26 | Excluir: incompatível, ambíguo ou sem rótulo |
| (vazio) | 24 | Excluir: incompatível, ambíguo ou sem rótulo |
| Safety Deposit Return | 2 | Excluir: incompatível, ambíguo ou sem rótulo |
| Travel Reimbursement | 1 | Excluir: incompatível, ambíguo ou sem rótulo |
| Food Shopping | 1 | Excluir: incompatível, ambíguo ou sem rótulo |
| Account transfer | 1 | Excluir: incompatível, ambíguo ou sem rótulo |
| Rent | 1 | 3 |
| Purchase of uk.eg.org | 1 | Excluir: incompatível, ambíguo ou sem rótulo |
| Health | 1 | Excluir do treino: apenas 1 exemplo |

`Groceries ` com espaço final é normalizado para `Groceries`. `Travel` é mapeado para Transporte porque a descrição da categoria na própria planilha fala em passagens de avião, trem e ônibus. Hotéis permanecem excluídos. `Bills` inclui energia, gás, água e imposto local, justificando Moradia e contas. `Amazon`, `Home Improvement`, `Services`, `Insurance`, `Fitness`, `Others`, renda, poupança, saques e transferências não foram forçados a uma das cinco classes. `Rent` tem só um exemplo; `Health` também só um. A categoria 4, Saúde, portanto não pode ser treinada nem avaliada com esta base.

## Vazamento e preparação

Entradas do modelo: apenas `Transaction Description`. `Transaction Number`, tipo de transação, saldos, débito/crédito, localização, data e `Category` não entram no classificador. Saldo e identificador sequencial poderiam revelar contexto do extrato; categoria é a resposta. O pipeline remove apenas duplicatas de fatos idênticos (data, tipo, descrição, valores e rótulo), exclui categorias não mapeadas e uma classe sem amostra suficiente. Uma família de estabelecimento fica inteira em treino, validação ou teste. Famílias com rótulos de aplicativo conflitantes são excluídas. A auditoria das partições e o número de exclusões constam em `data/processed/bank_transactions/summary.json` e no relatório do modelo.

Limitações: algumas categorias foram atribuídas manualmente ou semiautomaticamente pelos autores; rótulos raros e descrições truncadas criam ruído. A base representa essencialmente um histórico individual, não a diversidade de contas brasileiras. A licença CC BY 4.0 exige atribuição; verifique obrigações de uso e privacidade antes de distribuir dados ou pesos derivados.
