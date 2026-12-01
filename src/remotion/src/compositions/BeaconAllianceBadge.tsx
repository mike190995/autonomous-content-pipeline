import React from "react";
import { spring, useCurrentFrame, useVideoConfig } from "remotion";
import { Theme } from "../components/Theme";

export const BeaconAllianceBadge: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // Entrance spring
  const scale = spring({
    frame,
    fps,
    config: { damping: 13, mass: 0.6, stiffness: 160 },
  });

  // Kinetic pulse on "THEY ARE FIT!"
  const punchSpring = spring({
    frame: Math.max(0, frame - 18),
    fps,
    config: { damping: 10, mass: 0.4, stiffness: 200 },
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
      <div
        style={{
          position: "absolute",
          top: 220,
          left: 100,
          right: 100,
          display: "flex",
          justifyContent: "center",
          transform: `scale(${scale})`,
          transformOrigin: "center center",
        }}
      >
        <div
          style={{
            background: "rgba(9, 10, 14, 0.92)",
            backdropFilter: "blur(24px)",
            border: "1px solid rgba(14, 165, 233, 0.45)",
            boxShadow: "0 24px 60px -15px rgba(0, 0, 0, 0.85), 0 0 25px rgba(14, 165, 233, 0.35)",
            borderRadius: 24,
            padding: "22px 36px",
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            gap: 12,
            minWidth: 580,
          }}
        >
          {/* Header row: Alliance Française */}
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              width: "100%",
            }}
          >
            <div
              style={{
                background: "#0EA5E9",
                color: "#FFFFFF",
                fontFamily: Theme.fonts.mono,
                fontSize: 12,
                fontWeight: 900,
                padding: "3px 10px",
                borderRadius: 6,
                letterSpacing: "0.10em",
                textTransform: "uppercase",
              }}
            >
              RUNNER SPOTLIGHT
            </div>
            <div
              style={{
                fontFamily: Theme.fonts.mono,
                fontSize: 12,
                color: "rgba(255, 255, 255, 0.7)",
                letterSpacing: "0.12em",
                fontWeight: 700,
              }}
            >
              ALLIANCE FRANÇAISE
            </div>
          </div>

          {/* Time & Big Callout */}
          <div
            style={{
              display: "flex",
              alignItems: "center",
              gap: 16,
              margin: "6px 0",
            }}
          >
            <div
              style={{
                fontFamily: Theme.fonts.display,
                fontSize: 54,
                fontWeight: 900,
                color: "#FFFFFF",
                letterSpacing: "-0.03em",
              }}
            >
              24:00
            </div>
            <div
              style={{
                transform: `scale(${punchSpring})`,
                transformOrigin: "center center",
                background: "#FF3B30",
                color: "#FFFFFF",
                fontFamily: Theme.fonts.display,
                fontSize: 26,
                fontWeight: 900,
                padding: "6px 16px",
                borderRadius: 12,
                letterSpacing: "0.04em",
                boxShadow: "0 0 20px rgba(255, 59, 48, 0.6)",
              }}
            >
              THEY ARE FIT! 🔥
            </div>
          </div>

          {/* Footer telemetry */}
          <div
            style={{
              fontFamily: Theme.fonts.mono,
              fontSize: 12,
              fontWeight: 700,
              color: "#94A3B8",
              letterSpacing: "0.10em",
              textTransform: "uppercase",
            }}
          >
            PACING: 4:48 MIN/KM • 5K FINISH
          </div>
        </div>
      </div>
    </div>
  );
};
