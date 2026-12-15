"use client";

/** Grafik pertumbuhan (BB/U atau PB/U) berbasis SVG + pita referensi WHO. */

export default function GrowthChart({
  points,
  band,
  title,
  unit = "kg",
  valueKey = "weight_kg",
  markFaltering = false,
}) {
  const width = 640;
  const height = 300;
  const padding = { top: 16, right: 16, bottom: 34, left: 44 };

  const valid = points.filter(
    (p) => p[valueKey] !== null && p[valueKey] !== undefined,
  );
  const bandValues = band || [];

  if (!valid.length) {
    return (
      <div className="grid h-48 place-items-center rounded-xl bg-leaf-50 text-sm text-leaf-600">
        Belum ada data pengukuran untuk digambar.
      </div>
    );
  }

  const maxAge = Math.max(
    ...valid.map((p) => p.age_days),
    ...bandValues.map((b) => b.age_days),
    180,
  );
  const allValues = [
    ...valid.map((p) => p[valueKey]),
    ...bandValues.flatMap((b) => [b.minus3, b.plus2]),
  ];
  const minY = Math.max(0, Math.min(...allValues) - 1);
  const maxY = Math.max(...allValues) + 1;

  const x = (ageDays) =>
    padding.left +
    (ageDays / maxAge) * (width - padding.left - padding.right);
  const y = (val) =>
    height -
    padding.bottom -
    ((val - minY) / (maxY - minY)) * (height - padding.top - padding.bottom);

  const line = (key) =>
    bandValues
      .map((b, index) => `${index === 0 ? "M" : "L"}${x(b.age_days)},${y(b[key])}`)
      .join(" ");

  const series = valid
    .map(
      (p, index) =>
        `${index === 0 ? "M" : "L"}${x(p.age_days)},${y(p[valueKey])}`,
    )
    .join(" ");

  const drops =
    markFaltering && valueKey === "weight_kg"
      ? valid
          .slice(1)
          .map((p, index) => ({ prev: valid[index], curr: p }))
          .filter((pair) => pair.curr[valueKey] <= pair.prev[valueKey])
      : [];

  const ticksX = [0, 0.25, 0.5, 0.75, 1].map((ratio) => Math.round(maxAge * ratio));
  const ticksY = [0, 0.25, 0.5, 0.75, 1].map(
    (ratio) => Math.round((minY + (maxY - minY) * ratio) * 10) / 10,
  );

  return (
    <div className="rounded-xl border border-leaf-100 bg-white p-3">
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm font-semibold text-ink">{title}</p>
        <div className="flex flex-wrap gap-3 text-[11px] text-leaf-600">
          <span className="flex items-center gap-1">
            <span className="inline-block h-0.5 w-4 bg-leaf-600" /> anak
          </span>
          <span className="flex items-center gap-1">
            <span className="inline-block h-0.5 w-4 bg-emerald-400" /> median WHO
          </span>
          <span className="flex items-center gap-1">
            <span className="inline-block h-0.5 w-4 bg-amber-400" /> −3 s.d. +2 SD
          </span>
        </div>
      </div>

      <svg viewBox={`0 0 ${width} ${height}`} className="w-full" role="img">
        {ticksY.map((value) => (
          <g key={`y-${value}`}>
            <line
              x1={padding.left}
              x2={width - padding.right}
              y1={y(value)}
              y2={y(value)}
              stroke="#e6f0ea"
            />
            <text x={8} y={y(value) + 4} className="fill-leaf-600 text-[10px]">
              {value}
            </text>
          </g>
        ))}
        {ticksX.map((value) => (
          <text
            key={`x-${value}`}
            x={x(value)}
            y={height - 12}
            textAnchor="middle"
            className="fill-leaf-600 text-[10px]"
          >
            {Math.round(value / 30.4375)} bln
          </text>
        ))}

        {bandValues.length > 0 && (
          <>
            <path
              d={line("plus2")}
              fill="none"
              stroke="#fbbf24"
              strokeWidth="1"
              strokeDasharray="4 3"
            />
            <path
              d={line("minus3")}
              fill="none"
              stroke="#fbbf24"
              strokeWidth="1"
              strokeDasharray="4 3"
            />
            <path d={line("median")} fill="none" stroke="#34d399" strokeWidth="1.5" />
          </>
        )}

        <path d={series} fill="none" stroke="#226443" strokeWidth="2.5" />

        {valid.map((p) => (
          <circle
            key={p.visit_date}
            cx={x(p.age_days)}
            cy={y(p[valueKey])}
            r="4"
            fill="#226443"
            stroke="white"
            strokeWidth="1.5"
          >
            <title>
              {`${p.visit_date}: ${p[valueKey]} ${unit} (${Math.round(p.age_days / 30.4375)} bln)`}
            </title>
          </circle>
        ))}

        {drops.map((pair) => (
          <line
            key={`drop-${pair.curr.visit_date}`}
            x1={x(pair.prev.age_days)}
            y1={y(pair.prev[valueKey])}
            x2={x(pair.curr.age_days)}
            y2={y(pair.curr[valueKey])}
            stroke="#b42318"
            strokeWidth="3"
            opacity="0.55"
          />
        ))}

        <text x={padding.left} y={padding.top - 4} className="fill-leaf-500 text-[10px]">
          {unit}
        </text>
      </svg>

      {drops.length > 0 && (
        <p className="mt-1 text-[11px] text-danger">
          {drops.length} segmen ditandai merah: berat badan tidak naik dibanding
          pengukuran sebelumnya.
        </p>
      )}
    </div>
  );
}
