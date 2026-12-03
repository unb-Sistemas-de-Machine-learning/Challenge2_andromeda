export default function Home() {
  return (
    <main
      style={{
        minHeight: "100vh",
        display: "flex",
        flexDirection: "column",
        justifyContent: "center",
        alignItems: "center",
        padding: "24px",
        textAlign: "center",
      }}
    >
      <h1
        style={{
          fontSize: "40px",
          color: "var(--primary)",
          marginBottom: "12px",
        }}
      >
        FinApp
      </h1>

      <p
        style={{
          color: "var(--text-secondary)",
          fontSize: "16px",
        }}
      >
        Gestão e análise financeira pessoal.
      </p>

      <p
        style={{
          marginTop: "24px",
          fontSize: "14px",
          color: "var(--text-secondary)",
        }}
      >
        Frontend inicializado com sucesso.
      </p>
    </main>
  );
}