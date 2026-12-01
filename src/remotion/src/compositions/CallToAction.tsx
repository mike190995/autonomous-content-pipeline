import React from "react";
import { spring, useCurrentFrame, useVideoConfig } from "remotion";
import { Theme } from "../components/Theme";
import { SpringCard } from "../components/SpringCard";

export const CallToAction: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const iconScale = spring({
    frame: Math.max(0, frame - 8),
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
      {/* Lower-third CTA pill pinned above subtitles (Y: 1360 - 1620) */}
      <div style={{ position: "absolute", top: 1400, left: 70, width: 940 }}>
        <SpringCard
          delay={0}
          tiltX={-4}
          tiltY={0}
          glowColor={Theme.colors.emeraldGlow}
          borderColor={Theme.colors.borderEmerald}
          style={{ padding: "24px 32px" }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 20 }}>
            {/* Pulsing Action Check / Chat Bubble Icon */}
            <div
              style={{
                transform: `scale(${iconScale})`,
                width: 56,
                height: 56,
                borderRadius: 28,
                background: "linear-gradient(135deg, #10B981 0%, #059669 100%)",
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                fontSize: 26,
                fontWeight: 900,
                color: "#FFFFFF",
                boxShadow: "0 6px 18px rgba(16, 185, 129, 0.45)",
                flexShrink: 0,
              }}
            >
              ✓
            </div>

            <div style={{ flex: 1 }}>
              <div
                style={{
                  fontSize: 26,
                  fontWeight: 900,
                  color: "#FFFFFF",
                  letterSpacing: "-0.01em",
                }}
              >
                DROP YOUR BILL & ISLAND BELOW
              </div>
              <div
                style={{
                  fontSize: 18,
                  fontWeight: 600,
                  color: Theme.colors.cyan,
                  marginTop: 4,
                  textShadow: "0 0 10px rgba(0, 242, 254, 0.3)",
                }}
              >
                I will calculate your exact Solar AC payback time (14 – 18 mos)
              </div>
            </div>
          </div>
        </SpringCard>
      </div>
    </div>
  );
};
