import { cn } from "@/lib/utils";

type BarcodeProps = {
  value: string;
  className?: string;
};

type Bar = {
  x: number;
  width: number;
};

function buildBars(value: string): { bars: Bar[]; width: number } {
  let seed = 2166136261;

  for (let index = 0; index < value.length; index += 1) {
    seed ^= value.charCodeAt(index);
    seed = Math.imul(seed, 16777619) >>> 0;
  }

  const bars: Bar[] = [];
  let x = 2;

  for (let index = 0; index < 56; index += 1) {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
    const width = 1 + (seed % 3);
    const gap = 1 + ((seed >>> 8) % 2);
    bars.push({ x, width });
    x += width + gap;
  }

  return { bars, width: x + 2 };
}

export function Barcode({ value, className }: BarcodeProps) {
  const { bars, width } = buildBars(value);

  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center gap-1.5 rounded-md bg-white px-4 py-3.5",
        className
      )}
    >
      <svg
        viewBox={`0 0 ${width} 40`}
        preserveAspectRatio="none"
        className="h-10 w-[72%] max-w-[190px]"
        role="img"
        aria-label={`Barcode ${value}`}
      >
        {bars.map((bar, index) => (
          <rect
            key={index}
            x={bar.x}
            y={0}
            width={bar.width}
            height={40}
            fill="#101814"
          />
        ))}
      </svg>
      <span className="font-mono text-[10.5px] font-medium tracking-[0.16em] text-[#18211d]">
        {value}
      </span>
    </div>
  );
}
