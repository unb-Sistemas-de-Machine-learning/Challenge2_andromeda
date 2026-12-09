import Badge from "@/components/ui/Badge";
import Card, { CardHeader, TextLink } from "@/components/ui/Card";
import DataNotice from "@/components/ui/DataNotice";
import Icon, { type IconName } from "@/components/ui/Icon";
import { IconTile } from "@/components/ui/primitives";
import { formatDateShort } from "@/lib/format";
import { demoRoutes } from "@/lib/routes";
import type { AlertItem, AlertLevel, Notice } from "@/mocks/dashboard/types";

import styles from "./dashboard.module.css";

// Níveis de alerta: sempre com texto, nunca só cor (Badge do Figma).
const LEVELS: Record<
  AlertLevel,
  { label: string; tone: "danger" | "warning" | "info"; icon: IconName }
> = {
  atencao: { label: "Atenção", tone: "danger", icon: "alert-triangle" },
  verificar: { label: "Verificar", tone: "warning", icon: "copy" },
  informativo: { label: "Informativo", tone: "info", icon: "activity" },
};

// Alerta financeiro: motivo em linguagem simples + método de detecção (EP06).
function AlertRow({ alert }: { alert: AlertItem }) {
  const level = LEVELS[alert.level];
  return (
    <li className={styles.alertItem}>
      <IconTile icon={level.icon} tone={level.tone} />
      <div className={styles.alertContent}>
        <div className={styles.alertTop}>
          <p className="t-small-strong">{alert.title}</p>
          <Badge tone={level.tone}>{level.label}</Badge>
        </div>
        <p className={`t-small ${styles.secondary}`}>{alert.description}</p>
        <p className={`t-caption ${styles.alertMeta}`}>
          <Icon name="sparkles" size={12} />
          <span>{alert.method}</span>
          <span aria-hidden="true">·</span>
          <span>{formatDateShort(alert.date)}</span>
        </p>
      </div>
    </li>
  );
}

// Alertas do período (Figma 14:389). Nunca usar o termo "fraude".
export default function AlertsCard({
  items,
  pendingCount,
  pendingAnalyses,
  href = demoRoutes.alertas,
}: {
  items: AlertItem[];
  pendingCount: number;
  pendingAnalyses?: Notice;
  href?: string;
}) {
  return (
    <Card className={styles.alertsCard}>
      <CardHeader
        title="Alertas"
        subtitle="Detectados no período selecionado"
        aside={
          pendingCount > 0 && (
            <Badge tone="danger">
              {pendingCount} {pendingCount === 1 ? "pendente" : "pendentes"}
            </Badge>
          )
        }
      />

      {items.length > 0 ? (
        <ul className={styles.alertList}>
          {items.map((alert) => (
            <AlertRow key={alert.id} alert={alert} />
          ))}
        </ul>
      ) : (
        <p className={`t-small ${styles.emptyText}`}>
          Nenhum alerta no período selecionado.
        </p>
      )}

      {pendingAnalyses && <DataNotice {...pendingAnalyses} />}

      <TextLink href={href}>
        Ver central de alertas ({pendingCount})
      </TextLink>
    </Card>
  );
}
