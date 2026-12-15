"use client";

import { SessionProvider } from "@/components/SessionProvider";
import Shell from "@/components/Shell";

export default function AppLayout({ children }) {
  return (
    <SessionProvider>
      <Shell>{children}</Shell>
    </SessionProvider>
  );
}
