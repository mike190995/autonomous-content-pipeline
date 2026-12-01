import React from "react";
import { spring, useCurrentFrame, useVideoConfig } from "remotion";
import { Theme } from "../components/Theme";
import { SpringCard } from "../components/SpringCard";

export const AutonomyChecklist: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const items = [
    {
      title: "ZERO GRID BACKFEED",
      desc: "Hardware cannot push power into utility lines — zero legal red tape.",
      color: Theme.colors.cyan,
      delay: 5,
    },
    {
      title: "NO UTILITY APPROVAL",
      desc: "Skip T&TEC / JPS / LUMA 12-month interconnection inspection queues.",
      color: Theme.colors.emerald,
      delay: 18,
    },
    {
      title: "UNDER $1,800 HARDWARE",
      desc: "Fraction of a $25,000 whole-house battery backup system.",
      color: Theme.colors.gold,
      delay: 32,
    },
    {
      title: "14 TO 18 MONTH ROI",
      desc: "Avoided $0.42/kWh electricity bills pay off the entire unit in under 2 years.",
      color: Theme.colors.emerald,
      delay: 46,
    },
  ];

  return (
    <div
      style={{
        width: 1080,
        height: 1920,
        position: "relative",
        background: "transparent",
      }}
    >
      <div style={{ position: "absolute", top: 160, left: 70, width: 940 }}>
        <SpringCard
          delay={0}
          tiltX={4}
          tiltY={-4}
          glowColor={Theme.colors.emeraldGlow}
          borderColor={Theme.colors.borderEmerald}
          style={{ padding: "28px 32px" }}
        >
          {/* Header */}
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              marginBottom: 16,
            }}
          >
            <span
              style={{
                fontSize: 18,
                fontWeight: 800,
                color: Theme.colors.emerald,
                letterSpacing: "0.08em",
                textTransform: "uppercase",
              }}
            >
              Regulatory & Financial Autonomy
            </span>
            <span
              style={{
                fontSize: 16,
                fontWeight: 700,
                color: Theme.colors.textMuted,
              }}
            >
              LEGAL LOOPHOLE
            </span>
          </div>

          <h2
            style={{
              fontSize: 36,
              fontWeight: 800,
              lineHeight: 1.2,
              margin: "0 0 24px 0",
              color: "#FFFFFF",
            }}
          >
            Why This Crushes Traditional Solar
          </h2>

          {/* Checklist Items */}
          <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
            {items.map((item, idx) => {
              const itemScale = spring({
                frame: Math.max(0, frame - item.delay),
                fps,
                config: Theme.springs.snappy,
              });

              return (
                <div
                  key={idx}
                  style={{
                    transform: `scale(${itemScale})`,
                    transformOrigin: "left center",
                    display: "flex",
                    alignItems: "center",
                    gap: 18,
                    background: "rgba(255, 255, 255, 0.04)",
                    padding: "16px 20px",
                    borderRadius: 16,
                    border: "1px solid rgba(255, 255, 255, 0.08)",
                  }}
                >
                  <div
                    style={{
                      width: 38,
                      height: 38,
                      borderRadius: 19,
                      background: item.color,
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "center",
                      fontSize: 20,
                      fontWeight: 900,
                      color: "#0A0E1A",
                      boxShadow: `0 4px 14px ${item.color}55`,
                      flexShrink: 0,
                    }}
                  >
                    ✓
                  </div>
                  <div>
                    <div style={{ fontSize: 20, fontWeight: 800, color: "#FFFFFF" }}>
                      {item.title}
                    </div>
                    <div style={{ fontSize: 15, color: Theme.colors.textMuted, marginTop: 2 }}>
                      {item.desc}
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </SpringCard>
      </div>
    </div>
  );
};
