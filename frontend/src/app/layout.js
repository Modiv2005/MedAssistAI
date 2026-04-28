import "./globals.css";

export const metadata = {
  title: "MedAssist AI — Medical Report Analyzer",
  description: "AI-powered medical report assistant using RAG for accurate, document-grounded analysis of lab reports, prescriptions, and diagnostics.",
};

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
