# Avaliação incremental da ANP

Fonte: cadastro oficial de revendedores varejistas de combustíveis automotivos da ANP. Download público de 7.912.957 bytes; o extrato privado não foi enviado à fonte. O arquivo preparado contém somente `destinatario,categoria`.

## Auditoria
Registros lidos: 45868; sem evidência suficiente ou ambíguos: 11264; duplicados: 6165; mantidos: 28439, todos em TRANSPORTE. Cem nomes foram acrescentados ao candidato para evitar domínio de uma classe.

## Comparação

| Conjunto | Métrica | Sintético + CNPJ | + ANP |
| --- | --- | ---: | ---: |
| Teste sintético independente (105 destinatários) | Acurácia | 0.562 | 0.562 |
| Teste sintético independente (105 destinatários) | Macro-F1 das classes presentes | 0.557 | 0.560 |
| Extrato real (232 lançamentos) | Acurácia | 0.444 | 0.422 |
| Extrato real (232 lançamentos) | Macro-F1 das classes presentes | 0.343 | 0.368 |

A mudança de macro-F1 no teste sintético foi somente +0,003. Isso não demonstra uma melhoria robusta. A acurácia real caiu de 0,444 para 0,422, embora o macro-F1 real tenha subido de 0,343 para 0,368. O extrato já havia sido inspecionado, então sua avaliação é exploratória. **Decisão: manter o modelo sintético + CNPJ como melhor candidato; não registrar/promover o incremento ANP.** O modelo ANP foi preservado apenas como experimento em `models/recipient_synthetic_cnpj_anp_candidate/`. Matrizes e métricas por classe estão nos JSONs de avaliação; os resultados privados ficam em `dadossensiveis/`.

O teste sintético tem 105 nomes distintos, mas 13 compartilham família de marca com o treino do candidato anterior. Nos 92 nomes sem família compartilhada, macro-F1 foi 0,484 antes e 0,489 com ANP. No extrato real, 9 dos 67 destinatários compartilham família com o treino anterior; nas demais linhas, macro-F1 foi 0,296 antes e 0,310 com ANP, enquanto a acurácia caiu de 0,326 para 0,300. Estes recortes também não estabelecem ganho robusto. Não é correto chamar o teste completo de independente por família.

## Outras fontes investigadas

Geofabrik oferece extrato nacional OSM PBF de 2 GB, inadequado para esta rodada sem filtragem remota. CNES e Cadastur não responderam ao acesso automatizado tentado; o portal do e-MEC exigiu interação humana. O catálogo do INEP foi localizado, mas não teve CSV acessível verificado nesta rodada. Mapa da Cultura publica API de espaços, mas os dados listados têm atualização antiga; não foram incorporados sem auditoria adicional.
