import type { CSSProperties } from "react";

import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import Icon from "@/components/ui/Icon";
import {
  LEVEL_META,
  TYPE_META,
  headlineText,
  resolutionLabel,
} from "@/lib/alerts";
import { formatCurrency, formatDate, formatSignedCurrency } from "@/lib/format";
import type { AlertEvidence, DuplicateCharge, FinancialAlert } from "@/mocks/alerts/types";

import styles from "./alerts.module.css";

// Altura da maior barra da série mensal (Figma: 72px).
const SERIES_MAX_HEIGHT = 72;

function Comparison({ evidence }: { evidence: Extract<AlertEvidence, { kind: "comparacao" }> }) {
  const max = Math.max(evidence.current.value, evidence.baseline.value);
  const rows = [
    { ...evidence.current, className: styles.barCurrent },
    { ...evidence.baseline, className: styles.barBaseline },
  ];
  return (
    <div className={styles.comparison}>
      {rows.map((row) => (
        <div key={row.label} className={styles.compareRow}>
          <span className={`t-small ${styles.compareLabel}`}>{row.label}</span>
          <span className={styles.compareTrack}>
            <span
              className={`${styles.bar} ${row.className}`}
              style={{ "--ratio": row.value / max } as CSSProperties}
              aria-hidden="true"
            />
            <span className="t-num-md">{formatCurrency(row.value)}</span>
          </span>
        </div>
      ))}
    </div>
  );
}

function ChargeCard({ charge, index }: { charge: DuplicateCharge; index: number }) {
  return (
    <div className={styles.charge}>
      <p className={`t-overline ${styles.muted}`}>Cobrança {index}</p>
      <p className="t-body-md">{charge.description}</p>
      <p className={`t-caption ${styles.secondary}`}>
        {formatDate(charge.date)} · {charge.time} · {charge.source}
      </p>
      <p className={`t-caption ${styles.muted}`}>
        Identificador: {charge.identifier ?? "não disponível no extrato"}
      </p>
      <p className="t-num-md">{formatSignedCurrency(charge.amount)}</p>
    </div>
  );
}

function Evidence({ evidence }: { evidence: AlertEvidence }) {
  switch (evidence.kind) {
    case "comparacao":
      return <Comparison evidence={evidence} />;
    case "caracteristicas":
      return (
        <>
          <p className="t-label">{evidence.title}</p>
          <ul className={styles.characteristics}>
            {evidence.items.map((item) => (
              <li key={item} className="t-small">
                {item}
              </li>
            ))}
          </ul>
        </>
      );
    case "duplicidade":
      return (
        <div className={styles.sideBySide}>
          <ChargeCard charge={evidence.charges[0]} index={1} />
          <p className={styles.gap}>
            <span className="t-small-strong">{evidence.gap}</span>
            <span className={`t-caption ${styles.muted}`}>de diferença</span>
          </p>
          <ChargeCard charge={evidence.charges[1]} index={2} />
        </div>
      );
    case "serie": {
      const max = Math.max(...evidence.points.map((point) => point.value));
      return (
        <>
          <ul className={styles.series} aria-label="Gastos por mês">
            {evidence.points.map((point) => (
              <li key={point.label} className={styles.seriesItem}>
                <span className={`t-caption ${styles.muted}`}>{formatCurrency(point.value)}</span>
                <span
                  className={`${styles.seriesBar} ${point.highlight ? styles.seriesBarHighlight : ""}`}
                  style={{ height: Math.round((point.value / max) * SERIES_MAX_HEIGHT) }}
                  aria-hidden="true"
                />
                <span className={`t-caption ${styles.secondary}`}>{point.label}</span>
              </li>
            ))}
          </ul>
          <p className={`t-small ${styles.secondary}`}>{evidence.summary}</p>
        </>
      );
    }
  }
}

// Alert Detail Card (Figma 115:512): tipo, data, nível (cor + texto), valor,
// motivo, evidência e método. Pendentes trazem as ações; tratados, o selo de
// status. Nunca usar o termo "fraude" (RN04).
export default function AlertDetailCard({
  alert,
  onExpected,
  onResolve,
  onNotDuplicate,
}: {
  alert: FinancialAlert;
  onExpected: () => void;
  onResolve: () => void;
  onNotDuplicate: () => void;
}) {
  const type = TYPE_META[alert.type];
  const level = LEVEL_META[alert.level];
  const titleId = `alerta-${alert.id}`;
  const resolution = alert.resolution ? resolutionLabel(alert.resolution) : null;
  const duplicate = alert.type === "duplicidade";

  return (
    <article className={styles.alert} aria-labelledby={titleId}>
      <div className={styles.top}>
        <span className={`${styles.iconTile} ${styles[`iconTile-${level.tone}`]}`}>
          <Icon name={type.icon} size={20} />
        </span>
        <div className={styles.titleColumn}>
          <h2 id={titleId} className="t-h3">
            {type.title}
          </h2>
          <p className={`t-caption ${styles.muted}`}>
            {formatDate(alert.date)} · {alert.category} · {alert.subject}
          </p>
        </div>
        <div className={styles.right}>
          <p className="t-num-lg">{headlineText(alert.headline)}</p>
          <div className={styles.badges}>
            <Badge tone={level.tone}>{level.label}</Badge>
            {resolution && <Badge tone={resolution.tone}>{resolution.label}</Badge>}
          </div>
        </div>
      </div>

      <p className={`t-body ${styles.secondary}`}>{alert.description}</p>

      <div className={styles.evidence}>
        <Evidence evidence={alert.evidence} />
      </div>

      <p className={`t-caption ${styles.method}`}>
        <Icon name="sparkles" size={14} />
        <span>{alert.method}</span>
      </p>

      {!alert.resolution && (
        <div className={styles.actions}>
          {duplicate ? (
            <Button size="sm" onClick={onNotDuplicate}>
              Não é duplicada
            </Button>
          ) : (
            <Button size="sm" onClick={onExpected}>
              Foi esperado
            </Button>
          )}
          <Button size="sm" variant="primary" onClick={onResolve}>
            Marcar como resolvido
          </Button>
        </div>
      )}
    </article>
  );
}
