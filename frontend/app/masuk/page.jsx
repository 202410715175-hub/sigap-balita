"use client";

/** Halaman masuk. */

import { useRouter } from "next/navigation";
import { useState } from "react";

import { useSession } from "@/components/SessionProvider";
import { apiClient } from "@/lib/api";

const DEMO = [
  ["kader", "kader123", "Kader Posyandu"],
  ["bidan", "bidan123", "Bidan Desa"],
  ["gizi", "gizi123", "Ahli Gizi"],
  ["dokter", "dokter123", "Dokter Puskesmas"],
  ["pakar", "pakar123", "Dosen Pakar"],
  ["admin", "admin123", "Administrator"],
];

export default function MasukPage() {
  const router = useRouter();
  const { save } = useSession();
  const [username, setUsername] = useState("kader");
  const [password, setPassword] = useState("kader123");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function submit(event) {
    event.preventDefault();
    setLoading(true);
    setError("");
    try {
      const result = await apiClient.login(username.trim(), password);
      save(result);
      router.replace("/");
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="grid min-h-screen place-items-center px-4 py-10">
      <div className="w-full max-w-md">
        <div className="mb-6 text-center">
          <div className="mx-auto mb-3 grid h-14 w-14 place-items-center rounded-2xl bg-leaf-600 text-lg font-bold text-white">
            SB
          </div>
          <h1 className="text-2xl font-bold text-ink">SIGAP BALITA</h1>
          <p className="mt-1 text-sm text-leaf-700">
            Sistem pakar rekomendasi tata laksana balita berisiko stunting
          </p>
        </div>

        <form onSubmit={submit} className="card space-y-4">
          <div>
            <label className="label" htmlFor="username">
              Nama pengguna
            </label>
            <input
              id="username"
              className="input"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              autoComplete="username"
              required
            />
          </div>
          <div>
            <label className="label" htmlFor="password">
              Kata sandi
            </label>
            <input
              id="password"
              type="password"
              className="input"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              autoComplete="current-password"
              required
            />
          </div>

          {error && (
            <p className="rounded-lg bg-red-50 px-3 py-2 text-sm text-danger">
              {error}
            </p>
          )}

          <button type="submit" className="btn-primary w-full" disabled={loading}>
            {loading ? "Memeriksa…" : "Masuk"}
          </button>
        </form>

        <div className="mt-5 card">
          <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-leaf-700">
            Akun demo (klik untuk mengisi)
          </p>
          <div className="flex flex-wrap gap-2">
            {DEMO.map(([user, pass, label]) => (
              <button
                key={user}
                type="button"
                onClick={() => {
                  setUsername(user);
                  setPassword(pass);
                }}
                className="rounded-full border border-leaf-200 px-3 py-1 text-xs text-leaf-700 hover:bg-leaf-50"
              >
                {label}
              </button>
            ))}
          </div>
          <p className="mt-3 text-[11px] leading-relaxed text-leaf-600">
            Kader hanya melihat balita di fasilitasnya dan tidak bisa melihat
            dashboard agregat maupun mengubah basis aturan.
          </p>
        </div>
      </div>
    </main>
  );
}
