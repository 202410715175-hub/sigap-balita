"use client";

/** Kerangka aplikasi: header, navigasi per peran, dan penjaga sesi. */

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";

import { useSession } from "./SessionProvider";

const NAV = [
  { href: "/", label: "Beranda", roles: null },
  { href: "/ukur", label: "Ukur & Nilai", roles: ["kader", "bidan", "ahli_gizi", "dokter", "admin"] },
  { href: "/balita", label: "Data Balita", roles: null },
  { href: "/dashboard", label: "Dashboard", roles: ["bidan", "ahli_gizi", "dokter", "pakar", "admin"] },
  { href: "/aturan", label: "Basis Aturan", roles: ["pakar", "admin"] },
  { href: "/audit", label: "Audit", roles: ["pakar", "admin"] },
];

export default function Shell({ children }) {
  const { session, logout, ready } = useSession();
  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => {
    if (ready && !session) router.replace("/masuk");
  }, [ready, session, router]);

  if (!ready) {
    return (
      <main className="grid min-h-screen place-items-center text-leaf-700">
        Memuat…
      </main>
    );
  }
  if (!session) return null;

  const role = session.user.role;
  const items = NAV.filter((item) => !item.roles || item.roles.includes(role));

  return (
    <div className="min-h-screen">
      <header className="border-b border-leaf-200 bg-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-4 px-4 py-3">
          <Link href="/" className="flex items-center gap-2">
            <span className="grid h-9 w-9 place-items-center rounded-xl bg-leaf-600 text-sm font-bold text-white">
              SB
            </span>
            <span className="leading-tight">
              <span className="block text-sm font-bold text-ink">SIGAP BALITA</span>
              <span className="block text-[11px] text-leaf-600">
                Sistem Pakar Tata Laksana Stunting
              </span>
            </span>
          </Link>

          <nav className="order-3 flex w-full flex-wrap gap-1 md:order-2 md:w-auto">
            {items.map((item) => {
              const active =
                item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={`rounded-lg px-3 py-1.5 text-sm font-medium transition ${
                    active
                      ? "bg-leaf-100 text-leaf-800"
                      : "text-leaf-700 hover:bg-leaf-50"
                  }`}
                >
                  {item.label}
                </Link>
              );
            })}
          </nav>

          <div className="ml-auto flex items-center gap-3">
            <div className="text-right leading-tight">
              <div className="text-sm font-semibold text-ink">
                {session.user.full_name}
              </div>
              <div className="text-[11px] uppercase tracking-wide text-leaf-600">
                {role.replace("_", " ")} · {session.user.fasilitas || "-"}
              </div>
            </div>
            <button
              onClick={() => {
                logout();
                router.replace("/masuk");
              }}
              className="btn-ghost !px-3 !py-1.5 text-xs"
            >
              Keluar
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 py-6">{children}</main>

      <footer className="mx-auto max-w-6xl px-4 pb-8 pt-2 text-xs text-leaf-600">
        SIGAP BALITA — hasil sistem adalah rekomendasi pendukung keputusan, bukan
        diagnosis. Keputusan akhir tetap pada tenaga kesehatan.
      </footer>
    </div>
  );
}
