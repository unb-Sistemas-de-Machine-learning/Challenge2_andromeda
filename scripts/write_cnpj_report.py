"""Write a reproducible human-readable report from saved CNPJ artifacts."""
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def main():
    audit = json.loads((ROOT / "data/processed/cnpj_business_2026_11/audit.json").read_text(encoding="utf-8"))
    meta = json.loads((ROOT / "models/cnpj_business_classifier/metadata.json").read_text(encoding="utf-8"))
    labels = list(meta["categories"].values())
    test = meta["test"]
    lines = [
        "# Candidato CNPJ 2026-11",
        "",
        "O modelo foi treinado com nomes reais de estabelecimentos e empresas do cadastro CNPJ. Os rótulos são inferidos das atividades econômicas CNAE, não anotados manualmente para cada compra. O candidato não foi ativado na aplicação.",
        "",
        "## Preparação e distribuição",
        "",
        f"- Registros obtidos: {audit['obtidos']}; mantidos: {audit['mantidos']}; nomes inválidos: {audit.get('nomes_invalidos', 0)}; duplicados: {audit['duplicados']}; nomes ambíguos: {audit['nomes_ambiguos']}.",
        f"- Nomes fantasia usados: {audit['fantasia']}; razões sociais usadas: {audit['razao_social']}.",
        f"- Nomes fantasia disponíveis: {audit['fantasia_disponivel']}; razões sociais disponíveis: {audit['razao_social_disponivel']}.",
        f"- Empresas distintas: {audit['empresas_distintas']}; estabelecimentos distintos: {audit['estabelecimentos_distintos']}.",
        "",
        "| Categoria | Total | % | Treino | Validação | Teste |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for label in labels:
        lines.append(f"| {label} | {audit['por_categoria'][label]} | {audit['percentuais'][label]:.2f} | {meta['split_counts']['train'][label]} | {meta['split_counts']['validation'][label]} | {meta['split_counts']['test'][label]} |")
    lines += ["", "## Seleção na validação", ""]
    for name, metrics in meta["validation"].items():
        lines.append(f"- {name}: macro-F1 {metrics['f1_macro']:.3f}.")
    lines += [
        f"- Escolhido: `{meta['chosen_spec']['name']}`.",
        "",
        "## Teste independente",
        "",
        f"Acurácia {test['accuracy']:.3f}; macro-F1 {test['f1_macro']:.3f}; weighted-F1 {test['f1_weighted']:.3f}.",
        "",
        "| Categoria | Precisão | Recall | F1 | Exemplos |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for label in labels:
        item = test["classification_report"][label]
        lines.append(f"| {label} | {item['precision']:.3f} | {item['recall']:.3f} | {item['f1-score']:.3f} | {int(item['support'])} |")
    lines += ["", "Matriz de confusão: linhas reais, colunas previstas, na ordem da tabela acima.", "", "| Real \\ Previsto | " + " | ".join(labels) + " |", "| --- | " + " | ".join(["---:"] * len(labels)) + " |"]
    for label, row in zip(labels, test["confusion_matrix"]):
        lines.append("| " + label + " | " + " | ".join(map(str, row)) + " |")
    confusion = []
    for i, row in enumerate(test["confusion_matrix"]):
        for j, value in enumerate(row):
            if i != j:
                confusion.append((value, labels[i], labels[j]))
    lines += ["", "Maiores confusões: " + "; ".join(f"{a} → {b}: {n}" for n, a, b in sorted(confusion, reverse=True)[:5]) + ".", "", "## Interpretação", "", "O desempenho por classe é baixo, especialmente para nomes genéricos e razões sociais sem indicação da atividade. O balanceamento por peso foi testado na validação e não melhorou o macro-F1 nesta amostra. O baseline sintético anterior usa outra população e outra origem de rótulos; a comparação numérica direta não é válida. Esta amostra vem somente de `estabelecimentos0.parquet`, limitada a 150.000 ativos antes da seleção por classe. Veja `docs/cnpj-classifier.md` para reprodução e `config/cnpj_cnaes_2026_11.json` para os códigos e descrições oficiais usados.", ""]
    output = ROOT / "reports/cnpj_business_classifier_2026_11.md"
    output.write_text("\n".join(lines), encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
