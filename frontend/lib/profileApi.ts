// Perfil Financeiro com dados reais. A API guarda só o resultado do
// questionário de perfil (GET /profiles/me e /profiles/assessments); rendas,
// despesas, dívidas, objetivos e preferências ainda não têm endpoint.

import {
  getCurrentProfile,
  listImports,
  listProfileAssessments,
  type CurrentProfile,
  type ProfileAssessment,
  type ProfileResult,
} from "@/lib/api";
import { isUnauthorizedError } from "@/lib/auth";
import { latestImportDate } from "@/lib/importsApi";

// Mínimo de respostas válidas para classificar (classificar_respostas, backend).
export const MIN_VALID_ANSWERS = 10;

export interface ImportsSummary {
  count: number;
  lastDate: string | null; // aaaa-mm-dd
}

export interface RealProfileData {
  // null: o usuário ainda não respondeu ao questionário (404 em /profiles/me).
  profile: CurrentProfile | null;
  // null: não foi possível consultar o histórico (o restante continua).
  assessments: ProfileAssessment[] | null;
  // null: não foi possível consultar as importações (o restante continua).
  imports: ImportsSummary | null;
}

// Falha de uma seção secundária vira null; sessão expirada vale para a página toda.
function orNull<T>(request: Promise<T>): Promise<T | null> {
  return request.catch((error: unknown) => {
    if (isUnauthorizedError(error)) throw error;
    return null;
  });
}

export async function fetchRealProfile(): Promise<RealProfileData> {
  const [profile, assessments, imports] = await Promise.all([
    getCurrentProfile(),
    orNull(listProfileAssessments()),
    orNull(
      listImports().then((items) => ({ count: items.length, lastDate: latestImportDate(items) })),
    ),
  ]);
  return { profile, assessments, imports };
}

export interface ProfileScore {
  name: string;
  points: number;
  // Ausente quando o resultado é "insuficiente" (a API não calcula percentuais).
  percent?: number;
}

// Perfis do maior para o menor (percentual ou, sem ele, pontuação).
export function rankScores(result: ProfileResult): ProfileScore[] {
  return Object.entries(result.pontuacao)
    .map(([name, points]) => ({ name, points, percent: result.percentuais[name] }))
    .sort((a, b) => (b.percent ?? b.points) - (a.percent ?? a.points) || b.points - a.points);
}

// Título do resultado, nos termos do questionário.
export function resultHeadline(result: ProfileResult): { overline: string; title: string } {
  if (result.status === "insuficiente") {
    return { overline: "Resultado", title: "Respostas insuficientes" };
  }
  if (result.status === "misto") {
    return {
      overline: "Perfil misto",
      title: [result.principal, result.secundario].filter(Boolean).join(" e "),
    };
  }
  return { overline: "Perfil predominante", title: result.principal ?? "" };
}

export const STATUS_BADGES: Record<
  ProfileResult["status"],
  { label: string; tone: "success" | "info" | "warning" }
> = {
  classificado: { label: "Classificado", tone: "success" },
  misto: { label: "Misto", tone: "info" },
  insuficiente: { label: "Insuficiente", tone: "warning" },
};

// "08/12/2026 às 14:30"
export function formatDateTime(iso: string) {
  const date = new Date(iso);
  const day = date.toLocaleDateString("pt-BR");
  const time = date.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
  return `${day} às ${time}`;
}
