import type { Metadata } from "next";

import ProfileEditForm from "@/components/profile/ProfileEditForm";
import ProfileEditRealView from "@/components/profile/ProfileEditRealView";

export const metadata: Metadata = {
  title: "Editar perfil financeiro · FinApp",
};

// Perfil Financeiro, edição (Figma 78:580). Sem ?estado=, mostra só o que a API
// permite atualizar; com ?estado=demonstrativo, o formulário do protótipo, que
// salva apenas na memória do navegador.
export default async function EditarPerfilPage({
  searchParams,
}: {
  searchParams: Promise<{ estado?: string }>;
}) {
  const { estado } = await searchParams;
  return estado === undefined ? <ProfileEditRealView /> : <ProfileEditForm />;
}
