"use client";

/** Beranda: ringkasan peran, alur kerja, dan status sistem. */

import Link from "next/link";
import { useEffect, useState } from "react";

import { useSession } from "@/components/SessionProvider";
import { apiClient } from "@/lib/api";
import { formatDate, toneFor } from "@/lib/format";

const STEPS = [
  {
    title: "1. Catat pengukuran",
    body: "Masukkan berat badan, panjang/tinggi badan, lingkar lengan, dan faktor risiko anak.",
  },
  {
    title: "2. Sistem menghitung",
    body: "z-score BB/U, PB/U, dan BB/PB dihitung dengan tabel LMS WHO, lalu aturan IF-THEN dijalankan.",
  },
  {
    title: "3. Baca hasil & alasan",
    body: "Status gizi, tingkat risiko, level rujukan, dan paket tata laksana tampil beserta aturan yang memicunya.",
  },
  {
    title: "4. Tindak lanjut",
    body: "Kader mendampingi sesuai level rujukan. Tenaga kesehatan dapat mengoreksi hasil dengan alasan tercatat.",
  },
];

export default function BerandaPage() {
  const { session } = useSession();
  const [health, setHealth] = useState(null);
  const [recent, setRecent] = useState([]);
  const [error, setError] = useState("");

  useEffect(() => {
    apiClient
      .health()
      .then(setHealth)
      .catch((err) => setError(err.message));
    apiClient
      .recentAssessments(6)
      .then(setRecent)
      .catch(() => setRecent([]));
  }, []);

  const role = session?.user?.role;

  return (
    <div className="space-y-6">
      <section className="card bg-gradient-to-br from-leaf-600 to-leaf-800 text-white">
        <p className="text-xs font-semibold uppercase tracking-widest text-leaf-100">
          Selamat bertugas
        </p>
        <h1 className="mt-1 text-2xl font-bold">{session?.user?.full_name}</h1>
        <p className="mt-2 max-w-2xl text-sm leading-relaxed text-leaf-50">
          SIGAP BALITA membantu kader Posyandu, bidan, ahli gizi, dan dokter
          menentukan status pertumbuhan balita 0–59 bulan, mengenali risiko
          stunting, serta menyusun tata laksana dan rujukan yang konsisten dengan
          Permenkes No. 2 Tahun 2020 dan standar WHO.
        </p>
        <div className="mt-4 flex flex-wrap gap-2">
          <Link href="/ukur" className="btn bg-white text-leaf-800 hover:bg-leaf-50">
            Mulai ukur & nilai
          </Link>
          <Link href="/balita" className="btn border border-white/40 text-white hover:bg-white/10">
            Lihat data balita
          </Link>
        </div>
      </section>

      <section className="grid gap-4 md:grid-cols-2">
        <div className="card">
          <h2 className="text-sm font-bold uppercase tracking-wide text-leaf-700">
            Alur kerja
          </h2>
          <ol className="mt-3 space-y-3">
            {STEPS.map((step) => (
              <li key={step.title} className="border-l-2 border-leaf-200 pl-3">
                <p className="text-sm font-semibold text-ink">{step.title}</p>
                <p className="text-sm text-leaf-700">{step.body}</p>
              </li>
            ))}
          </ol>
        </div>

        <div className="card">
          <h2 className="text-sm font-bold uppercase tracking-wide text-leaf-700">
            Status sistem
          </h2>
          {error && <p className="mt-2 text-sm text-danger">{error}</p>}
          {!health && !error && (
            <p className="mt-2 text-sm text-leaf-600">Memeriksa layanan…</p>
          )}
          {health && (
            <dl className="mt-3 space-y-2 text-sm">
              <div className="flex justify-between border-b border-leaf-100 pb-2">
                <dt className="text-leaf-700">Layanan</dt>
                <dd className="font-semibold text-ok">{health.status}</dd>
              </div>
              <div className="flex justify-between border-b border-leaf-100 pb-2">
                <dt className="text-leaf-700">Database</dt>
                <dd className="font-semibold">{health.database}</dd>
              </div>
              <div className="flex justify-between border-b border-leaf-100 pb-2">
                <dt className="text-leaf-700">Aturan aktif</dt>
                <dd className="font-semibold">{health.rules_active}</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-leaf-700">Tabel referensi WHO</dt>
                <dd className="font-semibold">
                  {Object.keys(health.reference_tables || {}).length} tabel
                </dd>
              </div>
            </dl>
          )}

          <div className="mt-4 rounded-lg bg-leaf-50 p-3 text-xs leading-relaxed text-leaf-700">
            <strong className="font-semibold">Batas peran Anda:</strong>{" "}
            {role === "kader"
              ? "mencatat pengukuran dan melihat hasil untuk balita di Posyandu Anda. Dashboard agregat, basis aturan, dan audit hanya untuk peran lain."
              : role === "pakar"
                ? "meninjau dan mengubah basis aturan serta membaca audit log. Pencatatan pengukuran dilakukan kader/bidan."
                : "mencatat pengukuran, melihat dashboard agregat, dan (bidan/gizi/dokter) mengoreksi hasil sistem dengan alasan."}
          </div>
        </div>
      </section>

      {recent.length > 0 && (
        <section className="card">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-sm font-bold uppercase tracking-wide text-leaf-700">
              Penilaian terbaru
            </h2>
            <Link href="/ukur" className="text-xs font-semibold text-leaf-700 underline">
              Ukur & nilai lagi
            </Link>
          </div>
          <ul className="mt-3 space-y-2">
            {recent.map((row) => (
              <li
                key={row.visit_id}
                className="flex flex-wrap items-center gap-2 rounded-lg border border-leaf-100 p-2 text-sm"
              >
                <Link
                  href={`/hasil/${row.visit_id}`}
                  className="font-semibold text-ink underline"
                >
                  {row.child_name}
                </Link>
                <span className="text-xs text-leaf-600">
                  {formatDate(row.visit_date)} · {row.pseudonym}
                </span>
                <span className={`badge-${toneFor(row.status_gizi)}`}>
                  {row.status_gizi}
                </span>
                <span className={`badge-${toneFor(row.status_stunting)}`}>
                  {row.status_stunting}
                </span>
                <span className="text-xs text-leaf-600">
                  rujukan L{row.referral_level}
                </span>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className="card">
        <h2 className="text-sm font-bold uppercase tracking-wide text-leaf-700">
          Yang perlu diketahui sebelum demo
        </h2>
        <div className="mt-3 grid gap-3 text-sm text-leaf-700 md:grid-cols-3">
          <p>
            <strong className="text-ink">Bukan diagnosis.</strong> Semua keluaran
            berupa rekomendasi. Keputusan klinis tetap milik tenaga kesehatan
            (aturan RB-01).
          </p>
          <p>
            <strong className="text-ink">Data terbatas.</strong> Rekap Excel
            Posyandu tidak memuat jenis kelamin dan faktor risiko, sehingga
            sebagian nilai diisi sebagai asumsi dan ditandai pada data.
          </p>
          <p>
            <strong className="text-ink">Bisa ditelusuri.</strong> Setiap hasil
            menyimpan aturan yang terpicu, nilai z-score, dan tercatat di audit
            log.
          </p>
        </div>
      </section>
    </div>
  );
}
