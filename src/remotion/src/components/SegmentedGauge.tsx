import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { Theme } from "./Theme";

interface SegmentedGaugeProps {
  totalSegments?: number;
  activeTarget?: number; // e.g. 7 out of 10
  startFrame?: number;
  label?: string;
  sublabel?: string;
  style?: React.CSSProperties;
}

export const SegmentedGauge: React.FC<SegmentedGaugeProps> = ({
  totalSegments = 10,
  activeTarget = 7,
  startFrame = 50,
  label = "AC COMPRESSOR LOAD SHARE",
  sublabel = "70% OF MONTHLY TARIFF",
  style,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // Animate the fill of segments one by one with a rapid mechanical tick cadence
  const progress = interpolate(
    frame,
    [startFrame, startFrame + 40],
    [0, activeTarget],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
  );

  return (
    <div
      style={{
        background: "rgba(0, 0, 0, 0.40)",
        borderRadius: 16,
        padding: "18px 20px",
        border: `1px solid ${Theme.colors.borderHairline}`,
        ...style,
      }}
    >
      {/* Gauge Header */}
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "baseline",
          marginBottom: 12,
        }}
      >
        <span
          style={{
            fontFamily: Theme.fonts.mono,
            fontSize: 12,
            fontWeight: 700,
            letterSpacing: "0.12em",
            textTransform: "uppercase",
            color: Theme.colors.textSecondary,
          }}
        >
          {label}
        </span>
        <div style={{ display: "flex", alignItems: "baseline", gap: 6 }}>
          <span
            style={{
              fontFamily: Theme.fonts.mono,
              fontSize: 18,
              fontWeight: 800,
              color: Theme.colors.vermillion,
              letterSpacing: "-0.02em",
            }}
          >
            {Math.round((progress / totalSegments) * 100)}%
          </span>
          <span
            style={{
              fontFamily: Theme.fonts.mono,
              fontSize: 11,
              color: Theme.colors.textMuted,
              textTransform: "uppercase",
              letterSpacing: "0.06em",
            }}
          >
            OF BILL
          </span>
        </div>
      </div>

      {/* Segmented LED Cells */}
      <div
        style={{
          display: "flex",
          gap: 6,
          height: 18,
          marginBottom: 10,
        }}
      >
        {Array.from({ length: totalSegments }).map((_, index) => {
          const isActive = index < progress;
          const isCompressorZone = index >= 3 && index < 7; // The 40% - 70% spike caused by AC

          // Pop spring when this particular segment turns on
          const segmentFrame = startFrame + index * 4;
          const pop = spring({
            frame: Math.max(0, frame - segmentFrame),
            fps,
            config: Theme.springs.tactile,
          });

          let cellBg = "rgba(255, 255, 255, 0.05)";
          let cellBorder = "1px solid rgba(255, 255, 255, 0.06)";
          let cellShadow = "none";

          if (isActive) {
            if (isCompressorZone) {
              // Hot vermillion warning cells for the AC spike
              cellBg = `linear-gradient(180deg, #FF5533 0%, ${Theme.colors.vermillion} 100%)`;
              cellBorder = "1px solid rgba(255, 255, 255, 0.4)";
              cellShadow = `0 0 12px ${Theme.colors.vermillionGlow}`;
            } else {
              // Baseline household load (silver / slate)
              cellBg = "linear-gradient(180deg, #64748B 0%, #475569 100%)";
              cellBorder = "1px solid rgba(255, 255, 255, 0.2)";
              cellShadow = "0 0 6px rgba(100, 116, 139, 0.3)";
            }
          }

          return (
            <div
              key={index}
              style={{
                flex: 1,
                borderRadius: 4,
                background: cellBg,
                border: cellBorder,
                boxShadow: cellShadow,
                transform: isActive ? `scaleY(${Math.min(1.05, pop)})` : "scaleY(1)",
                transformOrigin: "bottom center",
                transition: "background 0.15s ease",
              }}
            />
          );
        })}
      </div>

      {/* Forensic Segment Labels */}
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          fontFamily: Theme.fonts.mono,
          fontSize: 10.5,
          color: Theme.colors.textMuted,
          letterSpacing: "0.06em",
        }}
      >
        <span>[01-03] BASE HOUSEHOLD LOAD (30%)</span>
        <span style={{ color: Theme.colors.vermillion, fontWeight: 700 }}>
          [04-07] 2x AC COMPRESSORS (+40%)
        </span>
      </div>
    </div>
  );
};
