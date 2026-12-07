import type { Metadata } from "next";

import { LoginPreview, type LoginPreviewState } from "@/components/auth/AuthPreview";

export const metadata: Metadata = {
  title: "Entrar (prévia) · FinApp",
  robots: { index: false },
};

const states: LoginPreviewState[] = ["padrao", "erro", "bloqueado", "cadastrado"];

// Prévia visual do login. ?estado=erro|bloqueado|cadastrado mostra cada aviso.
export default async function LoginPreviewPage({
  searchParams,
}: {
  searchParams: Promise<{ estado?: string }>;
}) {
  const { estado } = await searchParams;
  const state = states.find((value) => value === estado) ?? "padrao";

  // key reinicia o estado local ao trocar de ?estado=.
  return <LoginPreview key={state} state={state} />;
}
