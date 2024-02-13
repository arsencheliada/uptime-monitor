type Props = { values: (number | null)[]; width?: number; height?: number };

/** Response times as a line; failed checks as red ticks at the bottom. */
export const Sparkline = ({ values, width = 160, height = 36 }: Props) => {
  if (values.length === 0) return <svg width={width} height={height} />;
  const max = Math.max(1, ...values.filter((v): v is number => v !== null));
  const step = values.length > 1 ? width / (values.length - 1) : 0;
  const y = (v: number) => height - 4 - (v / max) * (height - 8);
  const path = values
    .map((v, i) => (v === null ? null : `${i * step},${y(v)}`))
    .reduce<string[]>((acc, point, i) => {
      if (point) acc.push(`${acc.length === 0 || values[i - 1] === null ? "M" : "L"}${point}`);
      return acc;
    }, [])
    .join(" ");

  return (
    <svg width={width} height={height} className="spark" role="img" aria-label="Response time history">
      <path d={path} fill="none" stroke="#0ea5e9" strokeWidth={1.5} />
      {values.map((v, i) => (v === null ? <rect key={i} x={i * step - 1.5} y={height - 6} width={3} height={6} fill="#ef4444" /> : null))}
    </svg>
  );
};
