"use client";

import { useState } from "react";

import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import Card, { CardHeader } from "@/components/ui/Card";
import Icon from "@/components/ui/Icon";
import { formatDateShort, formatSignedCurrency } from "@/lib/format";
import { routes } from "@/lib/routes";
import type { TransactionItem, TransactionsData } from "@/mocks/dashboard/types";

import styles from "./dashboard.module.css";

// Âncora usada pelo cartão de categorias para levar até a tabela.
export const TRANSACTIONS_ANCHOR = "ultimas-transacoes";

const INCOME = "Receita";

function ReviewForm({
  item,
  categories,
  onConfirm,
  onCancel,
}: {
  item: TransactionItem;
  categories: string[];
  onConfirm: (category: string) => void;
  onCancel: () => void;
}) {
  const [value, setValue] = useState(item.category);
  return (
    <span className={styles.reviewForm}>
      <span className={styles.select}>
        <label htmlFor={`categoria-${item.id}`} className="sr-only">
          Categoria de {item.description}
        </label>
        <select
          id={`categoria-${item.id}`}
          value={value}
          onChange={(event) => setValue(event.target.value)}
        >
          {categories.map((name) => (
            <option key={name} value={name}>
              {name}
            </option>
          ))}
        </select>
        <Icon name="chevron-down" size={16} className={styles.selectIcon} />
      </span>
      <Button size="sm" variant="primary" onClick={() => onConfirm(value)}>
        Confirmar
      </Button>
      <Button size="sm" variant="ghost" onClick={onCancel}>
        Cancelar
      </Button>
    </span>
  );
}

// Últimas transações (Figma 15:469). Classificações de baixa confiança podem
// ser revisadas aqui mesmo (US03.03); a correção fica só na sessão do navegador.
export default function RecentTransactionsCard({
  data,
  categories,
  categoryFilter,
  onClearFilter,
}: {
  data: TransactionsData;
  // Categorias disponíveis para a revisão manual.
  categories: string[];
  categoryFilter: string | null;
  onClearFilter: () => void;
}) {
  const [reviewed, setReviewed] = useState<Record<string, string>>({});
  const [reviewing, setReviewing] = useState<string | null>(null);
  const [lastReviewed, setLastReviewed] = useState<TransactionItem | null>(null);

  const items = data.items.map((item) =>
    reviewed[item.id]
      ? { ...item, category: reviewed[item.id], lowConfidence: false }
      : item,
  );
  const pending = items.filter((item) => item.lowConfidence);
  const visible = categoryFilter
    ? items.filter((item) => item.category === categoryFilter)
    : items;

  const subtitle = `${data.totalInMonth} ${data.totalInMonth === 1 ? "transação" : "transações"} em ${data.monthLabel} · ${
    data.pendingClassification
      ? `${data.pendingClassification} aguardando classificação automática`
      : pending.length === 0
        ? "nenhuma aguardando revisão"
        : `${pending.length} aguardando revisão de categoria`
  }`;

  return (
    <Card id={TRANSACTIONS_ANCHOR} className={styles.transactionsCard}>
      <CardHeader
        title="Últimas transações"
        subtitle={subtitle}
        action={{ label: "Ver todas", href: routes.transacoes }}
      />

      {pending.length > 0 && (
        <div className={`${styles.callout} ${styles["callout-warning"]}`}>
          <Icon name="sparkles" size={16} className={styles.calloutIcon} />
          <p className="t-small">
            {pending.length === 1
              ? `1 classificação automática com confiança baixa: “${pending[0].description}” foi classificada como ${pending[0].category}.`
              : `${pending.length} classificações automáticas com confiança baixa aguardam revisão.`}
          </p>
          {reviewing === null && (
            <Button size="sm" variant="secondary" onClick={() => setReviewing(pending[0].id)}>
              Revisar classificação
            </Button>
          )}
        </div>
      )}

      {pending.length === 0 && lastReviewed && (
        <div
          className={`${styles.callout} ${styles["callout-success"]}`}
          role="status"
        >
          <Icon name="check-circle" size={16} className={styles.calloutIcon} />
          <p className="t-small">
            “{lastReviewed.description}” agora está em {reviewed[lastReviewed.id]}.
            Correções ajudam o sistema a aprender.
          </p>
        </div>
      )}

      {categoryFilter && (
        <p className={`t-small ${styles.filterBar}`} role="status">
          Mostrando transações de <Badge tone="brand">{categoryFilter}</Badge>
          <button type="button" className={styles.linkButton} onClick={onClearFilter}>
            Limpar filtro
          </button>
        </p>
      )}

      {visible.length > 0 ? (
        <table className={styles.table}>
          <thead className="t-overline">
            <tr>
              <th scope="col" className={styles.colDate}>Data</th>
              <th scope="col">Descrição</th>
              <th scope="col" className={styles.colCategory}>Categoria</th>
              <th scope="col" className={styles.colAmount}>Valor</th>
            </tr>
          </thead>
          <tbody>
            {visible.map((item) => {
              const isIncome = item.amount > 0;
              return (
                <tr key={item.id}>
                  <td className={`t-small ${styles.colDate}`}>
                    {formatDateShort(item.date)}
                  </td>
                  <td>
                    <span className={styles.description}>
                      <span className="t-small-strong">{item.description}</span>
                      <span className={`t-caption ${styles.muted}`}>{item.source}</span>
                    </span>
                  </td>
                  <td className={styles.colCategory}>
                    {reviewing === item.id ? (
                      <ReviewForm
                        item={item}
                        categories={categories}
                        onCancel={() => setReviewing(null)}
                        onConfirm={(category) => {
                          setReviewed((current) => ({ ...current, [item.id]: category }));
                          setLastReviewed(item);
                          setReviewing(null);
                        }}
                      />
                    ) : (
                      <span className={styles.categoryCell}>
                        <Badge tone={item.category === INCOME ? "success" : "neutral"}>
                          {item.category}
                        </Badge>
                        {item.lowConfidence && <Badge tone="warning">Confiança baixa</Badge>}
                      </span>
                    )}
                  </td>
                  <td
                    className={`t-num-md ${styles.colAmount} ${isIncome ? styles.positive : ""}`}
                  >
                    {formatSignedCurrency(item.amount)}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      ) : (
        <p className={`t-small ${styles.emptyText}`}>
          Nenhuma transação recente nessa categoria.
        </p>
      )}
    </Card>
  );
}
