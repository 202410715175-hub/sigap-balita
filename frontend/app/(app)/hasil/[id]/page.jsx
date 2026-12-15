"use client";

/** Halaman hasil penilaian tersimpan (baca ulang, cetak, salin). */

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import ResultView from "@/components/ResultView";
import { useSession } from "@/components/SessionProvider";
import { apiClient } from "@/lib/api";

export default function HasilPenilaianPage() {
  const params = useParams();
  const visitId = params?.id;
  const router = useRouter();
  const { session } = useSession();
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [overrideOpen, setOverrideOpen] = useState(false);
  const [overrideReason, setOverrideReason] = useState("");
  const [overrideLevel, setOverrideLevel] = useState("");

  const canOverride = ["bidan", "ahli_gizi", "dokter"].includes(
    session?.user?.role,
  );

  useEffect(() => {
    if (!visitId) return;
    apiClient
      .assessment(visitId)
      .then(setResult)
      .catch((err) => setError(err.message));
  }, [visitId]);

  async function submitOverride() {
    if (!visitId) return;
    try {
      await apiClient.override(visitId, {
        reason: overrideReason,
        new_level: overrideLevel === "" ? null : Number(overrideLevel),
      });
      const refreshed = await apiClient.assessment(visitId);
      setResult(refreshed);
      setOverrideOpen(false);
      setOverrideReason("");
      setOverrideLevel("");
    } catch (err) {
      setError(err.message);
    }
  }

  if (error) {
    return (
      <div className="space-y-4">
        <p className="rounded-lg bg-red-50 px-3 py-2 text-sm text-danger">{error}</p>
        <button type="button" className="btn-ghost" onClick={() => router.back()}>
          Kembali
        </button>
      </div>
    );
  }

  if (!result) {
    return <p className="text-sm text-leaf-600">Memuat hasil penilaian…</p>;
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-2 no-print">
        <div>
          <h1 className="text-xl font-bold text-ink">Hasil penilaian tersimpan</h1>
          <p className="text-sm text-leaf-700">
            Kunjungan {result.visit_id.slice(0, 8)}… · cetak atau salin untuk
            arsip Posyandu.
          </p>
        </div>
        <Link href={`/balita/${result.child.child_id}`} className="btn-ghost">
          Ke profil balita
        </Link>
      </div>

      <ResultView
        result={result}
        canOverride={canOverride}
        onOverride={() => setOverrideOpen(true)}
      />

      {overrideOpen && (
        <div className="card mt-4 border-amber-300 bg-amber-50 no-print">
          <h3 className="text-sm font-bold text-amber-900">Koreksi hasil sistem</h3>
          <div className="mt-3 space-y-3">
            <textarea
              className="input"
              rows={2}
              value={overrideReason}
              onChange={(e) => setOverrideReason(e.target.value)}
              placeholder="Alasan koreksi (wajib)"
            />
            <select
              className="input"
              value={overrideLevel}
              onChange={(e) => setOverrideLevel(e.target.value)}
            >
              <option value="">— level rujukan tidak diubah —</option>
              <option value="0">0 · Pemantauan rutin</option>
              <option value="1">1 · Konseling Posyandu</option>
              <option value="2">2 · Puskesmas</option>
              <option value="3">3 · Rumah sakit</option>
            </select>
            <div className="flex gap-2">
              <button type="button" className="btn-primary" onClick={submitOverride}>
                Simpan koreksi
              </button>
              <button
                type="button"
                className="btn-ghost"
                onClick={() => setOverrideOpen(false)}
              >
                Batal
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
