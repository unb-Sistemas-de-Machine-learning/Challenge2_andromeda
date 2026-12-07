import type { ReactNode } from "react";

import { ProfileProvider } from "@/components/profile/ProfileProvider";

// Mantém o perfil em memória enquanto se navega entre visualização e edição.
export default function PerfilLayout({ children }: { children: ReactNode }) {
  return <ProfileProvider>{children}</ProfileProvider>;
}
