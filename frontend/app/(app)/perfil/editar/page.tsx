import type { Metadata } from "next";

import ProfileEditForm from "@/components/profile/ProfileEditForm";

export const metadata: Metadata = {
  title: "Editar perfil financeiro · FinApp",
};

// Perfil Financeiro, edição (Figma 78:580).
export default function EditarPerfilPage() {
  return <ProfileEditForm />;
}
