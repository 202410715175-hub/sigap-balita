"use client";

import { SessionProvider } from "@/components/SessionProvider";

export default function MasukLayout({ children }) {
  return <SessionProvider>{children}</SessionProvider>;
}
