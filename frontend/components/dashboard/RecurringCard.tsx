"use client";

import { useState } from "react";

import Button from "@/components/ui/Button";
import Card, { CardHeader } from "@/components/ui/Card";
import DataNotice from "@/components/ui/DataNotice";
import Icon from "@/components/ui/Icon";
import { IconTile } from "@/components/ui/primitives";
import { formatCurrency, formatPercent } from "@/lib/format";
import { demoRoutes } from "@/lib/routes";
import type { RecurringData, RecurringItem } from "@/mocks/dashboard/types";

import styles from "./dashboard.module.css";

function RecurringList({ items }: { items: RecurringItem[] }) {
  return (
    <ul className={styles.recurringList}>
      {items.map((item) => (
        <li key={item.id} className={styles.recurringRow}>
          <IconTile icon="repeat" tone="subtle" />
          <span className={styles.recurringText}>
            <span className="t-small-strong">{item.name}</span>
            <span className={`t-caption ${styles.muted}`}>{item.meta}</span>
          </span>
          <span className="t-num-md">{formatCurrency(item.value)}</span>
        </li>
      ))}
    </ul>
  );
}

type SuggestionStatus = "pendente" | "confirmada" | "descartada";

// Recorrentes e assinaturas (Figma 15:357, US05.03). A sugestão pendente pode
// ser confirmada (entra no total) ou descartada; a escolha é só local.
export default function RecurringCard({
  data,
  monthExpenses,
}: {
  data: RecurringData;
  // Despesas do mês, para calcular a participação das recorrências.
  monthExpenses: number;
}) {
  const [status, setStatus] = useState<SuggestionStatus>("pendente");

  if (data.kind === "profile") {
    const total = data.items.reduce((sum, item) => sum + item.value, 0);
    return (
      <Card>
        <CardHeader
          title="Recorrentes e assinaturas"
          subtitle={data.subtitle}
          action={{ label: "Ver todas", href: demoRoutes.recorrentes }}
        />
        <DataNotice {...data.notice} />
        <RecurringList items={data.items} />
        <p className={styles.profileTotal}>
          <span className={`t-small ${styles.secondary}`}>Total informado</span>
          <span className="t-num-md">{formatCurrency(total)}/mês</span>
        </p>
      </Card>
    );
  }

  const suggestion = data.suggestion;
  const items =
    suggestion && status === "confirmada"
      ? [...data.items, suggestion.item]
      : data.items;
  const total = items.reduce((sum, item) => sum + item.value, 0);
  const share = monthExpenses > 0 ? (total / monthExpenses) * 100 : 0;

  return (
    <Card>
      <CardHeader
        title="Recorrentes e assinaturas"
        subtitle={data.subtitle}
        action={{ label: "Ver todas", href: demoRoutes.recorrentes }}
      />

      <div className={styles.total}>
        <p className={styles.totalValue}>
          <span className="t-num-lg">{formatCurrency(total)}</span>
          <span className={`t-small ${styles.secondary}`}>por mês</span>
        </p>
        <p className={`t-caption ${styles.muted}`}>
          {items.length} despesas confirmadas · {formatPercent(share)} das despesas do mês
        </p>
      </div>

      <RecurringList items={items} />

      {suggestion && status === "pendente" && (
        <div className={styles.suggestion} role="group" aria-label={suggestion.title}>
          <p className={`t-label ${styles.suggestionTitle}`}>
            <Icon name="sparkles" size={14} />
            {suggestion.title}
          </p>
          <p className="t-small">{suggestion.description}</p>
          <div className={styles.actions}>
            <Button size="sm" variant="secondary" onClick={() => setStatus("confirmada")}>
              Confirmar
            </Button>
            <Button size="sm" variant="ghost" onClick={() => setStatus("descartada")}>
              Descartar
            </Button>
          </div>
        </div>
      )}

      {suggestion && status !== "pendente" && (
        <p className={`t-small ${styles.statusLine}`} role="status">
          <Icon name="check-circle" size={16} className={styles.statusIcon} />
          {status === "confirmada"
            ? `${suggestion.item.name} incluída nas recorrências.`
            : "Sugestão descartada."}
          <button
            type="button"
            className={styles.linkButton}
            onClick={() => setStatus("pendente")}
          >
            Desfazer
          </button>
        </p>
      )}
    </Card>
  );
}
