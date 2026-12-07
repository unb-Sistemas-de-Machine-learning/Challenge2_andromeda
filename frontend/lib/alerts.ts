// Cálculos puros da Central de alertas (T13): status efetivo, filtros,
// ordenação, contagens e textos. Não dependem de React nem da origem dos dados.

import type { IconName } from "@/components/ui/Icon";
import { monthLabel, monthName } from "@/lib/dashboard";
import { formatCurrency, formatDateShort } from "@/lib/format";
import type { MonthKey } from "@/mocks/dashboard/types";
import type {
  AlertHeadline,
  AlertLevel,
  AlertResolution,
  AlertStatus,
  AlertType,
  FinancialAlert,
} from "@/mocks/alerts/types";

export const TYPE_META: Record<AlertType, { title: string; icon: IconName }> = {
  "gasto-acima": { title: "Gasto acima do habitual", icon: "alert-triangle" },
  "compra-incomum": { title: "Compra incomum", icon: "credit-card" },
  duplicidade: { title: "Possível cobrança duplicada", icon: "copy" },
  "mudanca-habito": { title: "Mudança de hábito", icon: "activity" },
};

// Nível sempre com cor e texto (Badge do Figma).
export const LEVEL_META: Record<
  AlertLevel,
  { label: string; tone: "danger" | "warning" | "info"; order: number }
> = {
  atencao: { label: "Atenção", tone: "danger", order: 0 },
  verificar: { label: "Verificar", tone: "warning", order: 1 },
  informativo: { label: "Informativo", tone: "info", order: 2 },
};

export const LEVELS: AlertLevel[] = ["atencao", "verificar", "informativo"];

export type StatusFilter = "pendentes" | "esperados" | "resolvidos" | "todos";
export type TypeFilter = AlertType | "todos";

export const STATUS_OF_FILTER: Record<Exclude<StatusFilter, "todos">, AlertStatus> = {
  pendentes: "pendente",
  esperados: "esperado",
  resolvidos: "resolvido",
};

export function typeOptions() {
  return [
    { value: "todos", label: "Todos os tipos" },
    ...(Object.keys(TYPE_META) as AlertType[]).map((type) => ({
      value: type,
      label: TYPE_META[type].title,
    })),
  ];
}

// Ações do usuário nesta sessão, por id do alerta.
export type Resolutions = Record<string, AlertResolution>;

export function withResolutions(alerts: FinancialAlert[], resolutions: Resolutions) {
  return alerts.map((alert) =>
    resolutions[alert.id] ? { ...alert, resolution: resolutions[alert.id] } : alert,
  );
}

export function statusOf(alert: FinancialAlert): AlertStatus {
  return alert.resolution?.status ?? "pendente";
}

export function pendingCount(alerts: FinancialAlert[]): number {
  return alerts.filter((alert) => statusOf(alert) === "pendente").length;
}

export function countsByLevel(alerts: FinancialAlert[]): Record<AlertLevel, number> {
  const pending = alerts.filter((alert) => statusOf(alert) === "pendente");
  return {
    atencao: pending.filter((alert) => alert.level === "atencao").length,
    verificar: pending.filter((alert) => alert.level === "verificar").length,
    informativo: pending.filter((alert) => alert.level === "informativo").length,
  };
}

function byLevelThenDate(a: FinancialAlert, b: FinancialAlert) {
  return LEVEL_META[a.level].order - LEVEL_META[b.level].order || b.date.localeCompare(a.date);
}

function byResolutionDate(a: FinancialAlert, b: FinancialAlert) {
  return (b.resolution?.date ?? "").localeCompare(a.resolution?.date ?? "");
}

// Pendentes por nível e data; tratados pela data em que foram tratados.
export function visibleAlerts(
  alerts: FinancialAlert[],
  status: StatusFilter,
  type: TypeFilter,
): FinancialAlert[] {
  const ofType = type === "todos" ? alerts : alerts.filter((alert) => alert.type === type);
  if (status === "todos") {
    const pending = ofType.filter((alert) => statusOf(alert) === "pendente").sort(byLevelThenDate);
    const handled = ofType.filter((alert) => statusOf(alert) !== "pendente").sort(byResolutionDate);
    return [...pending, ...handled];
  }
  const wanted = STATUS_OF_FILTER[status];
  const list = ofType.filter((alert) => statusOf(alert) === wanted);
  return list.sort(status === "pendentes" ? byLevelThenDate : byResolutionDate);
}

export function orderNote(status: StatusFilter): string {
  switch (status) {
    case "pendentes":
      return "Ordenados por nível (Atenção › Verificar › Informativo) e data.";
    case "esperados":
      return "Alertas tratados não contam como pendentes. Ordenados pela data em que foram marcados.";
    case "resolvidos":
      return "Alertas tratados não contam como pendentes. Ordenados pela data em que foram resolvidos.";
    case "todos":
      return "Pendentes primeiro, por nível e data; depois os alertas tratados.";
  }
}

// "Detectados em nov/2026" para pendentes e esperados; para resolvidos e todos,
// o intervalo de todo o histórico ("Out–nov/2026").
export function periodLabel(
  alerts: FinancialAlert[],
  status: StatusFilter,
  referenceMonth: MonthKey,
): string {
  if (status === "pendentes" || status === "esperados" || alerts.length === 0) {
    return `Detectados em ${monthLabel(referenceMonth)}`;
  }
  const months = alerts.map((alert) => alert.date.slice(0, 7) as MonthKey).sort();
  const first = months[0];
  const last = months[months.length - 1];
  const text = first === last ? monthLabel(last) : `${monthName(first).slice(0, 3)}–${monthLabel(last)}`;
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export function headlineText(headline: AlertHeadline): string {
  switch (headline.kind) {
    case "currency":
      return formatCurrency(headline.amount);
    case "repeated":
      return `${headline.count} × ${formatCurrency(headline.amount)}`;
    case "percent":
      return `${headline.value > 0 ? "+" : ""}${headline.value}%`;
  }
}

// Selo do alerta tratado: "Resolvido em 13/10", "Não é duplicada · 31/10".
export function resolutionLabel(resolution: AlertResolution): {
  label: string;
  tone: "success" | "neutral";
} {
  const date = formatDateShort(resolution.date);
  if (resolution.reason === "nao-duplicada") {
    return { label: `Não é duplicada · ${date}`, tone: "neutral" };
  }
  if (resolution.status === "esperado") return { label: `Esperado · ${date}`, tone: "neutral" };
  return { label: `Resolvido em ${date}`, tone: "success" };
}

// Nome curto usado nos toasts: "Gasto acima do habitual · Restaurante Villa".
export function alertName(alert: FinancialAlert): string {
  return `${TYPE_META[alert.type].title} · ${alert.subject}`;
}
