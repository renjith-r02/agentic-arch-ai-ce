import type { ReactNode } from 'react';
import styles from './DonutChart.module.css';

export interface DonutSegment {
  label: string;
  value: number;
  color: string;
}

interface DonutChartProps {
  segments: DonutSegment[];
  size?: number;
  thickness?: number;
  /** Rendered in the centre of the ring. */
  children?: ReactNode;
  label: string;
}

/** Simple SVG donut chart. Each segment is a stroked circle offset along the circumference. */
export function DonutChart({ segments, size = 140, thickness = 22, children, label }: DonutChartProps) {
  const radius = (size - thickness) / 2;
  const circumference = 2 * Math.PI * radius;
  const total = segments.reduce((sum, s) => sum + s.value, 0) || 1;
  let offset = 0;

  return (
    <div className={styles.wrap} style={{ width: size, height: size }}>
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} role="img" aria-label={label}>
        <g transform={`rotate(-90 ${size / 2} ${size / 2})`}>
          {segments.map((s) => {
            const length = (s.value / total) * circumference;
            const el = (
              <circle
                key={s.label}
                cx={size / 2}
                cy={size / 2}
                r={radius}
                fill="none"
                stroke={s.color}
                strokeWidth={thickness}
                strokeDasharray={`${Math.max(length - 2, 0)} ${circumference}`}
                strokeDashoffset={-offset}
              />
            );
            offset += length;
            return el;
          })}
        </g>
      </svg>
      {children && <div className={styles.center}>{children}</div>}
    </div>
  );
}

interface ProgressRingProps {
  value: number; // 0-100
  color: string;
  size?: number;
  thickness?: number;
  label: string;
  children?: ReactNode;
}

export function ProgressRing({ value, color, size = 56, thickness = 6, label, children }: ProgressRingProps) {
  const clamped = Math.min(100, Math.max(0, value));
  return (
    <DonutChart
      size={size}
      thickness={thickness}
      label={label}
      segments={[
        { label: 'value', value: clamped, color },
        { label: 'rest', value: 100 - clamped, color: 'var(--color-border)' },
      ]}
    >
      {children}
    </DonutChart>
  );
}
