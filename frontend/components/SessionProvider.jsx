"use client";

/** Pembungkus penyedia sesi: menyimpan token dan profil di memori + sessionStorage. */

import { createContext, useCallback, useContext, useEffect, useState } from "react";

const STORAGE_KEY = "sigap.session";

const SessionContext = createContext(null);

export function SessionProvider({ children }) {
  const [session, setSession] = useState(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    try {
      const raw = window.sessionStorage.getItem(STORAGE_KEY);
      if (raw) setSession(JSON.parse(raw));
    } catch {
      /* sessionStorage tidak tersedia */
    }
    setReady(true);
  }, []);

  const save = useCallback((next) => {
    setSession(next);
    try {
      if (next) window.sessionStorage.setItem(STORAGE_KEY, JSON.stringify(next));
      else window.sessionStorage.removeItem(STORAGE_KEY);
    } catch {
      /* abaikan */
    }
  }, []);

  const logout = useCallback(() => save(null), [save]);

  return (
    <SessionContext.Provider value={{ session, save, logout, ready }}>
      {children}
    </SessionContext.Provider>
  );
}

export function useSession() {
  const context = useContext(SessionContext);
  if (!context) throw new Error("useSession harus dipakai di dalam SessionProvider");
  return context;
}
