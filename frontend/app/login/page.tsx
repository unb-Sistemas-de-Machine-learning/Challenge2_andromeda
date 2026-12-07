import type { Metadata } from "next";

import { LoginScreen } from "@/components/auth/AuthScreens";
import { parseSessionNotice, safeNextPath } from "@/lib/auth";

export const metadata: Metadata = {
  title: "Entrar · FinApp",
};

// Login real (Figma 92:223 e 93:345).
// ?proximo= volta para a tela pedida; ?sessao=expirada|encerrada e ?cadastro=ok
// mostram o aviso correspondente.
export default async function LoginPage({
  searchParams,
}: {
  searchParams: Promise<{ proximo?: string; sessao?: string; cadastro?: string }>;
}) {
  const { proximo, sessao, cadastro } = await searchParams;
  const notice = parseSessionNotice(sessao);
  const registered = cadastro === "ok";

  // key reinicia o aviso quando o redirecionamento muda só a query.
  return (
    <LoginScreen
      key={`${sessao ?? ""}-${cadastro ?? ""}`}
      next={safeNextPath(proximo)}
      notice={notice}
      registered={registered}
    />
  );
}
