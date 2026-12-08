import type { Metadata } from "next";

import { RegisterScreen } from "@/components/auth/AuthScreens";
import { safeNextPath } from "@/lib/auth";

export const metadata: Metadata = {
  title: "Criar conta · FinApp",
};

// Cadastro real (Figma 92:334 e 93:395). Sem o campo Nome: a API não o recebe (C22).
export default async function RegisterPage({
  searchParams,
}: {
  searchParams: Promise<{ proximo?: string }>;
}) {
  const { proximo } = await searchParams;
  return <RegisterScreen next={safeNextPath(proximo)} />;
}
