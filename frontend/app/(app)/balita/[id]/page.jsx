"use client";

/** Detail balita: grafik pertumbuhan, koreksi identitas, riwayat penilaian. */

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import GrowthChart from "@/components/GrowthChart";
import { useSession } from "@/components/SessionProvider";
import { apiClient } from "@/lib/api";
import { formatDate, toneFor } from "@/lib/format";

export default function BalitaDetailPage() {
  const params = useParams();
  const childId = params?.id;
  const { session } = useSession();
  const [growth, setGrowth] = useState(null);
  const [assessments, setAssessments] = useState([]);
  const [error, setError] = useState("");
  const [editOpen, setEditOpen] = useState(false);
  const [editForm, setEditForm] = useState({
    display_name: "",
    sex: "L",
    posyandu: "",
    confirmed_from_card: false,
  });
  const [editMsg, setEditMsg] = useState("");
  const [editError, setEditError] = useState("");
  const [saving, setSaving] = useState(false);

  const canEdit = ["kader", "bidan", "ahli_gizi", "dokter", "admin"].includes(
    session?.user?.role,
  );

  async function loadAll() {
    if (!childId) return;
    const [g, a] = await Promise.all([
      apiClient.growth(childId),
      apiClient.assessmentsByChild(childId).catch(() => []),
    ]);
    setGrowth(g);
    setAssessments(a);
    setEditForm({
      display_name: g.child.display_name,
      sex: g.child.sex,
      posyandu: g.child.posyandu || "",
      confirmed_from_card: g.child.data_source === "asli",
    });
  }

  useEffect(() => {
    loadAll().catch((err) => setError(err.message));
  }, [childId]);

  async function saveIdentity(event) {
    event.preventDefault();
    setEditError("");
    setEditMsg("");
    setSaving(true);
    try {
      await apiClient.updateChild(childId, {
        display_name: editForm.display_name,
        sex: editForm.sex,
        posyandu: editForm.posyandu || null,
        confirmed_from_card: editForm.confirmed_from_card,
      });
      await loadAll();
      setEditMsg(
        "Identitas disimpan. Bila jenis kelamin berubah, z-score dan penilaian dihitung ulang otomatis.",
      );
      setEditOpen(false);
    } catch (err) {
      setEditError(err.message);
    } finally {
      setSaving(false);
    }
  }

  if (error) {
    return <p className="rounded-lg bg-red-50 px-3 py-2 text-sm text-danger">{error}</p>;
  }
  if (!growth) {
    return <p className="text-sm text-leaf-600">Memuat riwayat…</p>;
  }

  const child = growth.child;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-ink">{child.display_name}</h1>
          <p className="text-sm text-leaf-700">
            {child.pseudonym} · {child.sex === "L" ? "Laki-laki" : "Perempuan"} ·
            lahir {formatDate(child.birth_date)} · {child.age_months} bulan
            {child.posyandu ? ` · ${child.posyandu}` : ""}
            {child.data_source !== "asli" && (
              <span className="ml-1 rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-semibold text-amber-900">
                data {child.data_source}
              </span>
            )}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {canEdit && (
            <button
              type="button"
              className="btn-ghost"
              onClick={() => setEditOpen(true)}
            >
              Ubah identitas
            </button>
          )}
          <Link href={`/ukur`} className="btn-primary">
            Ukur sekarang
          </Link>
          <Link href="/balita" className="btn-ghost">
            Kembali
          </Link>
        </div>
      </div>

      {editMsg && (
        <p className="rounded-lg border border-leaf-200 bg-leaf-50 px-3 py-2 text-sm text-leaf-800">
          {editMsg}
        </p>
      )}

      {editOpen && (
        <form onSubmit={saveIdentity} className="card space-y-3 border-leaf-300">
          <h2 className="text-sm font-bold uppercase tracking-wide text-leaf-700">
            Koreksi identitas balita
          </h2>
          <p className="text-xs text-leaf-600">
            Gunakan bila jenis kelamin atau nama di kartu berbeda dari data awal
            (mis. semula asumsi). Perubahan jenis kelamin mempengaruhi seluruh
            z-score WHO.
          </p>
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="label" htmlFor="display_name">
                Nama tampilan
              </label>
              <input
                id="display_name"
                className="input"
                value={editForm.display_name}
                onChange={(e) =>
                  setEditForm((f) => ({ ...f, display_name: e.target.value }))
                }
                required
              />
            </div>
            <div>
              <label className="label" htmlFor="sex">
                Jenis kelamin
              </label>
              <select
                id="sex"
                className="input"
                value={editForm.sex}
                onChange={(e) => setEditForm((f) => ({ ...f, sex: e.target.value }))}
              >
                <option value="L">Laki-laki</option>
                <option value="P">Perempuan</option>
              </select>
            </div>
            <div className="sm:col-span-2">
              <label className="label" htmlFor="posyandu">
                Posyandu
              </label>
              <input
                id="posyandu"
                className="input"
                value={editForm.posyandu}
                onChange={(e) =>
                  setEditForm((f) => ({ ...f, posyandu: e.target.value }))
                }
              />
            </div>
          </div>
          <label className="flex items-center gap-2 text-sm text-leaf-800">
            <input
              type="checkbox"
              checked={editForm.confirmed_from_card}
              onChange={(e) =>
                setEditForm((f) => ({
                  ...f,
                  confirmed_from_card: e.target.checked,
                }))
              }
            />
            Sudah dicek dari kartu KMS / buku KIA (tandai sebagai data asli)
          </label>
          {editError && (
            <p className="text-sm text-danger">{editError}</p>
          )}
          <div className="flex gap-2">
            <button type="submit" className="btn-primary" disabled={saving}>
              {saving ? "Menyimpan…" : "Simpan koreksi"}
            </button>
            <button
              type="button"
              className="btn-ghost"
              onClick={() => setEditOpen(false)}
            >
              Batal
            </button>
          </div>
        </form>
      )}

      {growth.faltering && (
        <div className="rounded-xl border-2 border-amber-300 bg-amber-50 p-4">
          <p className="text-sm font-bold text-amber-900">
            Growth faltering terdeteksi (FR-08)
          </p>
          <p className="mt-1 text-sm text-amber-800">{growth.faltering_reason}</p>
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-2">
        <GrowthChart
          points={growth.points}
          band={growth.band_reference}
          title="Berat badan menurut umur (BB/U)"
          unit="kg"
          valueKey="weight_kg"
          markFaltering
        />
        <GrowthChart
          points={growth.points}
          band={growth.band_reference_lhfa}
          title="Panjang/tinggi menurut umur (PB/U)"
          unit="cm"
          valueKey="length_cm"
        />
      </div>

      <div className="card">
        <h2 className="text-sm font-bold uppercase tracking-wide text-leaf-700">
          Ringkasan pengukuran
        </h2>
        <div className="mt-3 overflow-x-auto">
          <table className="table-base">
            <thead>
              <tr>
                <th>Tanggal</th>
                <th>Umur</th>
                <th>BB</th>
                <th>PB/TB</th>
                <th>z BB/U</th>
                <th>z PB/U</th>
                <th>z BB/PB</th>
              </tr>
            </thead>
            <tbody>
              {growth.points.map((point) => (
                <tr key={point.visit_date}>
                  <td>{formatDate(point.visit_date)}</td>
                  <td>{Math.round(point.age_days / 30.4375)} bln</td>
                  <td>{point.weight_kg ?? "-"}</td>
                  <td>{point.length_cm ?? "-"}</td>
                  <td className={point.z_wfa < -2 ? "font-semibold text-danger" : ""}>
                    {point.z_wfa?.toFixed(2) ?? "-"}
                  </td>
                  <td className={point.z_lhfa < -2 ? "font-semibold text-danger" : ""}>
                    {point.z_lhfa?.toFixed(2) ?? "-"}
                  </td>
                  <td className={point.z_wfl < -2 ? "font-semibold text-danger" : ""}>
                    {point.z_wfl?.toFixed(2) ?? "-"}
                  </td>
                </tr>
              ))}
              {!growth.points.length && (
                <tr>
                  <td colSpan={7} className="py-4 text-center text-sm text-leaf-600">
                    Belum ada pengukuran.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      <div className="card">
        <h2 className="text-sm font-bold uppercase tracking-wide text-leaf-700">
          Riwayat penilaian sistem
        </h2>
        {!assessments.length && (
          <p className="mt-2 text-sm text-leaf-600">
            Belum ada penilaian tersimpan. Jalankan “Ukur & nilai” untuk membuat
            penilaian pertama.
          </p>
        )}
        <div className="mt-3 space-y-2">
          {assessments.map((item) => (
            <div
              key={item.visit_id}
              className="rounded-lg border border-leaf-100 p-3"
            >
              <div className="flex flex-wrap items-center gap-2">
                <Link
                  href={`/hasil/${item.visit_id}`}
                  className="text-sm font-semibold text-leaf-800 underline"
                >
                  {formatDate(item.visit_date)}
                </Link>
                <span className={`badge-${toneFor(item.status_gizi)}`}>
                  {item.status_gizi}
                </span>
                <span className={`badge-${toneFor(item.status_stunting)}`}>
                  {item.status_stunting}
                </span>
                <span className={`badge-${toneFor(item.status_wasting)}`}>
                  {item.status_wasting}
                </span>
                <span className="text-xs text-leaf-600">
                  level rujukan {item.referral_level} · keyakinan{" "}
                  {item.certainty_cf.toFixed(2)} ({item.certainty_label})
                </span>
              </div>
              <p className="mt-1 text-xs text-leaf-700">
                {item.recommendations[0]?.content || "-"}
              </p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
