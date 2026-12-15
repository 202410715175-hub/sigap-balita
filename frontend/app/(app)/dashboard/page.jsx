"use client";

/** Dashboard agregat per wilayah (FR-13, UC-06). */

import { useEffect, useState } from "react";

import { apiClient } from "@/lib/api";

function BarList({ title, rows, color = "bg-leaf-500" }) {
  const total = rows.reduce((sum, row) => sum + row.value, 0) || 1;
  return (
    <div className="card">
      <h3 className="text-sm font-bold uppercase tracking-wide text-leaf-700">
        {title}
      </h3>
      <div className="mt-3 space-y-2">
        {rows.map((row) => (
          <div key={row.label}>
            <div className="flex justify-between text-xs text-leaf-800">
              <span>{row.label}</span>
              <span className="font-semibold">
                {row.value} ({Math.round((100 * row.value) / total)}%)
              </span>
            </div>
            <div className="mt-1 h-2 w-full rounded-full bg-leaf-50">
              <div
                className={`h-2 rounded-full ${color}`}
                style={{ width: `${Math.max(2, (100 * row.value) / total)}%` }}
              />
            </div>
          </div>
        ))}
        {!rows.length && <p className="text-sm text-leaf-600">Belum ada data.</p>}
      </div>
    </div>
  );
}

const PERIODS = [
  { months: 3, label: "3 bulan" },
  { months: 6, label: "6 bulan" },
  { months: 12, label: "12 bulan" },
];

export default function DashboardPage() {
  const [months, setMonths] = useState(12);
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [exporting, setExporting] = useState(false);

  useEffect(() => {
    setData(null);
    apiClient
      .dashboard(months)
      .then(setData)
      .catch((err) => setError(err.message));
  }, [months]);

  if (error) {
    return (
      <div className="card">
        <p className="text-sm text-danger">{error}</p>
        <p className="mt-1 text-xs text-leaf-600">
          Dashboard agregat hanya dapat diakses bidan, ahli gizi, dokter, pakar,
          dan admin.
        </p>
      </div>
    );
  }
  if (!data) return <p className="text-sm text-leaf-600">Memuat dashboard…</p>;

  const riskRows = Object.entries(
    data.risk_by_posyandu.reduce((acc, row) => {
      acc[row.factor] = (acc[row.factor] || 0) + row.count;
      return acc;
    }, {}),
  )
    .map(([label, value]) => ({ label, value }))
    .sort((a, b) => b.value - a.value);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-ink">Dashboard agregat</h1>
          <p className="text-sm text-leaf-700">
            Rekap {data.period} · data ditampilkan agregat tanpa identitas anak.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <div className="flex rounded-lg border border-leaf-200 p-0.5">
            {PERIODS.map((p) => (
              <button
                key={p.months}
                type="button"
                onClick={() => setMonths(p.months)}
                className={`rounded-md px-3 py-1 text-xs font-semibold transition ${
                  months === p.months
                    ? "bg-leaf-600 text-white"
                    : "text-leaf-700 hover:bg-leaf-50"
                }`}
              >
                {p.label}
              </button>
            ))}
          </div>
          <button
            type="button"
            className="btn-ghost !py-1.5 text-xs"
            disabled={exporting}
            onClick={async () => {
              setExporting(true);
              try {
                await apiClient.dashboardExport(months);
              } catch (err) {
                setError(err.message);
              } finally {
                setExporting(false);
              }
            }}
          >
            {exporting ? "Menyiapkan…" : "Unduh CSV"}
          </button>
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-4">
        {[
          ["Balita terdaftar", data.total_children],
          ["Penilaian tersimpan", data.total_visits],
          ["Cakupan penimbangan", `${data.coverage.coverage_pct}%`],
          ["Faktor risiko tercatat", riskRows.reduce((s, r) => s + r.value, 0)],
        ].map(([label, value]) => (
          <div key={label} className="card">
            <p className="text-xs uppercase tracking-wide text-leaf-600">{label}</p>
            <p className="mt-1 text-2xl font-bold text-ink">{value}</p>
          </div>
        ))}
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <BarList title="Status BB/U" rows={data.status_distribution} />
        <BarList
          title="Status PB/U (stunting)"
          rows={data.stunting_distribution}
          color="bg-clay-500"
        />
        <BarList
          title="Status BB/PB (wasting)"
          rows={data.wasting_distribution}
          color="bg-amber-500"
        />
        <BarList title="Level rujukan" rows={data.referral_distribution} color="bg-red-400" />
      </div>

      <div className="card">
        <h3 className="text-sm font-bold uppercase tracking-wide text-leaf-700">
          Faktor risiko terbanyak
        </h3>
        <div className="mt-3 overflow-x-auto">
          <table className="table-base">
            <thead>
              <tr>
                <th>Faktor risiko</th>
                <th>Jumlah catatan</th>
              </tr>
            </thead>
            <tbody>
              {riskRows.map((row) => (
                <tr key={row.label}>
                  <td>{row.label.replace(/_/g, " ")}</td>
                  <td>{row.value}</td>
                </tr>
              ))}
              {!riskRows.length && (
                <tr>
                  <td colSpan={2} className="py-4 text-center text-sm text-leaf-600">
                    Belum ada faktor risiko tercatat.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
        <p className="mt-2 text-[11px] text-leaf-600">
          Sebagian faktor risiko pada data demo berasal dari data contoh, bukan
          hasil wawancara kader. Lihat dokumentasi catatan data.
        </p>
      </div>
    </div>
  );
}
