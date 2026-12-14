export const metadata = { title: "app" };

// Minimal root layout - Next.js cannot build without one. Replace freely.
export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
