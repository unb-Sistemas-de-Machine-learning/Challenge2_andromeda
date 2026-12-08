"use client";

import Card, { CardHeader } from "@/components/ui/Card";
import Icon from "@/components/ui/Icon";
import { ProgressBar } from "@/components/ui/primitives";
import { rankCategories } from "@/lib/dashboard";
import { formatCurrency, formatPercent } from "@/lib/format";
import { routes } from "@/lib/routes";
import type { CategorySpending } from "@/mocks/dashboard/types";

import styles from "./dashboard.module.css";

const OTHER = "Outros";

// Tela de Transações (T11), já filtrada pela categoria selecionada (US04.02).
// No modo demonstrativo as categorias são fictícias: o filtro abre Transações
// também no modo demonstrativo (?estado=lista). Com dados reais, Transações
// ainda não filtra por categoria e abre a lista completa.
function transactionsHref(category: string | null, demo: boolean) {
  if (!category || !demo) return routes.transacoes;
  const query = new URLSearchParams({ categoria: category, origem: "dashboard", estado: "lista" });
  return `${routes.transacoes}?${query}`;
}

// Paleta das categorias por posição; "Outros" usa sempre o tom neutro.
function categoryColors(names: string[]) {
  let position = 0;
  return names.map((name) => {
    if (name === OTHER) return "var(--color-chart-cat-other)";
    position = Math.min(position + 1, 5);
    return `var(--color-chart-cat-${position})`;
  });
}

// Gastos por categoria (Figma 15:291, US04.02): ordenados, com valor, % e a
// maior despesa destacada. Clicar filtra as últimas transações.
export default function CategorySpendingCard({
  items,
  partialNote,
  selected,
  onSelect,
  demo = true,
}: {
  items: CategorySpending[];
  partialNote?: string;
  selected: string | null;
  onSelect: (category: string | null) => void;
  demo?: boolean;
}) {
  const ranked = rankCategories(items);
  const colors = categoryColors(ranked.map((item) => item.name));
  const total = items.reduce((sum, item) => sum + item.value, 0);
  const subtitle = `${formatCurrency(total)} em despesas${partialNote ? ` · ${partialNote}` : ""}`;

  return (
    <Card>
      <CardHeader
        title="Gastos por categoria"
        subtitle={subtitle}
        action={{ label: "Ver transações", href: transactionsHref(selected, demo) }}
      />

      {ranked.length > 0 ? (
        <ul className={styles.categoryList}>
          {ranked.map((item, index) => {
            const isSelected = selected === item.name;
            return (
              <li key={item.name}>
                <button
                  type="button"
                  className={`${styles.categoryRow} ${isSelected ? styles.categoryRowSelected : ""}`}
                  aria-pressed={isSelected}
                  onClick={() => onSelect(isSelected ? null : item.name)}
                >
                  <span className={styles.categoryTop}>
                    <span
                      className={`${item.highlight ? "t-small-strong" : "t-small"} ${styles.categoryName}`}
                    >
                      {item.name}
                      {item.highlight && <span className="sr-only"> (maior despesa)</span>}
                    </span>
                    <span className="t-num-md">{formatCurrency(item.value)}</span>
                    <span className={`t-caption ${styles.categoryPercent}`}>
                      {formatPercent(item.percent)}
                    </span>
                  </span>
                  <ProgressBar
                    value={item.percent}
                    label={`${item.name}: ${formatPercent(item.percent)} das despesas`}
                    color={colors[index]}
                  />
                </button>
              </li>
            );
          })}
        </ul>
      ) : (
        <p className={`t-small ${styles.emptyText}`}>
          Nenhuma despesa categorizada no período selecionado.
        </p>
      )}

      <p className={`t-caption ${styles.hint}`}>
        <Icon name="info" size={14} />
        Clique em uma categoria para ver as transações.
      </p>
    </Card>
  );
}
