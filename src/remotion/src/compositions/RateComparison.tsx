import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { Theme } from "../components/Theme";
import { SpringCard } from "../components/SpringCard";
import { NumberTicker } from "../components/NumberTicker";

export const RateComparison: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // Progress bar animation for fuel surcharge (fills up to 70%)
  const barProgress = interpolate(frame, [15, 60], [0, 70], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const islandCardScale = spring({
    frame: Math.max(0, frame - 10),
    fps,
    config: Theme.springs.bouncy,
  });

  return (
    <div
      style={{
        width: 1080,
        height: 1920,
        position: "relative",
        background: "transparent",
      }}
    >
      {/* Upper-Middle Card Container (Bounded Y: 140 - 1100 to avoid PiP bubble) */}
      <div style={{ position: "absolute", top: 180, left: 70, width: 940 }}>
        <SpringCard
          delay={0}
          tiltX={4}
          tiltY={-5}
          glowColor="rgba(239, 68, 68, 0.25)"
          borderColor={Theme.colors.borderRose}
        >
          {/* Header Badge */}
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              marginBottom: 24,
            }}
          >
            <span
              style={{
                fontSize: 20,
                fontWeight: 800,
                color: Theme.colors.rose,
                letterSpacing: "0.08em",
                textTransform: "uppercase",
              }}
            >
              Utility Monopoly Arbitrage
            </span>
            <span
              style={{
                fontSize: 18,
                fontWeight: 600,
                color: Theme.colors.textMuted,
              }}
            >
              JPS • LUMA • BL&P • BPL
            </span>
          </div>

          <h2
            style={{
              fontSize: 38,
              fontWeight: 800,
              lineHeight: 1.2,
              margin: "0 0 28px 0",
              color: "#FFFFFF",
            }}
          >
            The Island Power Bill Trap
          </h2>

          {/* Comparative Grid */}
          <div style={{ display: "flex", gap: 20, marginBottom: 28 }}>
            {/* Mainland US/EU Card */}
            <div
              style={{
                flex: 1,
                background: "rgba(255, 255, 255, 0.04)",
                borderRadius: 18,
                padding: "20px 24px",
                border: "1px solid rgba(255, 255, 255, 0.08)",
              }}
            >
              <div style={{ fontSize: 18, color: Theme.colors.textMuted, marginBottom: 8 }}>
                Mainland US
              </div>
              <div
                style={{
                  fontSize: 48,
                  fontWeight: 900,
                  color: Theme.colors.textSecondary,
                }}
              >
                $0.14
              </div>
              <div style={{ fontSize: 16, color: Theme.colors.textMuted, marginTop: 4 }}>
                per kWh (Cheap Coal/Gas)
              </div>
            </div>

            {/* Island Grid Card (Spikes up!) */}
            <div
              style={{
                flex: 1.2,
                transform: `scale(${islandCardScale})`,
                transformOrigin: "center center",
                background: "linear-gradient(145deg, rgba(239, 68, 68, 0.18) 0%, rgba(15, 23, 42, 0.9) 100%)",
                borderRadius: 18,
                padding: "20px 24px",
                border: `2px solid ${Theme.colors.rose}`,
                boxShadow: "0 10px 30px rgba(239, 68, 68, 0.3)",
              }}
            >
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  fontSize: 18,
                  color: Theme.colors.rose,
                  fontWeight: 700,
                  marginBottom: 8,
                }}
              >
                <span>Caribbean Island</span>
                <span style={{ fontSize: 14, background: Theme.colors.rose, color: "#fff", padding: "2px 8px", borderRadius: 8 }}>
                  3.0X HIGHER
                </span>
              </div>
              <div
                style={{
                  fontSize: 52,
                  fontWeight: 900,
                  color: "#FFFFFF",
                }}
              >
                <NumberTicker
                  from={0.14}
                  to={0.42}
                  prefix="$"
                  startFrame={15}
                  durationFrames={40}
                  decimals={2}
                  style={{ color: "#FFFFFF" }}
                />
                <span style={{ fontSize: 26, fontWeight: 700, color: Theme.colors.rose }}>+</span>
              </div>
              <div style={{ fontSize: 16, color: "#FDA4AF", marginTop: 4 }}>
                per kWh (Diesel Surcharge)
              </div>
            </div>
          </div>

          {/* Surcharge Progress Bar */}
          <div
            style={{
              background: "rgba(0, 0, 0, 0.5)",
              borderRadius: 16,
              padding: "18px 22px",
              border: "1px solid rgba(255, 255, 255, 0.08)",
            }}
          >
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                fontSize: 18,
                fontWeight: 700,
                marginBottom: 10,
              }}
            >
              <span style={{ color: "#FFFFFF" }}>AC Share of Monthly Electric Bill</span>
              <span style={{ color: Theme.colors.cyan }}>{barProgress.toFixed(0)}% OF TOTAL BILL</span>
            </div>
            
            {/* Visual Bar Track */}
            <div
              style={{
                width: "100%",
                height: 18,
                background: "rgba(255, 255, 255, 0.1)",
                borderRadius: 9,
                overflow: "hidden",
                position: "relative",
              }}
            >
              <div
                style={{
                  width: `${barProgress}%`,
                  height: "100%",
                  background: "linear-gradient(90deg, #00F2FE 0%, #EF4444 100%)",
                  borderRadius: 9,
                  boxShadow: "0 0 16px rgba(0, 242, 254, 0.6)",
                }}
              />
            </div>
            <div style={{ fontSize: 15, color: Theme.colors.textMuted, marginTop: 10 }}>
              Running 2 mini-splits on the island grid = $350 – $600/month pure fuel burn.
            </div>
          </div>
        </SpringCard>
      </div>
    </div>
  );
};
