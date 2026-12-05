import React, { useState } from 'react';
import { DailyVolumeMetric } from '../types/compliance';

interface ComplianceChartProps {
  data: DailyVolumeMetric[];
}

export const ComplianceChart: React.FC<ComplianceChartProps> = ({ data }) => {
  const [hoveredIdx, setHoveredIdx] = useState<number | null>(null);

  const maxTotal = Math.max(
    ...data.map((d) => d.no_violation_detected + d.violation_detected + d.indeterminate),
    1
  );
  const yCeiling = Math.max(4, Math.ceil(maxTotal / 4) * 4);
  const ticks = [0, yCeiling * 0.25, yCeiling * 0.5, yCeiling * 0.75, yCeiling];

  return (
    <div className="relative">
      <div className="flex flex-col gap-2 pb-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h3 className="text-[14px] font-semibold text-[#181C19]">Daily Audit Volume</h3>
          <p className="mt-0.5 text-[12px] text-[#646B65]">
            Aggregated persisted evaluations by UTC date (up to last 7 active days)
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-3.5 text-[11.5px] text-[#646B65]">
          <span className="flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-sm bg-[#5C7C68]" />
            No Violation
          </span>
          <span className="flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-sm bg-[#C9A25E]" />
            Indeterminate
          </span>
          <span className="flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-sm bg-[#B85C4F]" />
            Violation
          </span>
        </div>
      </div>

      {data.length === 0 ? (
        <div className="flex h-52 items-center justify-center rounded-md border border-dashed border-[#E5E3DC] bg-[#FAF9F6] px-4 text-center text-[13px] text-[#646B65]">
          No audit volume recorded yet. Submit a conversation on Call Audits to view daily totals.
        </div>
      ) : (
        <div className="relative h-56 w-full select-none pt-2">
          {/* Horizontal gridlines */}
          <div className="pointer-events-none absolute inset-x-0 bottom-7 top-2 flex flex-col justify-between">
            {[...ticks].reverse().map((t) => (
              <div key={t} className="flex items-center gap-2">
                <span className="tabular-nums w-10 text-right text-[11px] text-[#8A918B]">
                  {Number.isInteger(t) ? t : t.toFixed(1)}
                </span>
                <div className="h-px flex-1 bg-[#EFECE5]" />
              </div>
            ))}
          </div>

          {/* Bars */}
          <div className="relative ml-12 flex h-full items-end justify-around gap-3 pb-7 pt-2">
            {data.map((point, idx) => {
              const total =
                point.no_violation_detected + point.violation_detected + point.indeterminate;
              const totalPct = total > 0 ? (total / yCeiling) * 100 : 0;
              const safePct = total > 0 ? (point.no_violation_detected / total) * 100 : 0;
              const indetPct = total > 0 ? (point.indeterminate / total) * 100 : 0;
              const violPct = total > 0 ? (point.violation_detected / total) * 100 : 0;
              const isHovered = hoveredIdx === idx;

              return (
                <div
                  key={point.date}
                  className="relative flex h-full flex-1 flex-col items-center justify-end"
                  onMouseEnter={() => setHoveredIdx(idx)}
                  onMouseLeave={() => setHoveredIdx(null)}
                >
                  {isHovered && (
                    <div className="absolute -top-2 z-10 w-44 -translate-y-full rounded-md border border-[#D4D1C8] bg-white px-2.5 py-2 text-[11.5px] shadow-card">
                      <div className="font-mono font-semibold text-[#181C19]">{point.date}</div>
                      <div className="mt-1 space-y-0.5 text-[#373D38]">
                        <div className="flex justify-between">
                          <span>No Violation</span>
                          <span className="tabular-nums font-medium text-[#355440]">
                            {point.no_violation_detected}
                          </span>
                        </div>
                        <div className="flex justify-between">
                          <span>Indeterminate</span>
                          <span className="tabular-nums font-medium text-[#846123]">
                            {point.indeterminate}
                          </span>
                        </div>
                        <div className="flex justify-between">
                          <span>Violation</span>
                          <span className="tabular-nums font-medium text-[#963C30]">
                            {point.violation_detected}
                          </span>
                        </div>
                      </div>
                    </div>
                  )}

                  <div
                    className={`flex w-full max-w-[44px] flex-col overflow-hidden rounded-t-[3px] transition-opacity ${
                      hoveredIdx !== null && !isHovered ? 'opacity-65' : 'opacity-100'
                    }`}
                    style={{ height: `${Math.max(totalPct, total > 0 ? 6 : 0)}%` }}
                  >
                    {violPct > 0 && (
                      <div style={{ height: `${violPct}%` }} className="w-full bg-[#B85C4F]" />
                    )}
                    {indetPct > 0 && (
                      <div style={{ height: `${indetPct}%` }} className="w-full bg-[#C9A25E]" />
                    )}
                    {safePct > 0 && (
                      <div style={{ height: `${safePct}%` }} className="w-full bg-[#5C7C68]" />
                    )}
                  </div>

                  <span className="mt-2 font-mono text-[11px] font-medium text-[#646B65]">
                    {point.date.slice(5)}
                  </span>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
};
