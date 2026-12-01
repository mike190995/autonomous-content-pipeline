import React from "react";
import { spring, useCurrentFrame, useVideoConfig } from "remotion";
import { Theme } from "../components/Theme";
import { SpringCard } from "../components/SpringCard";

export const HookHeader: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const badgeScale = spring({
    frame: Math.max(0, frame - 5),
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
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
      }}
    >
      {/* Top Banner Container */}
      <div style={{ position: "absolute", top: 120, width: 940 }}>
        <SpringCard
          delay={0}
          tiltX={4}
          tiltY={0}
          glowColor="rgba(239, 68, 68, 0.25)"
          borderColor={Theme.colors.borderRose}
          style={{ padding: "28px 32px" }}
        >
          {/* Top Pill Badge */}
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              marginBottom: 16,
            }}
          >
            <div
              style={{
                transform: `scale(${badgeScale})`,
                transformOrigin: "left center",
                background: "linear-gradient(90deg, #EF4444 0%, #DC2626 100%)",
                padding: "6px 16px",
                borderRadius: 12,
                fontSize: 20,
                fontWeight: 800,
                letterSpacing: "0.08em",
                color: "#FFFFFF",
                boxShadow: "0 4px 14px rgba(239, 68, 68, 0.4)",
              }}
            >
              ISLAND ALERT
            </div>
            <div
              style={{
                color: Theme.colors.textMuted,
                fontSize: 18,
                fontWeight: 600,
                letterSpacing: "0.05em",
              }}
            >
              CARIBBEAN ENERGY TRAP
            </div>
          </div>

          {/* Main Title */}
          <h1
            style={{
              fontSize: 48,
              fontWeight: 900,
              lineHeight: 1.15,
              margin: "0 0 12px 0",
              letterSpacing: "-0.01em",
              color: "#FFFFFF",
            }}
          >
            THE $400/MO ISLAND AC TRAP
          </h1>

          {/* Subtitle with Glowing Cyan Accent */}
          <div
            style={{
              display: "flex",
              alignItems: "center",
              gap: 12,
              fontSize: 24,
              fontWeight: 700,
              color: Theme.colors.cyan,
              textShadow: "0 0 12px rgba(0, 242, 254, 0.4)",
            }}
          >
            <span>SOLAR DIRECT AC</span>
            <span style={{ color: "rgba(255, 255, 255, 0.3)" }}>•</span>
            <span style={{ color: Theme.colors.emerald }}>ZERO BATTERIES NEEDED</span>
          </div>
        </SpringCard>
      </div>
    </div>
  );
};
