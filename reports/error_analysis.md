# Diagnóstico dos erros do baseline v1

Executado antes dos novos candidatos, com `scripts/analyze_bank_errors.py`. O script carregou **sem treinar** o artefato `models/bank_transactions_v1/` e reproduziu exatamente a matriz de confusão e o macro-F1 de `reports/results.json`. Agregados verificáveis estão em `error_analysis.json`. O protocolo e as exclusões permanecem os da Etapa 1.

## Partições e concentração

| Partição | Linhas | Famílias | Famílias 1 / 2 / 3 / 5 | Descrições com 18 caracteres | Descrições com dígitos |
|---|---:|---:|---|---:|---:|
| Treino | 990 | 209 | 92 / 38 / 15 / 64 | 316 | 124 |
| Validação | 673 | 69 | 31 / 12 / 5 / 21 | 432 | 26 |
| Teste | 443 | 70 | 31 / 13 / 5 / 21 | 68 | 204 |

As famílias foram criadas por prefixo de oito letras/dígitos do nome normalizado e união de variantes com similaridade de texto ≥0,90 e início comum. Isso reúne `LIDL GB NOTTINGHA` com `LIDL GB NOTTINGHAM` e as variantes `TESCO STORE ...`. Também pode unir nomes distintos que compartilham prefixo: 53 linhas de duas famílias com rótulos conflitantes foram excluídas na preparação. A chave não é um identificador comercial verificado. A verificação da preparação não encontrou descrições iguais ou quase iguais entre partições; aliases semanticamente diferentes ainda podem escapar ao agrupamento.

As partições têm concentração desigual. Uma única família `LIDL` responde por 207/673 linhas da validação; uma única família `O2` responde por 84/443 linhas do teste. Moradia e contas aparece em somente cinco famílias na validação e cinco no teste. Portanto, linhas recorrentes do mesmo estabelecimento não são observações independentes para estimar incerteza. A validação também contém 432/673 descrições com exatamente 18 caracteres, contra 68/443 no teste; nomes truncados e padrões de código mudam entre partições. Não há evidência de que essa diferença, isoladamente, cause cada erro, mas ela mostra que a validação representa mal parte do teste.

## Confusões e classes raramente previstas

No teste, matriz de confusão, linhas verdadeiras e colunas previstas na ordem 1, 2, 3, 5:

`[[159,0,1,1],[31,3,0,0],[81,0,15,28],[123,0,0,1]]`

O modelo previu Alimentação em **394/443** linhas, Transporte em 3, Moradia e contas em 16 e Lazer e compras em 30. Acertou 159/161 de Alimentação, mas apenas 3/34 de Transporte, 15/124 de Moradia e contas e 1/124 de Lazer e compras. Na validação, previu Moradia e contas apenas uma vez, incorretamente. A tendência a Alimentação já era visível antes de olhar o teste. A distribuição de linhas de treino (363/180/255/192) é menos desigual que a de validação (411/31/103/128); a distribuição de famílias de Moradia e contas (15/5/5) é pequena em todas as partições.

Exemplos comerciais sem nomes pessoais: `LIDL` aparece muitas vezes na validação e `O2` no teste. Descrições como `TESCO STORE 3033` contêm códigos de loja; a origem contém descrições truncadas a 18 caracteres. Uma transação `BookingUK (LTD)` foi rotulada como Transporte na fonte; o nome, isoladamente, não diz se a despesa foi passagem ou hospedagem. Isso é **ambiguidade observada**, não prova de erro no rótulo. A planilha tem 40 descrições normalizadas ligadas a mais de um rótulo original. `Amazon`, saques, poupança e outras categorias amplas continuam excluídos. Não foram criadas regras a partir de erros do teste.

## Termos e evidência lexical no treino

Contando uma vez por família, termos recorrentes de Alimentação incluem `food` (5), `subway` (4), `cafe` (3), `pizza` (3), `coffee` (3). Transporte inclui `gwr` (4), `trains` (2), `easyjet` (2), `arriva` (2). Moradia e contas tem apenas `water` em duas famílias; as demais palavras específicas aparecem em uma família cada. Lazer e compras inclui `odeon` (3) e `shop` (2). Prefixos de quatro letras `subw` (4 famílias de Alimentação) e `odeo` (3 de Lazer e compras) ilustram sinais úteis, mas insuficientes para nomes inéditos. Sufixos genéricos como `ltd` ocorrem em várias classes; por isso não foram usados como regra.

## Abstenção anterior

No score ≥0,50, a validação aceitou 289 linhas de 19 famílias, com 6 erros. **207/289 aceitas (71,6%)** eram de uma única família `LIDL`; houve erro em três famílias aceitas. O teste aceitou 70 linhas de 19 famílias, com 10 erros em quatro famílias; 32/70 aceitas vieram de uma única família `TESCO`. O critério da Etapa 1 era ao menos 20 aceitas e erro por linha ≤10% na validação. Ele foi atendido ali (2,1%), mas falhou no teste (14,3%). A amostra efetiva por família é pequena. Nenhum score foi calibrado como probabilidade.

## Hipóteses e decisões para a comparação

**Sustentado pelos dados:** repetições por família dominam parte das métricas; a classe 3 tem poucas famílias; a previsão favorece classe 1; a política de abstenção não generalizou. **Hipótese a testar:** dar peso semelhante às famílias e equilibrar classes durante treino pode reduzir a dominância. Compararemos as três representações já usadas, regularização e pesos derivados **somente do treino**. Escolha de configuração e limiar ocorrerá apenas na validação. Não criaremos listas de palavras a partir do teste nem alteraremos as partições. Como a validação tem cinco famílias da classe 3, uma melhora isolada de linhas pode ser instável; a comparação informará métricas por linha e por família.
