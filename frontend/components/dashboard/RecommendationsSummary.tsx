import { TextLink } from "@/components/ui/Card";
import Icon from "@/components/ui/Icon";
import { IconTile } from "@/components/ui/primitives";
import type { PopulatedDashboard } from "@/mocks/dashboard/types";

import styles from "./dashboard.module.css";

// Âncora do cartão completo de recomendações, mais abaixo na página.
export const RECOMMENDATIONS_ANCHOR = "recomendacoes";

// Resumo compacto das recomendações no topo do Dashboard (Figma 19:610).
export default function RecommendationsSummary({
  summary,
}: {
  summary: PopulatedDashboard["recommendationsSummary"];
}) {
  return (
    <section className={styles.summary} aria-label="Resumo das recomendações">
      <div className={styles.summaryLabel}>
        <Icon name="sparkles" size={18} />
        <div className={styles.summaryLabelText}>
          <p className="t-small-strong">Recomendações</p>
          <p className={`t-caption ${styles.secondary}`}>{summary.subtitle}</p>
        </div>
      </div>

      {summary.items.map((item) => (
        <a
          key={item.id}
          href={`#${RECOMMENDATIONS_ANCHOR}`}
          className={styles.summaryItem}
        >
          <IconTile icon={item.icon} tone="brand" />
          <span className={styles.summaryItemText}>
            <span className={`t-overline ${styles.brandText}`}>{item.overline}</span>
            <span className="t-small-strong">{item.title}</span>
          </span>
          <span className={styles.summaryImpact}>
            <span className={`t-num-md ${styles.brandText}`}>{item.impact}</span>
            <span className={`t-caption ${styles.muted}`}>{item.impactNote}</span>
          </span>
          <Icon name="chevron-right" size={16} />
        </a>
      ))}

      {summary.pendingNote && (
        <p className={`t-small ${styles.summaryPending}`}>
          <Icon name="clock" size={16} className={styles.pendingIcon} />
          {summary.pendingNote}
        </p>
      )}

      <TextLink href={`#${RECOMMENDATIONS_ANCHOR}`}>Ver detalhes</TextLink>
    </section>
  );
}
