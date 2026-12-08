"use client";

import type { FormEvent } from "react";

import Button from "@/components/ui/Button";
import Icon from "@/components/ui/Icon";
import { FormAlert, TextField } from "@/components/ui/forms";
import type { AuthAlert, LoginErrors, LoginValues } from "@/lib/auth";

import styles from "./AuthForm.module.css";

interface LoginFormProps {
  values: LoginValues;
  onChange: (patch: Partial<LoginValues>) => void;
  onSubmit: (event: FormEvent<HTMLFormElement>) => void;
  onSwitchToRegister: () => void;
  // Sem handler, o link aparece indisponível (não há recuperação de senha na API).
  onForgotPassword?: () => void;
  errors?: LoginErrors;
  alert?: AuthAlert | null;
  loading?: boolean;
}

// Formulário de login (Figma 92:223 desktop e 93:345 mobile).
export default function LoginForm({
  values,
  onChange,
  onSubmit,
  onSwitchToRegister,
  onForgotPassword,
  errors = {},
  alert,
  loading = false,
}: LoginFormProps) {
  return (
    <form className={styles.form} onSubmit={onSubmit} noValidate>
      <div className={styles.heading}>
        <h1 className={`t-h1 ${styles.title}`}>Entrar na sua conta</h1>
        <p className={styles.subtitle}>
          Acesse seu painel financeiro com e-mail e senha.
        </p>
      </div>

      {alert && <FormAlert {...alert} />}

      <div className={styles.fields}>
        <TextField
          id="login-email"
          label="E-mail"
          type="email"
          value={values.email}
          onChange={(event) => onChange({ email: event.target.value })}
          error={errors.email}
          placeholder="seu@email.com"
          autoComplete="email"
          required
        />
        <TextField
          id="login-password"
          label="Senha"
          type="password"
          value={values.password}
          onChange={(event) => onChange({ password: event.target.value })}
          error={errors.password}
          placeholder="Digite sua senha"
          autoComplete="current-password"
          maxLength={128}
          required
        />
        <div className={styles.forgot}>
          <button
            type="button"
            className={styles.link}
            onClick={onForgotPassword}
            aria-disabled={onForgotPassword ? undefined : true}
            title={
              onForgotPassword
                ? undefined
                : "Recuperação de senha ainda não disponível"
            }
          >
            Esqueci minha senha
          </button>
        </div>
      </div>

      <Button type="submit" variant="primary" fullWidth disabled={loading}>
        {loading ? "Entrando..." : "Entrar"}
      </Button>

      <p className={`t-small ${styles.switch}`}>
        Ainda não tem uma conta?
        <button type="button" className={styles.link} onClick={onSwitchToRegister}>
          Criar conta
        </button>
      </p>

      <hr className={styles.divider} />

      <p className={`t-caption ${styles.securityNote}`}>
        <Icon name="lock" size={16} />
        Por segurança, o acesso fica bloqueado por 15 minutos após 5 tentativas
        incorretas.
      </p>
    </form>
  );
}
