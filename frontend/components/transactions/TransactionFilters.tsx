"use client";

import { useState } from "react";

import Button from "@/components/ui/Button";
import Card from "@/components/ui/Card";
import Icon from "@/components/ui/Icon";
import { SelectField, TextField } from "@/components/ui/forms";
import { SegmentedControl } from "@/components/ui/primitives";
import { formatCurrency, parseCurrencyInput } from "@/lib/format";
import {
  activeFilterTags,
  categoryOptions,
  periodMonths,
  periodOptions,
  periodRangeLabel,
  type FilterKey,
} from "@/lib/transactions";
import type { MonthKey } from "@/mocks/dashboard/types";
import type {
  TransactionFilters as Filters,
  TransactionsPeriod,
  TypeFilter,
} from "@/mocks/transactions/types";

import styles from "./transactions.module.css";

const TYPE_OPTIONS: { value: TypeFilter; label: string }[] = [
  { value: "todos", label: "Todos" },
  { value: "receitas", label: "Receitas" },
  { value: "despesas", label: "Despesas" },
];

// Campo de valor (mínimo ou máximo). O filtro só é aplicado ao sair do campo
// ou ao pressionar Enter, depois de validar o formato R$ 1.234,56.
function AmountField({
  id,
  label,
  placeholder,
  value,
  validate,
  onCommit,
}: {
  id: string;
  label: string;
  placeholder: string;
  value: number | null;
  validate: (value: number) => string | undefined;
  onCommit: (value: number | null) => void;
}) {
  const [text, setText] = useState(value === null ? "" : formatCurrency(value));
  const [error, setError] = useState<string>();

  function commit() {
    if (text.trim() === "") {
      setError(undefined);
      onCommit(null);
      return;
    }
    const parsed = parseCurrencyInput(text);
    const message = Number.isNaN(parsed)
      ? "Use o formato R$ 1.234,56."
      : parsed < 0
        ? "Informe um valor positivo."
        : validate(parsed);
    setError(message);
    if (message) return;
    setText(formatCurrency(parsed));
    onCommit(parsed);
  }

  return (
    <TextField
      id={id}
      label={label}
      placeholder={placeholder}
      inputMode="decimal"
      autoComplete="off"
      value={text}
      error={error}
      className={styles.amountField}
      onChange={(event) => setText(event.target.value)}
      onBlur={commit}
      onKeyDown={(event) => {
        if (event.key === "Enter") {
          event.preventDefault();
          commit();
        }
      }}
    />
  );
}

const CATEGORY_UNAVAILABLE = [{ value: "", label: "Aguardando classificação" }];

// Card / Filtros (Figma 104:434): período, categoria, tipo e faixa de valor,
// combináveis (US05.02). Cada filtro ativo vira uma Filter Tag removível.
export default function TransactionFilters({
  filters,
  currentMonth,
  note,
  resetKey,
  disabled = false,
  categoryUnavailable = false,
  onChange,
  onRemove,
  onClear,
}: {
  filters: Filters;
  currentMonth: MonthKey;
  // Complemento da linha do período ("filtros podem ser combinados").
  note: string;
  // Muda a cada "Limpar filtros" para descartar valores digitados e não aplicados.
  resetKey: number;
  disabled?: boolean;
  // Dados reais sem categoria (Gold vazia e catálogo indisponível): o filtro
  // aparece, mas desativado.
  categoryUnavailable?: boolean;
  onChange: (filters: Filters) => void;
  onRemove: (key: FilterKey) => void;
  onClear: () => void;
}) {
  const tags = activeFilterTags(filters, currentMonth);
  const months = periodMonths(filters.period, currentMonth);

  return (
    <Card className={styles.filtersCard} labelledBy="filtros-titulo">
      <h2 id="filtros-titulo" className="sr-only">
        Filtros
      </h2>
      <div className={styles.filtersRow}>
        <SelectField
          id="filtro-periodo"
          label="Período"
          className={styles.selectFilter}
          options={periodOptions(currentMonth)}
          value={filters.period}
          disabled={disabled}
          onChange={(event) =>
            onChange({ ...filters, period: event.target.value as TransactionsPeriod })
          }
        />
        <SelectField
          id="filtro-categoria"
          label="Categoria"
          className={styles.selectFilter}
          options={categoryUnavailable ? CATEGORY_UNAVAILABLE : categoryOptions()}
          value={categoryUnavailable ? "" : (filters.category ?? "")}
          disabled={disabled || categoryUnavailable}
          title={categoryUnavailable ? "Disponível quando a classificação automática estiver ativa" : undefined}
          onChange={(event) => onChange({ ...filters, category: event.target.value || null })}
        />
        <div className={styles.typeFilter}>
          <span className={`t-label ${styles.typeLabel}`}>
            Tipo
          </span>
          <SegmentedControl
            label="Tipo"
            options={TYPE_OPTIONS.map((option) => ({ ...option, disabled }))}
            value={filters.type}
            onChange={(type) => onChange({ ...filters, type })}
          />
        </div>
        <AmountField
          key={`min-${resetKey}-${filters.min}`}
          id="filtro-minimo"
          label="Valor mínimo"
          placeholder="R$ 0,00"
          value={filters.min}
          validate={(value) =>
            filters.max !== null && value > filters.max
              ? "Deve ser menor que o valor máximo."
              : undefined
          }
          onCommit={(min) => min !== filters.min && onChange({ ...filters, min })}
        />
        <AmountField
          key={`max-${resetKey}-${filters.max}`}
          id="filtro-maximo"
          label="Valor máximo"
          placeholder="Sem limite"
          value={filters.max}
          validate={(value) =>
            filters.min !== null && value < filters.min
              ? "Deve ser maior que o valor mínimo."
              : undefined
          }
          onCommit={(max) => max !== filters.max && onChange({ ...filters, max })}
        />
        <Button variant="ghost" className={styles.clearButton} onClick={onClear} disabled={disabled}>
          Limpar filtros
        </Button>
      </div>

      {tags.length > 0 && (
        <div className={styles.activeFilters}>
          <span className={`t-caption ${styles.muted}`}>Filtros ativos:</span>
          <ul className={styles.tags}>
            {tags.map((tag) => (
              <li key={tag.key}>
                {tag.removable ? (
                  <button
                    type="button"
                    className={`t-label ${styles.filterTag}`}
                    onClick={() => onRemove(tag.key)}
                    aria-label={`Remover filtro ${tag.label}`}
                  >
                    {tag.label}
                    <Icon name="x" size={12} />
                  </button>
                ) : (
                  <span className={`t-label ${styles.filterTag}`}>{tag.label}</span>
                )}
              </li>
            ))}
          </ul>
        </div>
      )}

      <p className={`t-small ${styles.selectedPeriod}`}>
        <Icon name="calendar" size={16} />
        <span className="t-small-strong">{periodRangeLabel(months)}</span>
        <span className={styles.muted}>· {note}</span>
      </p>
    </Card>
  );
}
