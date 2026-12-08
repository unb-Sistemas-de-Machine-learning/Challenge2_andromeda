import Button from "@/components/ui/Button";
import Icon from "@/components/ui/Icon";
import { formatCurrency } from "@/lib/format";
import { suggestionEvidence } from "@/lib/recurring";
import type { RecurringSuggestion } from "@/mocks/recurring/types";

import styles from "./recurring.module.css";

// Recurrence Suggestion (Figma 102:358): recorrência sugerida pela IA, com
// evidência e método. Confirmar adiciona ao total mensal; Descartar remove a
// sugestão (US05.03).
export default function RecurrenceSuggestion({
  suggestion,
  onConfirm,
  onDiscard,
}: {
  suggestion: RecurringSuggestion;
  onConfirm: () => void;
  onDiscard: () => void;
}) {
  const titleId = `sugestao-${suggestion.id}`;
  return (
    <article className={styles.suggestion} aria-labelledby={titleId}>
      <p className={`t-label ${styles.kicker}`}>
        <Icon name="sparkles" size={14} />
        Sugestão da IA · aguardando sua confirmação
      </p>
      <div className={styles.suggestionTitle}>
        <h3 id={titleId} className="t-h3">
          {suggestion.name}
        </h3>
        <p className="t-num-md">{formatCurrency(suggestion.amount)}/mês</p>
      </div>
      <p className={`t-small ${styles.secondary}`}>{suggestionEvidence(suggestion)}</p>
      <p className={`t-caption ${styles.muted}`}>
        Método: frequência, descrição e valor semelhantes (≥ 3 ocorrências)
      </p>
      <div className={styles.suggestionActions}>
        <Button size="sm" variant="primary" onClick={onConfirm}>
          Confirmar recorrência
        </Button>
        <Button size="sm" onClick={onDiscard}>
          Descartar
        </Button>
      </div>
    </article>
  );
}
