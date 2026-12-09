import Badge from "@/components/ui/Badge";
import { TextLink } from "@/components/ui/Card";
import Icon from "@/components/ui/Icon";
import SourceTag from "@/components/ui/SourceTag";
import { monthLabel } from "@/lib/dashboard";
import { formatCurrency } from "@/lib/format";
import {
  GOAL_TYPE_LABELS,
  deadlineNote,
  limitPercent,
  monthLong,
  monthTitle,
  monthsBetween,
  progressPercent,
  projectCompletion,
  remaining,
  type GoalStatus,
} from "@/lib/goals";
import { demoRoutes } from "@/lib/routes";
import type { MonthKey } from "@/mocks/dashboard/types";
import type { AccumulationGoal, LimitGoal } from "@/mocks/goals/types";

import styles from "./goals.module.css";

export function EstimateBadge() {
  return <Badge tone="brand">Estimativa</Badge>;
}

function Bar({ percent, tone, label }: { percent: number; tone: "brand" | "danger"; label: string }) {
  const value = Math.max(0, Math.min(100, percent));
  return (
    <div
      className={styles.bar}
      role="progressbar"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={value}
    >
      <span className={`${styles.barFill} ${styles[`barFill-${tone}`]}`} style={{ width: `${value}%` }} />
    </div>
  );
}

function Top({
  icon,
  tone,
  typeLabel,
  name,
  principal,
  status,
  id,
}: {
  icon: "target" | "wallet";
  tone: "brand" | "danger";
  typeLabel: string;
  name: string;
  principal: boolean;
  status: GoalStatus;
  id: string;
}) {
  return (
    <div className={styles.top}>
      <span className={`${styles.iconTile} ${styles[`iconTile-${tone}`]}`}>
        <Icon name={icon} size={20} />
      </span>
      <div className={styles.titleColumn}>
        <p className={`t-overline ${styles.brand}`}>{typeLabel}</p>
        <div className={styles.nameLine}>
          <h2 id={id} className={styles.name}>
            {name}
          </h2>
          {principal && <Badge tone="brand">Principal</Badge>}
          <Badge tone={status.tone}>{status.label}</Badge>
        </div>
      </div>
      <SourceTag source="manual" />
    </div>
  );
}

// Objetivo de acumular (Figma 123:499): meta e prazo informados, aportes
// detectados e projeção estimada da data de conclusão.
export function AccumulationGoalCard({
  goal,
  status,
  canProject,
  referenceMonth,
  monthsRequired,
  monthsAvailable,
}: {
  goal: AccumulationGoal;
  status: GoalStatus;
  canProject: boolean;
  referenceMonth: MonthKey;
  monthsRequired: number;
  monthsAvailable: number;
}) {
  const titleId = `objetivo-${goal.id}`;
  const percent = progressPercent(goal);
  const monthsLeft = goal.deadline ? monthsBetween(referenceMonth, goal.deadline) : null;

  return (
    <article
      className={`${styles.goal} ${goal.principal ? styles.goalPrincipal : ""}`}
      aria-labelledby={titleId}
    >
      <Top
        id={titleId}
        icon="target"
        tone="brand"
        typeLabel={GOAL_TYPE_LABELS[goal.type]}
        name={goal.name}
        principal={goal.principal}
        status={status}
      />
      <p className={styles.amountLine}>
        <span className="t-kpi">{formatCurrency(goal.saved)}</span>
        <span className={`t-body ${styles.secondary}`}>
          de {formatCurrency(goal.target)}
          {goal.deadline ? ` · até ${monthLabel(goal.deadline)}` : ""}
        </span>
      </p>
      <Bar percent={percent} tone="brand" label={`${goal.name}: ${percent}% concluído`} />
      <p className={`t-small ${styles.progressLabels}`}>
        <span className={`t-small-strong ${styles.brand}`}>
          {percent}% concluído · faltam {formatCurrency(remaining(goal))}
        </span>
        {monthsLeft !== null && (
          <span className={styles.secondary}>
            {monthsLeft} {monthsLeft === 1 ? "mês" : "meses"} até o prazo
          </span>
        )}
      </p>

      <div className={styles.details}>
        <section className={styles.contributions} aria-label="Aportes recentes">
          <div className={styles.detailHeader}>
            <p className={`t-overline ${styles.muted}`}>Aportes recentes</p>
            <SourceTag source="detected" />
          </div>
          <ul className={styles.contributionList}>
            {goal.contributions.map((item) => (
              <li key={item.month}>
                <span className={`t-small ${styles.secondary}`}>{monthTitle(item.month)}</span>
                <span className="t-num-md">{formatCurrency(item.value)}</span>
              </li>
            ))}
          </ul>
          <p className={`t-caption ${styles.muted}`}>
            Progresso calculado pelos aportes encontrados nos extratos.
          </p>
        </section>

        <section className={styles.projection} aria-label="Projeção da data de conclusão">
          <div className={styles.detailHeader}>
            <p className={`t-overline ${styles.muted}`}>Projeção da data de conclusão</p>
            <EstimateBadge />
          </div>
          {canProject ? (
            <>
              <ul className={styles.scenarioList}>
                {goal.scenarios.map((scenario) => {
                  const projected = projectCompletion(goal, scenario.monthly, referenceMonth);
                  return (
                    <li key={scenario.label}>
                      <span className={`t-small ${styles.secondary}`}>
                        {scenario.showMonthly
                          ? `${scenario.label} (${formatCurrency(scenario.monthly)}/mês)`
                          : scenario.label}
                      </span>
                      <span
                        className={`t-small-strong ${scenario.alternative ? styles.brand : ""}`}
                      >
                        {projected
                          ? `${monthLabel(projected)}${
                              scenario.alternative ? "" : deadlineNote(projected, goal.deadline)
                            }`
                          : "—"}
                      </span>
                    </li>
                  );
                })}
              </ul>
              <TextLink href={`${demoRoutes.economia}#simulacao`}>Ver simulação em Economia</TextLink>
            </>
          ) : (
            <p className={`t-small ${styles.secondary}`}>
              Projeção indisponível: são necessários {monthsRequired} meses de extratos (
              {monthsAvailable} de {monthsRequired} importados).
            </p>
          )}
        </section>
      </div>
    </article>
  );
}

// Objetivo de limite mensal (Figma 123:568): limite informado, gasto detectado.
export function LimitGoalCard({
  goal,
  status,
  referenceMonth,
  monthsRequired,
}: {
  goal: LimitGoal;
  status: GoalStatus;
  referenceMonth: MonthKey;
  monthsRequired: number;
}) {
  const titleId = `objetivo-${goal.id}`;
  const percent = limitPercent(goal);
  const over = goal.spent > goal.limit;
  const difference = Math.abs(goal.spent - goal.limit);

  return (
    <article className={styles.goal} aria-labelledby={titleId}>
      <Top
        id={titleId}
        icon="wallet"
        tone={over ? "danger" : "brand"}
        typeLabel={GOAL_TYPE_LABELS[goal.type]}
        name={goal.name}
        principal={goal.principal}
        status={status}
      />
      <p className={styles.amountLine}>
        <span className={`t-kpi ${over ? styles.danger : ""}`}>{formatCurrency(goal.spent)}</span>
        <span className={`t-body ${styles.secondary}`}>
          de {formatCurrency(goal.limit)} em {monthLong(referenceMonth)} · limite mensal contínuo
        </span>
      </p>
      <Bar
        percent={percent}
        tone={over ? "danger" : "brand"}
        label={`${goal.name}: ${percent}% do limite`}
      />
      <p className={`t-small ${styles.progressLabels}`}>
        <span className={`t-small-strong ${over ? styles.danger : styles.brand}`}>
          {percent}% do limite · {formatCurrency(difference)} {over ? "acima" : "disponíveis"}
        </span>
        <span className={styles.secondary}>
          {goal.average
            ? `Média ${goal.average.period}: ${formatCurrency(goal.average.value)} (${
                goal.average.value <= goal.limit ? "dentro do limite" : "acima do limite"
              })`
            : `Média mensal disponível com ${monthsRequired} meses de extratos`}
        </span>
      </p>
      {goal.opportunity && (
        <div className={styles.nextStep}>
          <Icon name="sparkles" size={16} />
          <p className={`t-small ${styles.secondary}`}>{goal.opportunity.text}</p>
          <TextLink href={goal.opportunity.href}>Ver oportunidade</TextLink>
        </div>
      )}
    </article>
  );
}
