import type { Metadata } from "next";
import type { ReactNode } from "react";

import { MarcoApp } from "@/components/MarcoApp";

import "./globals.css";

export const metadata: Metadata = {
  title: "ClipperAI",
  description: "Análisis local de video para proponer clips.",
};

export default function RootLayout({ children }: Readonly<{ children: ReactNode }>) {
  return (
    <html lang="es">
      <body>
        <MarcoApp>{children}</MarcoApp>
      </body>
    </html>
  );
}
