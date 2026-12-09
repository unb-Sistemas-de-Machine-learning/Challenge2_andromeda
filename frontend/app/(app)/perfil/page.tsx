import type { Metadata } from "next";

import ProfileView from "@/components/profile/ProfileView";
import ProfileRealView from "@/components/profile/ProfileRealView";

export const metadata: Metadata = {
  title: "Perfil financeiro · FinApp",
};

// Perfil Financeiro, visualização (Figma 76:209). Sem ?estado=, os dados reais
// da API (questionário de perfil e conta); com ?estado=demonstrativo, a persona
// fictícia do protótipo, com o selo "Dados demonstrativos".
export default async function PerfilPage({
  searchParams,
}: {
  searchParams: Promise<{ estado?: string; questionario?: string }>;
}) {
  const { estado, questionario } = await searchParams;
  return estado === undefined ? (
    <ProfileRealView openQuestionnaire={questionario === "aberto"} />
  ) : (
    <ProfileView />
  );
}
