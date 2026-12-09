"use client";

import { useState, type CSSProperties } from "react";

import Card, { CardHeader } from "@/components/ui/Card";
import DataNotice from "@/components/ui/DataNotice";
import Icon from "@/components/ui/Icon";
import {
  categoryInsight,
  monthAbbr,
  monthLabel,
  niceScale,
} from "@/lib/dashboard";
import { formatCompactCurrency, formatCurrency } from "@/lib/format";
import type {
  EvolutionChart,
  EvolutionNotice,
  MonthlyTotals,
} from "@/mocks/dashboard/types";

import styles from "./dashboard.module.css";

const ALL = "todas";

// Posição horizontal de um ponto: o gráfico tem um recuo lateral (--plot-inset).
function xPosition(fraction: number) {
  return `calc(var(--plot-inset) + (100% - 2 * var(--plot-inset)) * ${fraction})`;
}

function LineChart({
  chart,
  monthlyTotals,
}: {
  chart: EvolutionChart;
  monthlyTotals: MonthlyTotals[];
}) {
  const [category, setCategory] = useState(ALL);
  const [active, setActive] = useState<number | null>(null);

  const totals = new Map(monthlyTotals.map((item) => [item.month, item]));
  const showAll = category === ALL;
  const expenses = showAll
    ? chart.months.map((month) => totals.get(month)?.expenses ?? 0)
    : chart.expensesByCategory[category];
  const income = showAll
    ? chart.months.map((month) => totals.get(month)?.income ?? 0)
    : null;

  const scale = niceScale(Math.max(...expenses, ...(income ?? [])));
  const last = chart.months.length - 1;
  const current = active ?? last;
  const seriesLabel = showAll ? "despesas" : category;

  const fraction = (index: number) => (last === 0 ? 0.5 : index / last);
  // Coordenadas do SVG em 0–100; o SVG estica sem distorcer o traço.
  const point = (value: number, index: number) =>
    `${fraction(index) * 100},${100 - (value / scale.top) * 100}`;
  const line = (values: number[]) =>
    values.map((value, index) => point(value, index)).join(" ");
  const area = `0,100 ${line(expenses)} 100,100`;

  const tooltipStyle: CSSProperties = {
    left: xPosition(fraction(current)),
    top: `${100 - (expenses[current] / scale.top) * 100}%`,
    transform:
      current === last
        ? "translate(calc(-100% - 14px), calc(-100% - 12px))"
        : current === 0
          ? "translate(14px, calc(-100% - 12px))"
          : "translate(-50%, calc(-100% - 14px))",
  };

  return (
    <>
      <CardHeader
        title="Evolução do consumo"
        subtitle={
          showAll
            ? chart.subtitle
            : `Despesas em ${category} · últimos ${chart.months.length} meses`
        }
        aside={
          // Sem categorias classificadas, o gráfico mostra só o total.
          chart.categories.length > 0 && (
            <span className={styles.select}>
              <label htmlFor="evolucao-categoria" className="sr-only">
                Categoria do gráfico
              </label>
              <select
                id="evolucao-categoria"
                value={category}
                onChange={(event) => {
                  setCategory(event.target.value);
                  setActive(null);
                }}
              >
                <option value={ALL}>Todas as categorias</option>
                {chart.categories.map((name) => (
                  <option key={name} value={name}>
                    {name}
                  </option>
                ))}
              </select>
              <Icon name="chevron-down" size={16} className={styles.selectIcon} />
            </span>
          )
        }
      />

      <div className={`t-caption ${styles.legend}`}>
        <span className={styles.legendItem}>
          <span
            className={styles.swatch}
            style={{ background: "var(--color-chart-expense)" }}
          />
          {showAll ? "Despesas" : category}
        </span>
        {income && (
          <span className={styles.legendItem}>
            <span
              className={styles.swatch}
              style={{ background: "var(--color-chart-income)" }}
            />
            Receitas
          </span>
        )}
      </div>

      <div className={styles.chart}>
        <div className={`t-caption ${styles.yAxis}`} aria-hidden="true">
          {scale.ticks.map((tick) => (
            <span key={tick}>{formatCompactCurrency(tick)}</span>
          ))}
        </div>

        <div className={styles.plotArea}>
          <div className={styles.plot} onMouseLeave={() => setActive(null)}>
            {scale.ticks.map((tick) => (
              <span
                key={tick}
                className={styles.gridline}
                style={{
                  top: `calc(${100 - (tick / scale.top) * 100}% - ${tick === 0 ? 1 : 0}px)`,
                }}
              />
            ))}

            <svg
              className={styles.lines}
              viewBox="0 0 100 100"
              preserveAspectRatio="none"
              aria-hidden="true"
            >
              <polygon
                points={area}
                fill="var(--color-chart-expense)"
                fillOpacity={0.1}
              />
              {income && (
                <polyline
                  points={line(income)}
                  fill="none"
                  stroke="var(--color-chart-income)"
                  strokeWidth={2}
                  strokeDasharray="6 4"
                  vectorEffect="non-scaling-stroke"
                />
              )}
              <polyline
                points={line(expenses)}
                fill="none"
                stroke="var(--color-chart-expense)"
                strokeWidth={2}
                strokeLinejoin="round"
                vectorEffect="non-scaling-stroke"
              />
            </svg>

            {expenses.map((value, index) => (
              <button
                key={chart.months[index]}
                type="button"
                className={[
                  styles.point,
                  index === last ? styles.pointCurrent : "",
                  index === active ? styles.pointActive : "",
                ].join(" ")}
                style={{
                  left: xPosition(fraction(index)),
                  top: `${100 - (value / scale.top) * 100}%`,
                }}
                aria-label={`${monthLabel(chart.months[index])}: ${seriesLabel} ${formatCurrency(value)}${
                  income ? `, receitas ${formatCurrency(income[index])}` : ""
                }`}
                onMouseEnter={() => setActive(index)}
                onFocus={() => setActive(index)}
                onBlur={() => setActive(null)}
              />
            ))}

            <div className={`t-caption ${styles.tooltip}`} style={tooltipStyle} aria-hidden="true">
              <span>
                {monthAbbr(chart.months[current])} · {seriesLabel}
              </span>
              <strong>{formatCurrency(expenses[current])}</strong>
            </div>
          </div>

          <div className={`t-caption ${styles.xAxis}`} aria-hidden="true">
            {chart.months.map((month, index) => (
              <span
                key={month}
                className={`${styles.xLabel} ${index === last ? styles.xLabelCurrent : ""}`}
                style={{ left: xPosition(fraction(index)) }}
              >
                {monthAbbr(month)}
              </span>
            ))}
          </div>
        </div>
      </div>

      <table className="sr-only">
        <caption>Evolução mensal de {showAll ? "receitas e despesas" : category}</caption>
        <thead>
          <tr>
            <th scope="col">Mês</th>
            <th scope="col">{showAll ? "Despesas" : category}</th>
            {income && <th scope="col">Receitas</th>}
          </tr>
        </thead>
        <tbody>
          {chart.months.map((month, index) => (
            <tr key={month}>
              <th scope="row">{monthLabel(month)}</th>
              <td>{formatCurrency(expenses[index])}</td>
              {income && <td>{formatCurrency(income[index])}</td>}
            </tr>
          ))}
        </tbody>
      </table>

      <div className={styles.insight}>
        <Icon name="sparkles" size={16} />
        <p className="t-small">
          {showAll
            ? chart.insight
            : categoryInsight(category, expenses, chart.months[last])}
        </p>
      </div>
    </>
  );
}

// Evolução do consumo (Figma 14:327). Com menos de 2 meses, mostra o aviso
// de histórico insuficiente em vez de um gráfico vazio (RNF09).
export default function SpendingEvolutionCard({
  evolution,
  monthlyTotals,
}: {
  evolution: EvolutionChart | EvolutionNotice;
  monthlyTotals: MonthlyTotals[];
}) {
  return (
    <Card>
      {evolution.kind === "chart" ? (
        <LineChart chart={evolution} monthlyTotals={monthlyTotals} />
      ) : (
        <>
          <CardHeader title="Evolução do consumo" subtitle={evolution.subtitle} />
          <div className={styles.noticeArea}>
            <DataNotice {...evolution.notice} />
          </div>
        </>
      )}
    </Card>
  );
}
