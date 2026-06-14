/**
 * layout.tsx — Layout raiz do DigitalMind.
 *
 * Configura:
 *  - Dark mode forçado via classe `dark` no <html>
 *  - Altura total da viewport (h-screen) para o chat ocupar a tela toda
 *  - Metadados da aplicação
 */

import type { Metadata } from "next";
import { Inter, Outfit } from "next/font/google";
import "./globals.css";

const inter = Inter({ subsets: ["latin"], variable: "--font-sans" });
const outfit = Outfit({ subsets: ["latin"], variable: "--font-heading" });

export const metadata: Metadata = {
  title: "DigitalMind — Gêmeo Digital de Consciência",
  description: "Chat com IA treinada nas suas próprias conversas.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="pt-BR" className={`dark h-full ${inter.variable} ${outfit.variable}`}>
      <body className="bg-zinc-950 text-zinc-100 h-full overflow-hidden relative">
        {/* Fancy Animated Background Layer */}
        <div className="mesh-bg pointer-events-none">
          <div className="mesh-blob mesh-blob-1" />
          <div className="mesh-blob mesh-blob-2" />
          <div className="mesh-blob mesh-blob-3" />
        </div>
        
        {/* Main Content */}
        <div className="relative z-10 h-full flex flex-col">
          {children}
        </div>
      </body>
    </html>
  );
}
