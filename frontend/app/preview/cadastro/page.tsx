import type { Metadata } from "next";

import {
  RegisterPreview,
  type RegisterPreviewState,
} from "@/components/auth/AuthPreview";

export const metadata: Metadata = {
  title: "Criar conta (prévia) · FinApp",
  robots: { index: false },
};

const states: RegisterPreviewState[] = ["padrao", "validacao", "email-existente"];

// Prévia visual do cadastro. ?estado=validacao|email-existente mostra cada aviso.
export default async function RegisterPreviewPage({
  searchParams,
}: {
  searchParams: Promise<{ estado?: string }>;
}) {
  const { estado } = await searchParams;
  const state = states.find((value) => value === estado) ?? "padrao";

  return <RegisterPreview key={state} state={state} />;
}
