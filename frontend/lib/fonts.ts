import { Plus_Jakarta_Sans } from "next/font/google";

// Fonte do Design System, compartilhada pela área logada e pela autenticação.
// Exposta como variável CSS (--font-jakarta), usada em styles/tokens.css.
export const jakarta = Plus_Jakarta_Sans({
  subsets: ["latin"],
  weight: ["400", "500", "600", "700"],
  display: "swap",
  variable: "--font-jakarta",
});
