import type { Metadata } from "next";

import ProfileView from "@/components/profile/ProfileView";

export const metadata: Metadata = {
  title: "Perfil financeiro · FinApp",
};

// Perfil Financeiro, visualização (Figma 76:209).
export default function PerfilPage() {
  return <ProfileView />;
}
