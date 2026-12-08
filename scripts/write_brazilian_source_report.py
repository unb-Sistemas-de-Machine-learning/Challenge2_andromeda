"""Summarize source audits and aggregate evaluations without private recipient names."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LABELS = ["ALIMENTACAO", "TRANSPORTE", "CASA_SERVIÇOS", "LAZER", "EDUCACAO", "SAUDE", "OUTRAS_DESPESAS"]
SOURCES = {
    "ANP": ("anp_retailers_2026_12_07", "recipient_synthetic_cnpj_anp_candidate", "avaliacao_incremento_anp.json", "candidate_anp"),
    "Cadastur": ("cadastur_agencies_2026_q3", "recipient_synthetic_cnpj_cadastur_candidate", "avaliacao_incremento_cadastur.json", "candidate_cadastur"),
    "CNES": ("cnes_establishments_2026_12", "recipient_synthetic_cnpj_cnes_candidate", "avaliacao_incremento_cnes.json", "candidate_cnes"),
    "OSM Norte": ("osm_norte_2026_12_07", "recipient_synthetic_cnpj_osm_norte_candidate", "avaliacao_incremento_osm_norte.json", "candidate_osm_norte"),
    "INEP PE": ("inep_pe_schools_2026_12_07", "recipient_synthetic_cnpj_inep_pe_candidate", "avaliacao_incremento_inep_pe.json", "candidate_inep_pe"),
    "e-MEC design": ("emec_design_subset_2026_12_07", "recipient_synthetic_cnpj_emec_design_candidate", "avaliacao_incremento_emec_design.json", "candidate_emec_design"),
    "Rede Cultura Viva": ("cultura_viva_spaces_2026_12_07", "recipient_synthetic_cnpj_cultura_viva_candidate", "avaliacao_incremento_cultura_viva.json", "candidate_cultura_viva"),
    "Mapa da Cultura": ("mapa_cultura_spaces_2026_12_07", "recipient_synthetic_cnpj_mapa_cultura_candidate", "avaliacao_incremento_mapa_cultura.json", "candidate_mapa_cultura"),
}
MLFLOW_RUNS = {
    "ANP": "ecc3a3bff90244cba7552e8476d2fa09",
    "Cadastur": "8a47c5839cd54a49821aca20709e9e7d",
    "CNES": "8892261b716542139d9f5c6bca0c1574",
    "OSM Norte": "31e46baeef2c4901bbcfb74594edc220",
    "INEP PE": "933e76393e7940c0a83bfbc4962b0fe5",
    "e-MEC design": "a4a6ce1ff4fc4a2b9a9889d04776d1de",
    "Rede Cultura Viva": "62fbede8cab845f2a09e010af9baba5d",
    "Mapa da Cultura": "af34646e8e544726b9dbf5be7687014b",
}
PRIMARY_PROMOTION_RUN = "bb2aef8cbbe2400ea4f72b28e743a197"


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def top_confusions(matrix, count=4):
    pairs = sorted(((value, LABELS[i], LABELS[j]) for i, row in enumerate(matrix) for j, value in enumerate(row) if i != j and value), reverse=True)
    return "; ".join(f"{real} → {pred}: {n}" for n, real, pred in pairs[:count])


def main():
    baseline_public = read(ROOT / "reports/baseline_registered_synthetic.json")["models"]["accepted_previous"]
    baseline_real = read(ROOT / "dadossensiveis/avaliacao_modelo_extratos.json")["teste_completo"]
    source_data = {}
    for label, (folder, model, private_file, candidate_key) in SOURCES.items():
        source_data[label] = {
            "audit": read(ROOT / "data/processed" / folder / "audit.json"),
            "public": read(ROOT / "models" / model / "evaluation.json"),
            "private": read(ROOT / "dadossensiveis" / private_file),
            "candidate_key": candidate_key,
        }
    cnpj_public = source_data["ANP"]["public"]["prior_synthetic_cnpj"]
    cnpj_real = source_data["ANP"]["private"]["prior_synthetic_cnpj"]
    lines = [
        "# Fontes brasileiras e classificação de destinatários",
        "",
        "## Decisão",
        "",
        "**Principal selecionado pelo usuário:** `models:/finapp-recipient-primary@champion` (versão 1), candidato sintético + CNPJ + INEP PE. Sua seleção prioriza o maior macro-F1 observado no extrato real: 0,462, ante 0,343 do sintético + CNPJ. A acurácia real caiu de 0,444 para 0,414 e o macro-F1 sintético caiu de 0,557 para 0,550. O modelo anteriormente aceito `models:/finapp-recipient-family-experimental/1` permanece preservado. As sete fontes solicitadas e a fonte adicional Rede Cultura Viva foram avaliadas separadamente.",
        "",
        "A seleção atual foi uma decisão explícita do usuário após ver as métricas e substitui o critério experimental de promoção para este candidato. Para futuras escolhas, a regra documentada antes de novos ensaios é exigir ganho de macro-F1 de pelo menos 0,02 no holdout sintético e tolerar no máximo queda de 0,02 em macro-F1 e acurácia no extrato real, além de um teste novo por famílias. Esta regra foi escrita depois dos ensaios desta página e não os transforma em validação cega.",
        "",
        "## Preparação das fontes",
        "",
        "| Fonte | Lidos | Sem evidência / ambíguos | Outros excluídos | Duplicados | Mantidos | Classe |",
        "| --- | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for label, data in source_data.items():
        audit = data["audit"]
        category = ", ".join(f"{name}: {count}" for name, count in audit["por_categoria"].items())
        excluded = sum(audit.get(key, 0) for key in ("desativados", "inativos_ou_sem_id", "inativos_publicos_ou_sem_cnpj", "individuais_ou_sem_nome", "conflitos_tags", "conflitos_nome_categoria"))
        lines.append(f"| {label} | {audit['obtidos']} | {audit.get('sem_evidencia_ou_ambiguos', 0)} | {excluded} | {audit['duplicados']} | {audit['mantidos']} | {category} |")
    lines += [
        "",
        "Os CSVs preparados contêm exatamente `destinatario,categoria`. CNPJ, natureza jurídica, situação cadastral e atividade foram usados somente para selecionar e rotular os registros; não entram nos atributos do modelo. Cada ensaio acrescentou 100 nomes de uma fonte ao candidato sintético + CNPJ, com deduplicação por família frente ao desenvolvimento e aos dois conjuntos de avaliação. Dados privados nunca foram transmitidos às fontes.",
        "",
        "## Holdout sintético fixo",
        "",
        "105 destinatários, sete classes. Este holdout já havia sido inspecionado em experimentos anteriores; 13 nomes compartilham família de marca com o treino sintético + CNPJ. Portanto, não é um teste cego nem completamente independente por família.",
        "",
        "| Modelo | Acurácia | Macro-F1 | Macro-F1 em famílias não vistas |",
        "| --- | ---: | ---: | ---: |",
        f"| Anterior registrado | {baseline_public['accuracy']:.3f} | {baseline_public['macro_f1']:.3f} | não reavaliado nesta rodada |",
        f"| Sintético + CNPJ | {cnpj_public['accuracy']:.3f} | {cnpj_public['macro_f1_present']:.3f} | {source_data['ANP']['public']['family_unseen_prior']['macro_f1_present']:.3f} |",
    ]
    for label, data in source_data.items():
        p = data["public"]
        candidate = p[data["candidate_key"]]
        lines.append(f"| + {label} | {candidate['accuracy']:.3f} | {candidate['macro_f1_present']:.3f} | {p[data['candidate_key'].replace('candidate_', 'family_unseen_')]['macro_f1_present']:.3f} |")
    lines += [
        "",
        "## Extrato bancário real",
        "",
        "232 lançamentos rotulados de 67 destinatários; `EDUCACAO` não possui suporte. Os rótulos foram revisados por regras locais e não por comprovantes de compra. O CSV original permanece somente em `dadossensiveis/`. O extrato já foi inspecionado, logo os resultados são exploratórios.",
        "",
        "| Modelo | Acurácia | Macro-F1 das seis classes presentes | Acurácia em famílias não vistas |",
        "| --- | ---: | ---: | ---: |",
        f"| Anterior registrado | {baseline_real['acuracia_lancamentos']:.3f} | {baseline_real['f1_macro_lancamentos_classes_presentes']:.3f} | não reavaliado nesta rodada |",
        f"| Sintético + CNPJ | {cnpj_real['accuracy']:.3f} | {cnpj_real['macro_f1_present']:.3f} | {source_data['ANP']['private']['family_unseen_prior']['accuracy']:.3f} |",
    ]
    for label, data in source_data.items():
        p = data["private"]
        candidate = p[data["candidate_key"]]
        lines.append(f"| + {label} | {candidate['accuracy']:.3f} | {candidate['macro_f1_present']:.3f} | {p[data['candidate_key'].replace('candidate_', 'family_unseen_')]['accuracy']:.3f} |")
    lines += [
        "",
        "Nove dos 67 destinatários reais compartilham família de marca com o treino sintético + CNPJ; o recorte sem essas famílias está nos JSONs privados. Ele também não é um teste cego.",
        "",
        "### F1 por categoria no extrato real",
        "",
        "| Categoria | Anterior | Sintético + CNPJ | " + " | ".join("+ " + name for name in SOURCES) + " |",
        "| --- | ---: | ---: | " + " | ".join("---:" for _ in SOURCES) + " |",
    ]
    for category in LABELS:
        base = baseline_real["por_categoria"].get(category, {}).get("f1", 0.0)
        cnpj = cnpj_real["per_category"][category]["f1-score"]
        scores = [source_data[name]["private"][source_data[name]["candidate_key"]]["per_category"][category]["f1-score"] for name in SOURCES]
        lines.append(f"| {category} | {base:.3f} | {cnpj:.3f} | " + " | ".join(f"{score:.3f}" for score in scores) + " |")
    lines += ["", "### Principais confusões no extrato real", ""]
    baseline_matrix = baseline_real["matriz_confusao"]["contagens"]
    lines.append(f"- Anterior: {top_confusions(baseline_matrix)}.")
    lines.append(f"- Sintético + CNPJ: {top_confusions(cnpj_real['confusion_matrix'])}.")
    for label, data in source_data.items():
        matrix = data["private"][data["candidate_key"]]["confusion_matrix"]
        lines.append(f"- + {label}: {top_confusions(matrix)}.")
    lines += [
        "",
        "As matrizes completas de sete rótulos e precisão/recall por classe estão em `reports/baseline_registered_synthetic.json`, `models/recipient_synthetic_cnpj_*_candidate/evaluation.json` e `dadossensiveis/avaliacao_incremento_*.json`. Os arquivos privados não são versionados.",
        "",
        "## MLflow e Airflow",
        "",
        "O DAG `log_brazilian_source_evaluations` concluiu oito jobs no experimento MLflow `finapp-recipient-brazilian-source-evaluations` (ID 5). Esses runs preservam a avaliação histórica e estão marcados `decision=rejected`. Depois da escolha explícita do usuário, o DAG `promote_inep_pe_recipient` concluiu com sucesso e criou o run principal `" + PRIMARY_PROMOTION_RUN + "`, registrado como `finapp-recipient-primary/1` com alias `champion`. O carregamento pelo alias e uma inferência foram verificados. Somente métricas e JSON agregados do extrato real foram registrados.",
        "",
        "| Fonte | Run ID de avaliação | Decisão histórica |",
        "| --- | --- | --- |",
        *[f"| {label} | `{run_id}` | rejeitado |" for label, run_id in MLFLOW_RUNS.items()],
        "",
        "## Disponibilidade das demais fontes",
        "",
        "- OSM/Geofabrik: testado um extrato PBF da região Norte, não a cobertura nacional. A categoria veio das tags de estabelecimento, e nomes sem termo comercial explícito foram excluídos.",
        "- INEP: o host do ZIP nacional encerrou a conexão. Foi testada a tabela de escolas de Pernambuco publicada pela Condepe/Fidem, derivada do Censo Escolar 2025 e Catálogo de Escolas; somente privadas ativas com CNPJ e nome institucional.",
        "- e-MEC: o CSV oficial respondeu HTTP 403. Foi testado um recorte secundário documentado de cursos de design, somente instituições ativas com nome institucional; não representa todas as IES brasileiras.",
        "- Mapa da Cultura: o endereço legado respondeu HTTP 403; o endpoint nacional `mapassaas.cultura.gov.br` funcionou. A consulta filtrou na origem teatros, museus e centros culturais privados ativos; nomes sem termo explícito de estabelecimento foram excluídos.",
        "- Rede Cultura Viva: fonte adicional correlata e distinta, com CSV oficial de espaços coletivos. O CSV original incluía dados pessoais, que não foram persistidos nem enviados ao MLflow.",
        "- As oito fontes têm URL, esquema e regras de filtragem nos scripts `scripts/prepare_*` e nos JSONs de auditoria.",
        "",
        "## Execução e limites",
        "",
        "Os scripts `prepare_*` fazem a coleta e materializam CSV/Parquet. `evaluate_*_increment.py` e `evaluate_remaining_increment.py` reconstroem o desenvolvimento sintético e o CNPJ anterior, acrescentam até 100 nomes por fonte e avaliam o mesmo holdout e o mesmo CSV real localmente. Não houve escolha de hiperparâmetros pelo extrato. A fonte CNPJ original ainda usa rótulos inferidos de CNAE, e os dados sintéticos usam rótulos artificiais; nenhuma métrica mede de forma definitiva compras futuras.",
        "",
    ]
    output = ROOT / "reports/brazilian_source_comparison.md"
    output.write_text("\n".join(lines), encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
