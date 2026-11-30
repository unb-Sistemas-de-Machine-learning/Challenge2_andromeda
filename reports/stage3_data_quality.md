# Qualidade e preparação da Etapa 3

Pipeline: `scripts/prepare_stage3_data.py`; entrada versionada `config/stage3_budgi_expense_source.json` (seção `expense` da fonte MIT); mapeamento `config/stage3_mapping.json`; saída local `data/processed/stage3_dataset.csv`; agregados em `reports/stage3_data_summary.json`. O snapshot foi reconstruído a partir da página pública do JSON, pois o download bruto falhou por DNS. O hash SHA-256 de cada entrada está no resumo para detectar mudanças. Ao obter acesso bruto, comparar o snapshot com a versão upstream antes de qualquer uso ampliado.

**Unidade de linha: ocorrência de palavra-chave curada, não transação.** O arquivo de saída conserva `description_original` e `description_normalized`, grupo/rótulo original, decisão e razão do mapeamento, fonte, versão, tipo de rótulo e estado. Não há saldo, valor, data ou ID bancário. O texto original é controlado no CSV processado e não é repetido nos relatórios públicos. `family_id` é hash do termo normalizado, **não identificador de estabelecimento verificado**.

| Indicador | Valor |
|---|---:|
| Ocorrências totais | 754 |
| Termos normalizados distintos | 658 |
| Compatíveis e sem duplicata/conflito, com rótulo fraco | 232 |
| Incompatíveis | 330 |
| Duplicatas (mesma classe ou grupo) | 174 |
| Conflitos de mapeamento | 18 |
| Ausentes | 0 |
| Transações reais | 0 |
| Linhas de teste independente | 0 |

Distribuição das 232 ocorrências fracas elegíveis: classe 1: 79; 2: 44; 3: 45; 4: 25; 5: 39. Essas quantidades **não** representam suporte de transações nem famílias comerciais independentes. Há termos presentes em grupos distintos, inclusive seguro sob Saúde e IPTU sob Moradia/Imposto. Ocorrências duplicadas e conflitantes ficam auditáveis, mas são retiradas da sonda. Grupos incompatíveis continuam no CSV com categoria vazia; nenhuma classe foi preenchida artificialmente.

Descrições truncadas: não há comprimento bancário ou esquema de truncamento conhecido neste léxico; não é possível estimar frequência de truncamento de transações. Vazamento: não houve divisão de treino/validação/teste nesta etapa. Um futuro corte por termo seria contaminado por variantes e pela origem curada comum; por isso foi deliberadamente omitido. Nenhum exemplo do léxico pode ser usado para alegar generalização a estabelecimento não visto.
