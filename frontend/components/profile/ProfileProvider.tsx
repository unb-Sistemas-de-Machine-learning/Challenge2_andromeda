"use client";

import { createContext, useContext, useState, type ReactNode } from "react";

import { marinaProfile } from "@/mocks/profile/marina";
import type { FinancialProfile } from "@/mocks/profile/types";

interface ProfileContextValue {
  profile: FinancialProfile;
  setProfile: (profile: FinancialProfile) => void;
  // Mensagem exibida na visualização depois de salvar a edição.
  notice: string | null;
  setNotice: (notice: string | null) => void;
}

const ProfileContext = createContext<ProfileContextValue | null>(null);

// Perfil em memória, compartilhado entre /perfil e /perfil/editar.
// Não há API: recarregar a página volta aos dados demonstrativos.
export function ProfileProvider({ children }: { children: ReactNode }) {
  const [profile, setProfile] = useState(marinaProfile);
  const [notice, setNotice] = useState<string | null>(null);

  return (
    <ProfileContext.Provider value={{ profile, setProfile, notice, setNotice }}>
      {children}
    </ProfileContext.Provider>
  );
}

export function useProfile() {
  const context = useContext(ProfileContext);
  if (!context) throw new Error("useProfile precisa estar dentro de ProfileProvider.");
  return context;
}
