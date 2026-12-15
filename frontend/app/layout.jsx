import "./globals.css";

export const metadata = {
  title: "SIGAP BALITA — Sistem Pakar Rekomendasi Tata Laksana",
  description:
    "Sistem pakar berbasis aturan untuk menentukan status pertumbuhan balita, mengenali risiko stunting, dan merekomendasikan tata laksana serta rujukan.",
};

export default function RootLayout({ children }) {
  return (
    <html lang="id">
      <body>{children}</body>
    </html>
  );
}
