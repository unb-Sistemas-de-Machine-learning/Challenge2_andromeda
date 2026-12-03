import ApiStatus from "@/components/ApiStatus";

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
        gap: "16px",
      }}
    >
      <h1
        style={{
          fontSize: "40px",
          color: "var(--primary)",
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

      <ApiStatus />
    </main>
  );
}