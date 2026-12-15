"use client";

/** Komponen tampilan hasil penilaian + penjelasan "Mengapa?". */

import Link from "next/link";
import { useState } from "react";

import { factLabel, formatFactValue, formatDate, toneFor } from "../lib/format";

function buildPrintSummary(result) {
  const level = result.override?.new_level ?? result.referral_level;
  const lines = [
    `SIGAP BALITA — ringkasan penilaian`,
    `${result.child.display_name} (${result.child.pseudonym})`,
    `Tanggal ukur: ${formatDate(result.visit_date)} · ${result.age_months} bulan`,
    `BB/U: ${result.status_gizi} · PB/U: ${result.status_stunting} · BB/PB: ${result.status_wasting}`,
    `Level rujukan ${level}: ${result.referral_label}`,
    `Keyakinan: ${result.certainty_label} (${result.certainty_cf.toFixed(2)})`,
    "",
    result.explanation?.summary || "",
    "",
    "Rekomendasi:",
    ...result.recommendations.map((r, i) => `${i + 1}. [${r.urgency}] ${r.content}`),
    "",
    "— Hasil sistem adalah rekomendasi, bukan diagnosis.",
  ];
  return lines.filter((line) => line !== undefined).join("\n");
}

function Badge({ children, tone = "neutral" }) {
  return <span className={`badge-${tone}`}>{children}</span>;
}

function ZScoreCard({ item }) {
  const tone = toneFor(item.category);
  return (
    <div className="rounded-xl border border-leaf-100 bg-white p-3">
      <div className="flex items-center justify-between">
        <span className="text-sm font-semibold text-ink">{item.label}</span>
        <Badge tone={tone}>{item.category}</Badge>
      </div>
      <div className="mt-2 font-mono text-2xl font-bold text-ink">
        {item.z > 0 ? "+" : ""}
        {item.z.toFixed(2)}
        <span className="ml-1 text-xs font-normal text-leaf-600">SD</span>
      </div>
      <p className="mt-1 text-[11px] text-leaf-600">
        L={item.lms?.l} · M={item.lms?.m} · S={item.lms?.s}
      </p>
      {item.adjusted && (
        <p className="mt-1 text-[11px] font-medium text-warn">
          Nilai ekstrem — dikoreksi sesuai metode WHO
        </p>
      )}
    </div>
  );
}

export default function ResultView({ result, onOverride, canOverride }) {
  const [showWhy, setShowWhy] = useState(false);
  const [showFacts, setShowFacts] = useState(false);
  const [copied, setCopied] = useState(false);

  const level = result.override?.new_level ?? result.referral_level;
  const urgencyTone =
    result.urgency === "segera" ? "danger" : result.urgency === "terjadwal" ? "warn" : "ok";

  async function copySummary() {
    try {
      await navigator.clipboard.writeText(buildPrintSummary(result));
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopied(false);
    }
  }

  return (
    <div id="hasil-penilaian" className="space-y-5">
      {result.urgent && (
        <div className="rounded-xl border-2 border-danger bg-red-50 p-4">
          <p className="text-sm font-bold uppercase tracking-wide text-danger">
            ⚠ Perlu rujukan segera
          </p>
          <p className="mt-1 text-sm text-red-900">
            Ditemukan tanda bahaya. Rujuk anak ke Puskesmas atau rumah sakit hari
            ini juga. Jangan menunggu jadwal Posyandu berikutnya.
          </p>
        </div>
      )}

      <section className="card">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="text-lg font-bold text-ink">{result.child.display_name}</h2>
            <p className="text-sm text-leaf-700">
              {result.child.pseudonym} ·{" "}
              {result.child.sex === "L" ? "Laki-laki" : "Perempuan"} ·{" "}
              {result.age_months} bulan · diukur {formatDate(result.visit_date)}
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone={result.certainty_label === "rendah" ? "warn" : "ok"}>
              Keyakinan {result.certainty_label} ({result.certainty_cf.toFixed(2)})
            </Badge>
            <Badge tone={result.data_complete ? "ok" : "warn"}>
              {result.data_complete ? "Data lengkap" : "Data belum lengkap"}
            </Badge>
          </div>
        </div>

        <div className="mt-4 rounded-xl bg-leaf-50 p-4">
          <p className="text-xs font-semibold uppercase tracking-wide text-leaf-700">
            Kesimpulan sistem
          </p>
          <p className="mt-1 text-lg font-bold text-ink">{result.override?.new_category || result.explanation?.triggered_rules?.[0]?.conclusion || "-"}</p>
          <p className="mt-2 text-sm text-leaf-800">
            <strong>Level rujukan {level}:</strong> {result.referral_label}
          </p>
          {result.override && (
            <p className="mt-2 rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-900">
              Sudah dikoreksi oleh {result.override.officer_name}:{" "}
              {result.override.reason}
            </p>
          )}
        </div>

        <div className="mt-4 grid gap-3 sm:grid-cols-3">
          {result.zscores.map((item) => (
            <ZScoreCard key={item.indicator} item={item} />
          ))}
        </div>

        <div className="mt-4 grid gap-2 text-sm sm:grid-cols-3">
          <div className="rounded-lg border border-leaf-100 p-3">
            <p className="text-xs text-leaf-600">Status BB/U</p>
            <p className="font-semibold">{result.status_gizi}</p>
          </div>
          <div className="rounded-lg border border-leaf-100 p-3">
            <p className="text-xs text-leaf-600">Status PB/U (stunting)</p>
            <p className="font-semibold">{result.status_stunting}</p>
          </div>
          <div className="rounded-lg border border-leaf-100 p-3">
            <p className="text-xs text-leaf-600">Status BB/PB (wasting)</p>
            <p className="font-semibold">{result.status_wasting}</p>
          </div>
        </div>
      </section>

      <section className="card">
        <h3 className="text-sm font-bold uppercase tracking-wide text-leaf-700">
          Ringkasan untuk orang tua
        </h3>
        <p className="mt-2 whitespace-pre-line text-sm leading-relaxed text-ink">
          {result.explanation.summary}
        </p>
      </section>

      <section className="card">
        <h3 className="text-sm font-bold uppercase tracking-wide text-leaf-700">
          Rekomendasi tata laksana
        </h3>
        <ul className="mt-3 space-y-2">
          {result.recommendations.map((rec, index) => (
            <li
              key={`${rec.type}-${index}`}
              className="rounded-lg border border-leaf-100 p-3"
            >
              <div className="flex flex-wrap items-center gap-2">
                <Badge tone={rec.urgency === "segera" ? "danger" : rec.urgency === "terjadwal" ? "warn" : "neutral"}>
                  {rec.urgency}
                </Badge>
                <span className="text-xs font-medium uppercase tracking-wide text-leaf-600">
                  {rec.type.replace(/_/g, " ")}
                </span>
                {rec.follow_up_date && (
                  <span className="text-xs text-leaf-600">
                    kontrol {formatDate(rec.follow_up_date)}
                  </span>
                )}
              </div>
              <p className="mt-1 text-sm text-ink">{rec.content}</p>
              <p className="mt-1 text-[11px] text-leaf-500">
                Aturan {rec.rule_id}
                {rec.guideline_ref ? ` · ${rec.guideline_ref}` : ""}
              </p>
            </li>
          ))}
        </ul>
      </section>

      <section className="card">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-bold uppercase tracking-wide text-leaf-700">
            Mengapa hasilnya seperti ini?
          </h3>
          <button className="btn-ghost !py-1.5 text-xs" onClick={() => setShowWhy(!showWhy)}>
            {showWhy ? "Sembunyikan" : "Buka jejak penalaran"}
          </button>
        </div>

        {showWhy && (
          <div className="mt-4 space-y-4">
            <div>
              <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-leaf-600">
                Aturan yang terpicu ({result.explanation.triggered_rules.length})
              </p>
              <ol className="space-y-2">
                {result.explanation.triggered_rules.map((rule) => (
                  <li key={rule.rule_id} className="rounded-lg bg-leaf-50 p-3">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="rounded bg-leaf-600 px-2 py-0.5 font-mono text-[11px] font-bold text-white">
                        {rule.rule_id}
                      </span>
                      <span className="text-xs font-semibold text-ink">{rule.title}</span>
                      <span className="text-[11px] text-leaf-600">
                        CF {rule.cf} · prioritas {rule.priority} · level {rule.level}
                      </span>
                    </div>
                    <p className="mt-1 text-sm text-ink">→ {rule.conclusion}</p>
                    {rule.reason && (
                      <p className="mt-1 font-mono text-[11px] text-leaf-600">
                        karena: {rule.reason}
                      </p>
                    )}
                  </li>
                ))}
              </ol>
            </div>

            {result.explanation.conflict_resolution?.length > 0 && (
              <div>
                <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-leaf-600">
                  Resolusi konflik (RB-03)
                </p>
                <ul className="space-y-1 text-xs text-leaf-700">
                  {result.explanation.conflict_resolution.map((line, index) => (
                    <li key={index} className="rounded bg-white p-2 ring-1 ring-leaf-100">
                      {line}
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {result.explanation.data_gaps?.length > 0 && (
              <div>
                <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-leaf-600">
                  Data yang masih kurang
                </p>
                <ul className="list-inside list-disc text-xs text-amber-800">
                  {result.explanation.data_gaps.map((gap, index) => (
                    <li key={index}>{gap}</li>
                  ))}
                </ul>
              </div>
            )}

            <div>
              <button
                className="text-xs font-semibold text-leaf-700 underline"
                onClick={() => setShowFacts(!showFacts)}
              >
                {showFacts ? "Sembunyikan" : "Tampilkan"} fakta yang dipakai (
                {Object.keys(result.explanation.facts || {}).length})
              </button>
              {showFacts && (
                <table className="table-base mt-2">
                  <thead>
                    <tr>
                      <th>Fakta</th>
                      <th>Nilai</th>
                      <th>Sumber</th>
                    </tr>
                  </thead>
                  <tbody>
                    {Object.entries(result.explanation.facts).map(([name, fact]) => (
                      <tr key={name}>
                        <td className="font-mono text-[11px]">{factLabel(name)}</td>
                        <td>{formatFactValue(name, fact.value)}</td>
                        <td className="text-[11px] text-leaf-600">{fact.source}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>

            <p className="text-[11px] text-leaf-600">
              Versi aturan: <span className="font-mono">{result.rules_version}</span>
            </p>
          </div>
        )}
      </section>

      <section className="no-print flex flex-wrap gap-2">
        <button type="button" className="btn-ghost" onClick={() => window.print()}>
          Cetak / PDF
        </button>
        <button type="button" className="btn-ghost" onClick={copySummary}>
          {copied ? "Tersalin ✓" : "Salin ringkasan"}
        </button>
        <Link href={`/hasil/${result.visit_id}`} className="btn-ghost">
          Buka halaman hasil
        </Link>
        <Link href={`/balita/${result.child.child_id}`} className="btn-primary">
          Lihat grafik pertumbuhan
        </Link>
        <Link href="/ukur" className="btn-ghost">
          Nilai anak lain
        </Link>
        {canOverride && onOverride && (
          <button className="btn-ghost" onClick={onOverride}>
            Koreksi hasil (tenaga kesehatan)
          </button>
        )}
      </section>
    </div>
  );
}
