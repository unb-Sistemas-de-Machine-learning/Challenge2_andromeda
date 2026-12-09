import { formatCurrency } from "@/lib/format";
import type {
  AlertEvidence,
  AlertLevel,
  AlertResolution,
  AlertType,
  FinancialAlert,
} from "@/mocks/alerts/types";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type ApiAlertStatus = "pending" | "expected" | "resolved";

export interface AlertApiRecord {
  alert_id: string;
  type: string;
  level: string;
  occurred_at: string;
  title: string;
  description: string;
  evidence: Record<string, unknown>;
  transaction_ids: string[];
  method: string;
  status: ApiAlertStatus;
  status_updated_at: string | null;
}

export interface AlertDetectionResult {
  transactions_analyzed: number;
  alerts_created: number;
  insufficient_history: boolean;
}

function readString(value: unknown): string | null {
  return typeof value === "string" && value.trim()
    ? value.trim()
    : null;
}

function readNumber(value: unknown): number | null {
  if (typeof value === "number" && Number.isFinite(value)) return value;

  if (typeof value === "string" && value.trim()) {
    const parsed = Number(value);
    return Number.isFinite(parsed) ? parsed : null;
  }

  return null;
}

async function request<T>(
  path: string,
  init: RequestInit = {},
): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    credentials: "include",
    cache: "no-store",
    ...init,
  });

  if (response.status === 204) return undefined as T;

  const data = await response.json().catch(() => null);

  if (!response.ok) {
    const detail = data?.detail;
    const message = Array.isArray(detail)
      ? detail.map((item) => item.msg).join(", ")
      : detail ?? `Erro na API: ${response.status}`;

    throw new Error(message);
  }

  return data as T;
}

function mapStatus(
  status: ApiAlertStatus,
  date: string,
): AlertResolution | undefined {
  if (status === "pending") return undefined;

  return {
    status: status === "expected" ? "esperado" : "resolvido",
    date: date.slice(0, 10),
  };
}

function mapAlert(row: AlertApiRecord): FinancialAlert {
  const evidenceData = row.evidence ?? {};
  const merchant =
    readString(evidenceData.merchant) ?? row.title;

  const rawAmount = readNumber(evidenceData.amount);
  const amount = rawAmount === null ? null : Math.abs(rawAmount);

  let type: AlertType;
  let headline: FinancialAlert["headline"];
  let evidence: AlertEvidence;

  const account = readString(evidenceData.account_key);

  if (row.type === "duplicidade") {
    type = "duplicidade";

    if (amount === null) {
      throw new Error("Alerta de duplicidade sem valor na evidência.");
    }

    const occurrences = readNumber(evidenceData.occurrences) ?? 2;

    headline = {
      kind: "repeated",
      count: occurrences,
      amount,
    };

    evidence = {
      kind: "caracteristicas",
      title: "Critérios da possível duplicidade",
      items: [
        `Estabelecimento: ${merchant}`,
        `Valor: ${formatCurrency(amount)}`,
        `Ocorrências: ${occurrences}`,
        ...(account ? [`Conta: ${account}`] : []),
      ],
    };
  } else if (row.type === "compra-incomum") {
    type = "compra-incomum";

    if (amount === null) {
      throw new Error("Alerta de compra incomum sem valor na evidência.");
    }

    headline = {
      kind: "currency",
      amount,
    };

    const median = readNumber(evidenceData.historical_median);
    const historyCount = readNumber(evidenceData.history_count);

    evidence = {
      kind: "caracteristicas",
      title: "Comparação com o histórico",
      items: [
        `Estabelecimento: ${merchant}`,
        `Valor identificado: ${formatCurrency(amount)}`,
        ...(median !== null
          ? [`Mediana histórica: ${formatCurrency(median)}`]
          : []),
        ...(historyCount !== null
          ? [`Transações anteriores analisadas: ${historyCount}`]
          : []),
        ...(account ? [`Conta: ${account}`] : []),
      ],
    };
  } else {
    throw new Error(`Tipo de alerta ainda não suportado: ${row.type}`);
  }

  const allowedLevels: AlertLevel[] = [
    "atencao",
    "verificar",
    "informativo",
  ];

  if (!allowedLevels.includes(row.level as AlertLevel)) {
    throw new Error(`Nível de alerta inválido: ${row.level}`);
  }

  if (!row.alert_id || !row.occurred_at || !row.description) {
    throw new Error("A API retornou um alerta incompleto.");
  }

  const statusDate = row.status_updated_at ?? row.occurred_at;

  return {
    id: row.alert_id,
    type,
    level: row.level as AlertLevel,
    date: row.occurred_at.slice(0, 10),
    category: "Não informada",
    subject: merchant,
    headline,
    description: row.description,
    evidence,
    method: row.method || "Não informado",
    resolution: mapStatus(row.status, statusDate),
  };
}

export async function listAlerts(): Promise<FinancialAlert[]> {
  const records = await request<AlertApiRecord[]>("/alerts");
  return records.map(mapAlert);
}

export async function detectAlerts(): Promise<AlertDetectionResult> {
  return request<AlertDetectionResult>("/alerts/detect", {
    method: "POST",
  });
}

export async function updateAlertStatus(
  alertId: string,
  status: Exclude<ApiAlertStatus, "pending">,
): Promise<void> {
  const params = new URLSearchParams({ status });

  await request(
    `/alerts/${encodeURIComponent(alertId)}/status?${params.toString()}`,
    { method: "PATCH" },
  );
}
