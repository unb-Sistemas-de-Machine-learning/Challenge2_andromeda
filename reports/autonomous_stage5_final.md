# Etapa 5 — avaliação sintética do híbrido

Conjunto totalmente sintético e criado para diagnóstico funcional. Não estima desempenho em extratos brasileiros reais. Configuração congelada em `stage5_hybrid_design.md` antes da execução. Correções de adaptação e casos de avaliação têm famílias e descrições normalizadas disjuntas. As 5 linhas ambíguas não têm rótulo verdadeiro e não entram no F1; sugestões nelas são contadas separadamente.

| Componente | Macro-F1 de sugestões | Cobertura de sugestões | Erro entre sugestões rotuladas | Sugestões em ambíguas | Revisão | Cobertura automática | Latência mediana ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| current_classifier | 0.230 | 0.200 | 0.200 | 0 | 1,000 | 0,000 | 0.037 |
| rules_only | 0.400 | 0.200 | 0.000 | 0 | 1,000 | 0,000 | 0.003 |
| retrieval_only_after_confirmed_corrections | 0.667 | 0.400 | 0.000 | 0 | 1,000 | 0,000 | 0.006 |
| hybrid_before_corrections | 0.470 | 0.320 | 0.125 | 0 | 1,000 | 0,000 | 0.676 |
| hybrid_after_corrections | 0.863 | 0.680 | 0.059 | 0 | 1,000 | 0,000 | 0.758 |

## Por categoria

| Componente | Classe | Precisão | Recall | F1 | Suporte |
|---|---:|---:|---:|---:|---:|
| current_classifier | 1 | 0.750 | 0.750 | 0.750 | 4 |
| current_classifier | 2 | 1.000 | 0.250 | 0.400 | 4 |
| current_classifier | 3 | 0.000 | 0.000 | 0.000 | 4 |
| current_classifier | 4 | 0.000 | 0.000 | 0.000 | 4 |
| current_classifier | 5 | 0.000 | 0.000 | 0.000 | 4 |
| rules_only | 1 | 1.000 | 0.250 | 0.400 | 4 |
| rules_only | 2 | 1.000 | 0.250 | 0.400 | 4 |
| rules_only | 3 | 1.000 | 0.250 | 0.400 | 4 |
| rules_only | 4 | 1.000 | 0.250 | 0.400 | 4 |
| rules_only | 5 | 1.000 | 0.250 | 0.400 | 4 |
| retrieval_only_after_confirmed_corrections | 1 | 1.000 | 0.500 | 0.667 | 4 |
| retrieval_only_after_confirmed_corrections | 2 | 1.000 | 0.500 | 0.667 | 4 |
| retrieval_only_after_confirmed_corrections | 3 | 1.000 | 0.500 | 0.667 | 4 |
| retrieval_only_after_confirmed_corrections | 4 | 1.000 | 0.500 | 0.667 | 4 |
| retrieval_only_after_confirmed_corrections | 5 | 1.000 | 0.500 | 0.667 | 4 |
| hybrid_before_corrections | 1 | 0.750 | 0.750 | 0.750 | 4 |
| hybrid_before_corrections | 2 | 1.000 | 0.250 | 0.400 | 4 |
| hybrid_before_corrections | 3 | 1.000 | 0.250 | 0.400 | 4 |
| hybrid_before_corrections | 4 | 1.000 | 0.250 | 0.400 | 4 |
| hybrid_before_corrections | 5 | 1.000 | 0.250 | 0.400 | 4 |
| hybrid_after_corrections | 1 | 0.800 | 1.000 | 0.889 | 4 |
| hybrid_after_corrections | 2 | 1.000 | 0.750 | 0.857 | 4 |
| hybrid_after_corrections | 3 | 1.000 | 0.750 | 0.857 | 4 |
| hybrid_after_corrections | 4 | 1.000 | 0.750 | 0.857 | 4 |
| hybrid_after_corrections | 5 | 1.000 | 0.750 | 0.857 | 4 |

Previsões por caso e custos estruturados estão em `stage5_results.json`. Macro-F1 inclui abstenções como ausência de acerto; precisão inclui sugestões feitas em linhas ambíguas como falsos positivos. Como nenhuma previsão é aceita sem revisão, a taxa de erro **entre aceitas** é indefinida, não zero. Tempo é mediana local em 25 chamadas, não benchmark de produção.

O índice local de 10 correções foi montado em 1.418 ms; o SQLite temporário ocupou 12288 bytes. Não houve download de modelo ou chamada de rede. Esses custos são de execução local pequena e não projetam escala.

Os exemplos foram construídos com termos compartilhados entre famílias de adaptação e teste, favorecendo recuperação. Regras contêm alguns aliases exatos presentes na avaliação sintética. Esses fatores demonstram o mecanismo, mas limitam fortemente a generalização. Saúde recebe sugestões locais experimentais, sem validação para automação. O baseline v1 não prevê Saúde. Nenhum modelo ou limiar foi selecionado usando este teste.
