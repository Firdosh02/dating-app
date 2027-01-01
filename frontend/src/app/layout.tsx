import type { Metadata } from "next";
import { CallProvider } from "@/features/calls/CallProvider";
import { CallOverlay } from "@/features/calls/components/CallOverlay";
import "./globals.css";

export const metadata: Metadata = {
  title: "Together — A little more us",
  description: "Personalized games and thoughtful moments made for two.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body suppressHydrationWarning>
        <CallProvider>
          {children}
          <CallOverlay />
        </CallProvider>
      </body>
    </html>
  );
}
