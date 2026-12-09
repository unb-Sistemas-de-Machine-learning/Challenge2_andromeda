"use client";

import { useSession } from "@/components/auth/SessionProvider";
import PageHeader from "@/components/layout/PageHeader";
import Badge from "@/components/ui/Badge";
import { ButtonLink } from "@/components/ui/Button";
import Card, { CardHeader } from "@/components/ui/Card";
import { Avatar, DisclaimerFooter, IconTile } from "@/components/ui/primitives";
import { emailInitial } from "@/lib/auth";
import { routes } from "@/lib/routes";

import { UnavailableSection } from "./ProfileRealView";
import styles from "./profile.module.css";

// Edição do perfil com dados reais (sem ?estado=). A única gravação existente é
// o questionário (POST /profiles/assessments), aberto no modal do perfil;
// as demais seções não têm endpoint, então não há formulário nem "Salvar".
export default function ProfileEditRealView() {
  const { user } = useSession();

  return (
    <>
      <PageHeader
        title="Editar perfil financeiro"
        subtitle="Nesta versão, apenas o questionário de perfil pode ser atualizado."
        demo={false}
        actions={
          <ButtonLink href={routes.perfil} variant="secondary">
            Voltar ao perfil
          </ButtonLink>
        }
      />

      <div className={styles.body}>
        <div className={styles.column}>
          <Card>
            <CardHeader
              title="Perfil comportamental"
              subtitle="Questionário de perfil"
              aside={<Badge tone="success">Disponível</Badge>}
            />
            <div className={styles.result}>
              <IconTile icon="file-text" tone="brand" size={40} />
              <p className={`t-small ${styles.secondary}`}>
                Ao salvar novas respostas, seu perfil predominante e o histórico de avaliações são
                atualizados.
              </p>
            </div>
            <div>
              <ButtonLink href={`${routes.perfil}?questionario=aberto`} variant="primary" icon="pencil">
                Refazer questionário
              </ButtonLink>
            </div>
          </Card>
          <UnavailableSection section="incomes" />
          <UnavailableSection section="expenses" />
          <UnavailableSection section="debts" />
        </div>

        <div className={`${styles.column} ${styles.side}`}>
          <Card>
            <CardHeader title="Dados pessoais" subtitle="Somente leitura" />
            <div className={styles.user}>
              <Avatar initials={emailInitial(user.email)} />
              <div className={styles.userText}>
                <p className="t-body-md">{user.email}</p>
                <p className={`t-caption ${styles.muted}`}>
                  A API ainda não permite alterar o e-mail nem o consentimento de uso dos dados.
                </p>
              </div>
            </div>
          </Card>
          <UnavailableSection section="goals" />
          <UnavailableSection section="preferences" />
        </div>
      </div>

      <DisclaimerFooter>
        Nenhum dado é salvo nesta tela. Renda, despesas, dívidas, objetivos e preferências poderão
        ser editados quando os serviços correspondentes estiverem disponíveis.
      </DisclaimerFooter>
    </>
  );
}
