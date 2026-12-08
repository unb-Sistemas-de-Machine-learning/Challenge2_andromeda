import type { IconName } from "@/components/ui/Icon";
import Icon from "@/components/ui/Icon";
import { IconTile } from "@/components/ui/primitives";
import { formatCurrency, formatPercent } from "@/lib/format";

import styles from "./dashboard.module.css";

interface KpiCardProps {
  label: string;
  icon: IconName;
  value: number;
  // Valor do período anterior; null quando não há base de comparação.
  previous: number | null;
  previousLabel: string;
  // Se subir é bom (receitas, saldo) ou ruim (despesas) para o usuário.
  higherIsBetter: boolean;
  emptyComparison: string;
  brand?: boolean;
}

// Indicador com comparação obrigatória ao período anterior (KPI Card, US04.01).
export default function KpiCard({
  label,
  icon,
  value,
  previous,
  previousLabel,
  higherIsBetter,
  emptyComparison,
  brand = false,
}: KpiCardProps) {
  const change =
    previous === null || previous === 0
      ? null
      : ((value - previous) / Math.abs(previous)) * 100;
  const direction = change === null || Math.abs(change) < 0.05 ? 0 : Math.sign(change);
  const sentiment =
    direction === 0
      ? "neutral"
      : (direction > 0) === higherIsBetter
        ? "positive"
        : "negative";

  return (
    <article className={`${styles.kpi} ${brand ? styles.kpiBrand : ""}`}>
      <div className={styles.kpiHeader}>
        <h2 className={`t-body-md ${styles.kpiLabel}`}>{label}</h2>
        <IconTile icon={icon} tone={brand ? "onBrand" : "brand"} />
      </div>
      <p className="t-kpi">{formatCurrency(value)}</p>
      <div className={`t-small ${styles.kpiComparison}`}>
        {previous === null ? (
          <span>{emptyComparison}</span>
        ) : change === null ? (
          // Período anterior zerado: não há variação percentual, só o valor.
          <span>
            vs. {previousLabel}: {formatCurrency(previous)}
          </span>
        ) : (
          <>
            <span className={`t-label ${styles.delta} ${styles[`delta-${sentiment}`]}`}>
              {direction !== 0 && (
                <Icon name={direction > 0 ? "arrow-up" : "arrow-down"} size={12} />
              )}
              <span className="sr-only">
                {direction > 0 ? "Aumento de" : direction < 0 ? "Queda de" : "Variação de"}
              </span>
              {formatPercent(Math.abs(change))}
            </span>
            <span>
              vs. {previousLabel}: {formatCurrency(previous)}
            </span>
          </>
        )}
      </div>
    </article>
  );
}
