"use client";

import Icon from "@/components/ui/Icon";
import { SegmentedControl } from "@/components/ui/primitives";
import { monthLabel, rangeLabel } from "@/lib/dashboard";
import type { MonthKey, PeriodKey } from "@/mocks/dashboard/types";

import styles from "./dashboard.module.css";

const PERIOD_OPTIONS: { value: PeriodKey; label: string }[] = [
  { value: "mes", label: "Mês atual" },
  { value: "3m", label: "Últimos 3 meses" },
  { value: "6m", label: "Últimos 6 meses" },
  { value: "personalizado", label: "Personalizado" },
];

export interface CustomRange {
  from: MonthKey;
  to: MonthKey;
}

interface PeriodFilterProps {
  value: PeriodKey;
  onChange: (period: PeriodKey) => void;
  available: PeriodKey[];
  // Meses com dados, para o período personalizado.
  months: MonthKey[];
  custom: CustomRange;
  onCustomChange: (range: CustomRange) => void;
  window: MonthKey[];
  comparison: string;
}

function MonthSelect({
  label,
  value,
  months,
  onChange,
}: {
  label: string;
  value: MonthKey;
  months: MonthKey[];
  onChange: (month: MonthKey) => void;
}) {
  return (
    <label className={`t-small ${styles.customRange}`}>
      {label}
      <span className={styles.select}>
        <select
          value={value}
          onChange={(event) => onChange(event.target.value as MonthKey)}
        >
          {months.map((month) => (
            <option key={month} value={month}>
              {monthLabel(month)}
            </option>
          ))}
        </select>
        <Icon name="chevron-down" size={16} className={styles.selectIcon} />
      </span>
    </label>
  );
}

// Filtro de período (US04.01): o intervalo e a comparação ficam sempre visíveis.
export default function PeriodFilter({
  value,
  onChange,
  available,
  months,
  custom,
  onCustomChange,
  window,
  comparison,
}: PeriodFilterProps) {
  const options = PERIOD_OPTIONS.map((option) => ({
    ...option,
    disabled: !available.includes(option.value),
    hint: "Disponível quando houver histórico suficiente",
  }));

  return (
    <div className={styles.periodFilter}>
      <SegmentedControl
        label="Período"
        options={options}
        value={value}
        onChange={onChange}
      />

      {value === "personalizado" && (
        <div className={styles.customRange}>
          <MonthSelect
            label="De"
            value={custom.from}
            months={months}
            onChange={(from) => onCustomChange({ ...custom, from })}
          />
          <MonthSelect
            label="até"
            value={custom.to}
            months={months}
            onChange={(to) => onCustomChange({ ...custom, to })}
          />
        </div>
      )}

      <p className={`t-small ${styles.periodRange}`} aria-live="polite">
        <Icon name="calendar" size={16} />
        <strong className="t-small-strong">{rangeLabel(window)}</strong>
        <span className={styles.muted}>· {comparison}</span>
      </p>
    </div>
  );
}
