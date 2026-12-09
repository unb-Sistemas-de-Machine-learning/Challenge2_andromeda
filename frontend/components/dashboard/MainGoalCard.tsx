import Card, { CardHeader } from "@/components/ui/Card";
import Icon from "@/components/ui/Icon";
import { IconTile, ProgressBar } from "@/components/ui/primitives";
import { formatCurrency } from "@/lib/format";
import { demoRoutes } from "@/lib/routes";
import type { GoalData } from "@/mocks/dashboard/types";

import styles from "./dashboard.module.css";

// Objetivo principal (Figma 15:436): progresso, aportes e projeção do ritmo.
export default function MainGoalCard({ goal }: { goal: GoalData }) {
  const progress = goal.target > 0 ? (goal.saved / goal.target) * 100 : 0;

  return (
    <Card>
      <CardHeader
        title="Objetivo principal"
        subtitle={goal.category}
        action={{ label: "Ver objetivos", href: demoRoutes.objetivos }}
      />

      <div className={styles.goal}>
        <IconTile icon="target" tone="brand" size={40} />
        <div className={styles.goalText}>
          <p className="t-body-md">{goal.name}</p>
          <p className={`t-caption ${styles.muted}`}>
            Meta: {formatCurrency(goal.target)} até {goal.deadlineLabel}
          </p>
        </div>
      </div>

      <p className={styles.totalValue}>
        <span className="t-num-lg">{formatCurrency(goal.saved)}</span>
        <span className={`t-small ${styles.secondary}`}>
          de {formatCurrency(goal.target)}
        </span>
      </p>

      <ProgressBar
        value={progress}
        height={10}
        label={`${goal.name}: ${Math.round(progress)}% da meta`}
      />

      <p className={`t-caption ${styles.progressMeta}`}>
        <span className={`t-label ${styles.brandText}`}>{goal.progressLabel}</span>
        <span className={styles.muted}>{goal.remainingLabel}</span>
      </p>

      {goal.contributions.length > 0 && (
        <div className={styles.contributions}>
          <h3 className={`t-overline ${styles.muted}`}>Aportes recentes</h3>
          <dl>
            {goal.contributions.map((item) => (
              <div key={item.label}>
                <dt className="t-small">{item.label}</dt>
                <dd className="t-num-md">{formatCurrency(item.value)}</dd>
              </div>
            ))}
          </dl>
        </div>
      )}

      <p className={`t-small ${styles.status} ${styles[`status-${goal.status.tone}`]}`}>
        <Icon name={goal.status.icon} size={16} className={styles.statusIcon} />
        <span>{goal.status.message}</span>
      </p>
    </Card>
  );
}
