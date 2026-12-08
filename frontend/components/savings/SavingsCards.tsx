"use client";

import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import Card, { CardHeader } from "@/components/ui/Card";
import Icon, { type IconName } from "@/components/ui/Icon";
import { Checkbox } from "@/components/ui/forms";
import { IconTile, SegmentedControl } from "@/components/ui/primitives";
import { formatCurrency } from "@/lib/format";
import {
  SCENARIOS,
  balanceLabel,
  goalEffect,
  impactOf,
  percentLabel,
  scenarioNote,
  shareOfIncome,
  simulate,
  type Scenario,
} from "@/lib/savings";
import type {
  AllocationItem,
  Feedback,
  RecommendationItem,
  SavingsDataset,
  SavingsOpportunity,
} from "@/mocks/savings/types";

import styles from "./savings.module.css";

// Selo de estimativa: separa valores estimados dos dados reais demonstrativos.
export function EstimateBadge() {
  return <Badge tone="brand">Estimativa</Badge>;
}

const KIND_LABELS: Record<SavingsOpportunity["kind"], string> = {
  "categoria-aumento": "Categoria com aumento",
  "despesa-recorrente": "Despesa recorrente",
};

// Opportunity Row (Figma 115:528): motivo, valor envolvido e impacto estimado.
export function OpportunityRow({
  item,
  rank,
  rate,
}: {
  item: SavingsOpportunity;
  rank: number;
  rate: number;
}) {
  return (
    <li className={styles.opportunity}>
      <span className={`t-label ${styles.rank}`} aria-label={`${rank}ª oportunidade`}>
        {rank}
      </span>
      <div className={styles.opportunityContent}>
        <p className={styles.opportunityTitle}>
          <span className="t-h3">{item.name}</span>
          <Badge>{KIND_LABELS[item.kind]}</Badge>
        </p>
        <p className={`t-small ${styles.secondary}`}>{item.reason}</p>
      </div>
      <div className={styles.figure}>
        <span className={`t-caption ${styles.muted}`}>Valor envolvido</span>
        <span className="t-num-md">{formatCurrency(item.monthlyAmount)}/mês</span>
      </div>
      <div className={styles.figure}>
        <span className={`t-caption ${styles.muted}`}>
          Economia estimada (−{percentLabel(rate)})
        </span>
        <span className={`t-num-md ${styles.brand}`}>
          {formatCurrency(impactOf(item, rate))}/mês
        </span>
      </div>
    </li>
  );
}

// Card / Simulação (US07.02): despesas escolhidas × cenário de redução, com o
// efeito no objetivo principal. Tudo calculado no navegador e rotulado como estimativa.
export function SimulationCard({
  data,
  selected,
  onToggle,
  scenario,
  onScenario,
}: {
  data: SavingsDataset;
  selected: string[];
  onToggle: (id: string) => void;
  scenario: Scenario;
  onScenario: (scenario: Scenario) => void;
}) {
  const result = simulate(data.opportunities, selected, scenario);
  return (
    <Card className={styles.simulation} labelledBy="simulacao">
      <CardHeader
        id="simulacao"
        title="Simulação de economia"
        subtitle="Escolha as despesas e o cenário de redução"
        aside={<EstimateBadge />}
      />
      <fieldset className={styles.fieldset}>
        <legend className={`t-overline ${styles.overline}`}>Despesas na simulação</legend>
        <div className={styles.checklist}>
          {data.opportunities.map((item) => (
            <Checkbox
              key={item.id}
              checked={selected.includes(item.id)}
              onChange={() => onToggle(item.id)}
            >
              {item.name} · {formatCurrency(item.monthlyAmount)}/mês
            </Checkbox>
          ))}
        </div>
      </fieldset>
      <div className={styles.fieldset}>
        <p className={`t-overline ${styles.overline}`} id="cenario-reducao">
          Cenário de redução
        </p>
        <SegmentedControl
          label="Cenário de redução"
          options={SCENARIOS.map((value) => ({
            value: String(value),
            label: `Reduzir ${percentLabel(value)}`,
          }))}
          value={String(scenario)}
          onChange={(value) => onScenario(Number(value) as Scenario)}
        />
      </div>
      <div className={styles.result} aria-live="polite">
        <div>
          <p className={`t-caption ${styles.secondary}`}>Economia estimada por mês</p>
          <p className={`t-kpi ${styles.brand}`}>≈ {formatCurrency(result.monthly)}</p>
        </div>
        <div>
          <p className={`t-caption ${styles.secondary}`}>Em 12 meses</p>
          <p className="t-num-lg">≈ {formatCurrency(result.annual)}</p>
        </div>
      </div>
      <p className={`t-caption ${styles.muted}`}>{scenarioNote(result, scenario)}</p>
      <div className={styles.goalEffect}>
        <IconTile icon="target" tone="brand" />
        <div className={styles.goalEffectText}>
          <p className="t-small-strong">Efeito no objetivo “{data.goal.name}”</p>
          <p className={`t-small ${styles.secondary}`}>
            {goalEffect(data.goal, result.monthly, data.averageBalance, data.referenceMonth)}
          </p>
        </div>
      </div>
    </Card>
  );
}

const ALLOCATION_DISCLAIMER = (income: number) =>
  `Orientação geral, não é consultoria financeira. Não indicamos produtos nem instituições. Baseado em: renda informada (${formatCurrency(
    income,
  )}), despesas dos extratos e objetivo principal.`;

// Card / Alocação (US07.04). Valores ilustrativos (C30); com saldo ≤ 0, explica
// por que não há sugestão.
export function AllocationCard({
  items,
  averageBalance,
  income,
}: {
  items: AllocationItem[] | null;
  averageBalance: number;
  income: number;
}) {
  return (
    <Card className={styles.allocation} labelledBy="alocacao">
      <CardHeader
        id="alocacao"
        title="Sugestão de alocação mensal"
        subtitle={
          items
            ? `A partir da disponibilidade média de ${formatCurrency(averageBalance)}/mês`
            : `Disponibilidade média: ${balanceLabel(averageBalance)}/mês`
        }
      />
      {items ? (
        <>
          <div className={styles.stackedBar} aria-hidden="true">
            {items.map((item) => (
              <span
                key={item.id}
                style={{ flexGrow: item.value, background: item.color }}
              />
            ))}
          </div>
          <ul className={styles.allocationList}>
            {items.map((item) => (
              <li key={item.id}>
                <span className={styles.dot} style={{ background: item.color }} aria-hidden="true" />
                <span className={styles.allocationText}>
                  <span className="t-small-strong">{item.label}</span>
                  <span className={`t-caption ${styles.muted}`}>{item.note}</span>
                </span>
                <span className={styles.allocationValue}>
                  <span className="t-num-md">{formatCurrency(item.value)}</span>
                  <span className={`t-caption ${styles.secondary}`}>
                    {shareOfIncome(item.value, income)}
                  </span>
                </span>
              </li>
            ))}
          </ul>
        </>
      ) : (
        <div className={styles.noAllocation} role="note">
          <Icon name="clock" size={16} />
          <div>
            <p className="t-small-strong">Sem sugestão de alocação neste momento</p>
            <p className={`t-small ${styles.secondary}`}>
              Nos últimos 3 meses, suas despesas superaram suas receitas em{" "}
              {formatCurrency(Math.abs(averageBalance))} por mês, em média. A divisão entre
              economia, reserva e investimentos aparece quando o saldo mensal voltar a ser
              positivo. As oportunidades acima podem ajudar.
            </p>
          </div>
        </div>
      )}
      <p className={`t-caption ${styles.disclaimerBox}`}>
        <Icon name="info" size={14} />
        <span>{ALLOCATION_DISCLAIMER(income)}</span>
      </p>
    </Card>
  );
}

const FEEDBACK_OPTIONS: { value: Feedback; label: string; icon: IconName }[] = [
  { value: "util", label: "Útil", icon: "thumbs-up" },
  { value: "nao-util", label: "Não útil", icon: "thumbs-down" },
  { value: "ja-faco", label: "Já faço", icon: "check-circle" },
];

const RECOMMENDATION_TYPES = {
  economia: { label: "Oportunidade de economia", icon: "lightbulb" },
  planejamento: { label: "Planejamento financeiro", icon: "target" },
} as const;

// Recommendation Card (Figma 11:297): base de dados, estimativa e feedback
// "útil / não útil / já faço" (US07.03).
export function RecommendationCard({
  item,
  feedback,
  onFeedback,
}: {
  item: RecommendationItem;
  feedback: Feedback | null;
  onFeedback: (feedback: Feedback) => void;
}) {
  const type = RECOMMENDATION_TYPES[item.type];
  const labelId = `feedback-${item.id}`;
  return (
    <article className={`${styles.recommendation} ${styles[`recommendation-${item.type}`]}`}>
      <div className={styles.recommendationHeader}>
        <IconTile icon={type.icon} tone="surface" size={28} />
        <p className={`t-overline ${styles.brand}`}>{type.label}</p>
        <EstimateBadge />
      </div>
      <h3 className="t-h3">{item.title}</h3>
      <p className={`t-small ${styles.secondary}`}>{item.description}</p>
      <p className={styles.impact}>
        <span className={`t-num-lg ${styles.brand}`}>{item.impact}</span>
        <span className={`t-small ${styles.secondary}`}>{item.impactNote}</span>
      </p>
      <p className={`t-caption ${styles.basis}`}>
        <Icon name="info" size={14} />
        <span>{item.basis}</span>
      </p>
      <div className={styles.feedback}>
        <p className={`t-caption ${styles.muted}`} id={labelId}>
          {feedback ? "Feedback registrado. Obrigado!" : "Esta recomendação foi útil?"}
        </p>
        <div className={styles.feedbackButtons} role="group" aria-labelledby={labelId}>
          {FEEDBACK_OPTIONS.map((option) => (
            <Button
              key={option.value}
              size="sm"
              icon={option.icon}
              aria-pressed={feedback === option.value}
              className={feedback === option.value ? styles.feedbackSelected : undefined}
              onClick={() => onFeedback(option.value)}
            >
              {option.label}
            </Button>
          ))}
        </div>
      </div>
    </article>
  );
}
