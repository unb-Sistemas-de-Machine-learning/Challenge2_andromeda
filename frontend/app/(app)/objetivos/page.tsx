import type { Metadata } from "next";

import GoalsView from "@/components/goals/GoalsView";
import { getGoalsMock, parseGoalsState } from "@/mocks/goals";

export const metadata: Metadata = {
  title: "Objetivos · FinApp",
};

// Objetivos (T15, Figma 123:343). O estado mockado vem de
// ?estado=acompanhamento|sem-objetivos|insuficiente|carregando|erro
// (padrão: acompanhamento).
export default async function ObjetivosPage({
  searchParams,
}: {
  searchParams: Promise<{ estado?: string }>;
}) {
  const { estado } = await searchParams;
  const state = parseGoalsState(estado);

  return <GoalsView key={state} data={getGoalsMock(state)} initialState={state} />;
}
