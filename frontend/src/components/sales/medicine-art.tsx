import { cn } from "@/lib/utils";

export type MedicineTone =
  | "blue"
  | "rose"
  | "green"
  | "orange"
  | "pink"
  | "amber"
  | "cyan"
  | "violet";

type MedicinePalette = {
  surface: string;
  pack: string;
  border: string;
  pill: string;
  pillAlt: string;
  ink: string;
};

const palettes: Record<MedicineTone, MedicinePalette> = {
  blue: {
    surface: "#e9f1ff",
    pack: "#f5f9ff",
    border: "#cadcf8",
    pill: "#4d8df5",
    pillAlt: "#b8d2fb",
    ink: "#2d5fae",
  },
  rose: {
    surface: "#ffe9ee",
    pack: "#fff5f7",
    border: "#f8cdd7",
    pill: "#ef5570",
    pillAlt: "#f9c2cc",
    ink: "#b62b48",
  },
  green: {
    surface: "#e7f9f0",
    pack: "#f4fdf8",
    border: "#c7eddc",
    pill: "#22b679",
    pillAlt: "#b4e9d3",
    ink: "#128355",
  },
  orange: {
    surface: "#fff0e4",
    pack: "#fff8f1",
    border: "#f8d8bc",
    pill: "#ef8739",
    pillAlt: "#f9cfad",
    ink: "#ae611d",
  },
  pink: {
    surface: "#ffebf4",
    pack: "#fff5f9",
    border: "#f8cee2",
    pill: "#e957a2",
    pillAlt: "#f6bedb",
    ink: "#b23378",
  },
  amber: {
    surface: "#fff8e1",
    pack: "#fffdf2",
    border: "#f2e2a8",
    pill: "#e0a908",
    pillAlt: "#f6e29a",
    ink: "#997807",
  },
  cyan: {
    surface: "#e4f7fb",
    pack: "#f2fcfe",
    border: "#bfe7f1",
    pill: "#1fb4d2",
    pillAlt: "#b4e9f4",
    ink: "#0d7d96",
  },
  violet: {
    surface: "#f2edff",
    pack: "#faf7ff",
    border: "#ddd0f9",
    pill: "#8659f4",
    pillAlt: "#d5c5fc",
    ink: "#6437c6",
  },
};

export type MedicineForm = "tablet" | "capsule" | "softgel" | "inhaler";

type MedicineArtProps = {
  tone: MedicineTone;
  dose: string;
  name: string;
  form: string;
  kind: MedicineForm;
  className?: string;
};

function Capsule({
  x,
  y,
  rotate,
  palette,
}: {
  x: number;
  y: number;
  rotate: number;
  palette: MedicinePalette;
}) {
  return (
    <g transform={`translate(${x} ${y}) rotate(${rotate})`}>
      <rect x="-14" y="-5" width="28" height="10" rx="5" fill={palette.pill} />
      <rect x="-14" y="-5" width="10" height="10" rx="5" fill={palette.pillAlt} />
      <rect x="-1" y="-0.7" width="2" height="1.4" rx="0.7" fill="#ffffff" opacity="0.55" />
    </g>
  );
}

function Tablet({
  x,
  y,
  palette,
}: {
  x: number;
  y: number;
  palette: MedicinePalette;
}) {
  return (
    <g transform={`translate(${x} ${y})`}>
      <ellipse rx="7.2" ry="5.6" fill={palette.pill} />
      <ellipse cx="-1.6" cy="-1.4" rx="3.4" ry="2.2" fill="#ffffff" opacity="0.26" />
    </g>
  );
}

function Blister({
  palette,
  dose,
  name,
  form,
  kind,
}: {
  palette: MedicinePalette;
  dose: string;
  name: string;
  form: string;
  kind: MedicineForm;
}) {
  const rows = [62, 88, 108];
  const isTablet = kind === "tablet";

  return (
    <g>
      <rect
        x="57"
        y="5"
        width="66"
        height="160"
        rx="13"
        fill={palette.pack}
        stroke={palette.border}
        strokeWidth="1.2"
      />
      <rect
        x="79"
        y="16"
        width="22"
        height="13"
        rx="6.5"
        fill="#ffffff"
        stroke={palette.border}
        strokeWidth="0.8"
      />
      <text
        x="90"
        y="25"
        textAnchor="middle"
        fontSize="7.6"
        fontWeight="700"
        fill={palette.ink}
      >
        {dose}
      </text>

      {rows.map((row, rowIndex) =>
        isTablet ? (
          <g key={rowIndex}>
            <Tablet x={76} y={row} palette={palette} />
            <Tablet x={104} y={row} palette={palette} />
          </g>
        ) : (
          <g key={rowIndex}>
            <Capsule x={77} y={row} rotate={-9} palette={palette} />
            <Capsule x={103} y={row + 2} rotate={9} palette={palette} />
          </g>
        )
      )}

      <text
        x="90"
        y="132"
        textAnchor="middle"
        fontSize="9.2"
        fontWeight="700"
        letterSpacing="-0.25"
        fill={palette.ink}
      >
        {name}
      </text>
      <text
        x="90"
        y="143"
        textAnchor="middle"
        fontSize="6.8"
        fill={palette.ink}
        opacity="0.62"
      >
        {form}
      </text>
    </g>
  );
}

function Inhaler({ palette, dose }: { palette: MedicinePalette; dose: string }) {
  return (
    <g>
      <rect
        x="51"
        y="104"
        width="78"
        height="14"
        rx="7"
        fill={palette.pill}
        opacity="0.22"
      />
      <rect
        x="67"
        y="52"
        width="46"
        height="80"
        rx="19"
        fill={palette.pill}
      />
      <rect
        x="67"
        y="52"
        width="46"
        height="34"
        rx="17"
        fill={palette.pillAlt}
        opacity="0.72"
      />
      <rect
        x="79"
        y="14"
        width="22"
        height="44"
        rx="10"
        fill="#e7edef"
        stroke="#c6d3d7"
        strokeWidth="1.1"
      />
      <rect x="79" y="28" width="22" height="9" fill={palette.pill} opacity="0.5" />
      <path
        d="M79 52h22v8c0 3-5 5-11 5s-11-2-11-5z"
        fill={palette.pillAlt}
        opacity="0.9"
      />
      <path
        d="M80 132h20v12c0 7-4.5 11-10 11s-10-4-10-11z"
        fill={palette.ink}
        opacity="0.85"
      />
      <rect x="85" y="86" width="10" height="4" rx="2" fill="#ffffff" opacity="0.6" />
      <rect
        x="80"
        y="112"
        width="20"
        height="13"
        rx="4"
        fill="#ffffff"
        opacity="0.82"
      />
      <text
        x="90"
        y="121"
        textAnchor="middle"
        fontSize="5.6"
        fontWeight="700"
        fill={palette.ink}
      >
        {dose}
      </text>
    </g>
  );
}

export function MedicineArt({
  tone,
  dose,
  name,
  form,
  kind,
  className,
}: MedicineArtProps) {
  const palette = palettes[tone];

  return (
    <div
      className={cn(
        "relative flex h-full w-full items-center justify-center overflow-hidden",
        className
      )}
      style={{ backgroundColor: palette.surface }}
      aria-hidden="true"
    >
      <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_50%_36%,rgba(255,255,255,0.72),transparent_66%)]" />
      <svg
        viewBox="0 0 180 170"
        className="relative h-[158px] w-[134px] drop-shadow-[0_8px_14px_rgba(15,23,42,0.08)]"
        role="presentation"
      >
        {kind === "inhaler" ? (
          <Inhaler palette={palette} dose={dose} />
        ) : (
          <Blister
            palette={palette}
            dose={dose}
            name={name}
            form={form}
            kind={kind}
          />
        )}
      </svg>
    </div>
  );
}
