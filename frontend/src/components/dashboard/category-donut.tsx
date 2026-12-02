import { SectionCard } from "@/components/dashboard/section-card";

const segments = [
  { label: "Antibiotics", value: 28, color: "var(--chart-1)" },
  { label: "Analgesics", value: 22, color: "var(--chart-2)" },
  { label: "Gastrointestinal", value: 16, color: "var(--chart-3)" },
  { label: "Cardiovascular", value: 14, color: "var(--chart-4)" },
  { label: "Antihistamines", value: 12, color: "var(--chart-5)" },
  { label: "Vitamins", value: 8, color: "var(--chart-6)" },
];

const radius = 69;
const circumference = 2 * Math.PI * radius;
const gap = 5;

export function CategoryDonut() {
  return (
    <SectionCard className="flex h-full flex-col p-4 sm:p-5">
      <div>
        <h2 className="text-[15px] font-semibold tracking-tight text-foreground">
          Inventory by category
        </h2>
        <p className="mt-0.5 text-[12.5px] text-muted-foreground">
          Product distribution across categories
        </p>
      </div>

      <div className="flex flex-1 flex-col items-center justify-center gap-3 py-4">
        <svg
          viewBox="0 0 200 200"
          className="size-[184px]"
          role="img"
          aria-label="Donut chart showing inventory distribution by category"
        >
          <circle
            cx="100"
            cy="100"
            r={radius}
            fill="none"
            strokeWidth="23"
            className="stroke-line-soft"
          />
          <g transform="rotate(-90 100 100)">
            {segments.map((segment, index) => {
              const length = (segment.value / 100) * circumference;
              const dash = Math.max(length - gap, 1);
              const offset =
                (segments
                  .slice(0, index)
                  .reduce((total, entry) => total + entry.value, 0) /
                  100) *
                circumference;

              return (
                <circle
                  key={segment.label}
                  cx="100"
                  cy="100"
                  r={radius}
                  fill="none"
                  strokeWidth="23"
                  strokeDasharray={`${dash} ${circumference}`}
                  strokeDashoffset={-offset}
                  strokeLinecap="butt"
                  style={{ stroke: segment.color }}
                  className="transition-[stroke-width] duration-200 hover:stroke-[26]"
                >
                  <title>{`${segment.label}: ${segment.value}%`}</title>
                </circle>
              );
            })}
          </g>
        </svg>

        <ul className="grid w-full grid-cols-2 gap-x-4 gap-y-2">
          {segments.map((segment) => (
            <li
              key={segment.label}
              className="flex min-w-0 items-center gap-1.5 text-[11.5px]"
            >
              <span
                className="size-1.5 shrink-0 rounded-full"
                style={{ backgroundColor: segment.color }}
              />
              <span className="flex-1 truncate text-subtle">
                {segment.label}
              </span>
              <span className="shrink-0 font-medium text-faint tabular-nums">
                {segment.value}%
              </span>
            </li>
          ))}
        </ul>
      </div>
    </SectionCard>
  );
}
