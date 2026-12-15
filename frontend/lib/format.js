/** Label, warna, dan pemetaan istilah agar tampilan konsisten. */

export const STATUS_TONE = {
  "Berat badan sangat kurang": "danger",
  "Berat badan kurang": "warn",
  "Berat badan normal": "ok",
  "Risiko berat badan lebih": "warn",
  "Sangat pendek": "danger",
  Pendek: "warn",
  Normal: "ok",
  Tinggi: "warn",
  "Gizi buruk": "danger",
  "Gizi kurang": "warn",
  "Gizi baik": "ok",
  "Berisiko gizi lebih": "warn",
  "Gizi lebih": "warn",
  Obesitas: "danger",
};

export function toneFor(status) {
  return STATUS_TONE[status] || "neutral";
}

export const REFERRAL_LABEL = {
  0: "Pemantauan rutin di Posyandu",
  1: "Konseling gizi di Posyandu/Puskesmas",
  2: "Pemeriksaan dokter & ahli gizi di Puskesmas",
  3: "Rujukan ke rumah sakit / dokter spesialis anak",
};

export const RISK_FACTORS = [
  { code: "bblr", label: "BBLR (< 2500 g)" },
  { code: "prematur", label: "Prematur (< 37 minggu)" },
  { code: "asi_eksklusif", label: "ASI eksklusif 6 bulan" },
  { code: "mpasi_tidak_adekuat", label: "MP-ASI tidak adekuat" },
  { code: "imunisasi_tidak_lengkap", label: "Imunisasi tidak lengkap" },
  { code: "infeksi_berulang", label: "Infeksi berulang (diare/ISPA)" },
  { code: "sanitasi_buruk", label: "Sanitasi & air bersih buruk" },
  { code: "ibu_kek", label: "Ibu KEK / TB ibu pendek" },
  { code: "kontak_tbc", label: "Kontak TBC serumah" },
  { code: "wilayah_endemis", label: "Wilayah endemis" },
];

export const FACT_LABEL = {
  age_days: "Umur (hari)",
  age_months: "Umur (bulan)",
  weight_kg: "Berat badan",
  length_cm: "Panjang/tinggi badan",
  muac_cm: "LiLA",
  head_circ_cm: "Lingkar kepala",
  edema: "Edema",
  z_wfa: "z BB/U",
  z_lhfa: "z PB/U",
  z_wfl: "z BB/PB",
  z_wfh: "z BB/TB",
  risk_count: "Jumlah faktor risiko",
  faltering: "Growth faltering",
  data_complete: "Data lengkap",
  data_valid: "Data wajar",
  underweight: "Underweight",
  stunting: "Stunting",
  stunting_risk: "Risiko stunting",
  danger_sign: "Tanda bahaya",
};

export function factLabel(name) {
  return FACT_LABEL[name] || name.replace(/_/g, " ");
}

/** Format nilai fakta agar enak dibaca (tanpa istilah teknis berlebih). */
export function formatFactValue(name, value) {
  if (value === null || value === undefined) return "-";
  if (typeof value === "boolean") return value ? "ya" : "tidak";
  if (Array.isArray(value)) return value.length ? value.join(", ") : "-";
  if (typeof value === "number") {
    if (name.startsWith("z_")) return value.toFixed(2);
    return Number.isInteger(value) ? String(value) : value.toFixed(2);
  }
  return String(value);
}

export function formatDate(value) {
  if (!value) return "-";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return String(value);
  return date.toLocaleDateString("id-ID", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
}

export function formatDateTime(value) {
  if (!value) return "-";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return String(value);
  return date.toLocaleString("id-ID", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}
