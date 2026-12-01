import React from "react";
import { spring, useCurrentFrame, useVideoConfig } from "remotion";
import { Theme } from "../components/Theme";
import { SpringCard } from "../components/SpringCard";
import { ElectricWire } from "../components/ElectricWire";

export const DCSchematicFlow: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // Staggered step entrances
  const step1Scale = spring({ frame: Math.max(0, frame - 5), fps, config: Theme.springs.snappy });
  const step2Scale = spring({ frame: Math.max(0, frame - 20), fps, config: Theme.springs.snappy });
  const step3Scale = spring({ frame: Math.max(0, frame - 35), fps, config: Theme.springs.snappy });
  const bannerScale = spring({ frame: Math.max(0, frame - 50), fps, config: Theme.springs.bouncy });

  return (
    <div
      style={{
        width: 1080,
        height: 1920,
        position: "relative",
        background: "transparent",
      }}
    >
      {/* Upper-Middle Card (Safe Y: 120 - 1120, avoiding lower right PiP at 1220) */}
      <div style={{ position: "absolute", top: 140, left: 70, width: 940 }}>
        <SpringCard
          delay={0}
          tiltX={3}
          tiltY={-4}
          glowColor={Theme.colors.cyanGlow}
          borderColor={Theme.colors.borderCyan}
          style={{ padding: "28px 32px" }}
        >
          {/* Top Label */}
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
                color: Theme.colors.cyan,
                letterSpacing: "0.08em",
                textTransform: "uppercase",
              }}
            >
              Direct DC Architecture
            </span>
            <span
              style={{
                fontSize: 16,
                fontWeight: 700,
                background: "rgba(0, 242, 254, 0.15)",
                color: Theme.colors.cyan,
                padding: "4px 12px",
                borderRadius: 10,
                border: "1px solid rgba(0, 242, 254, 0.3)",
              }}
            >
              HIGH VOLTAGE DC (80V - 380V)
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
            How Solar Direct AC Works (Zero Battery)
          </h2>

          {/* Vertical Schematic Flow Container */}
          <div style={{ position: "relative", display: "flex", flexDirection: "column", gap: 16 }}>
            {/* Animated Electric Wire Connecting Step 1 to Step 2 */}
            <div style={{ position: "absolute", left: 32, top: 75, height: 45, width: 20 }}>
              <ElectricWire startX={10} startY={0} endX={10} endY={40} speed={12} color={Theme.colors.cyan} lineWidth={5} />
            </div>

            {/* Animated Electric Wire Connecting Step 2 to Step 3 */}
            <div style={{ position: "absolute", left: 32, top: 195, height: 45, width: 20 }}>
              <ElectricWire startX={10} startY={0} endX={10} endY={40} speed={12} color={Theme.colors.cyan} lineWidth={5} />
            </div>

            {/* Step 1: Solar Panels */}
            <div
              style={{
                transform: `scale(${step1Scale})`,
                transformOrigin: "left center",
                display: "flex",
                alignItems: "center",
                gap: 20,
                background: "rgba(255, 255, 255, 0.04)",
                padding: "16px 20px",
                borderRadius: 16,
                border: "1px solid rgba(255, 255, 255, 0.08)",
              }}
            >
              <div
                style={{
                  width: 44,
                  height: 44,
                  borderRadius: 22,
                  background: "linear-gradient(135deg, #F59E0B 0%, #D97706 100%)",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  fontSize: 20,
                  fontWeight: 900,
                  color: "#FFFFFF",
                  boxShadow: "0 4px 12px rgba(245, 158, 11, 0.4)",
                  flexShrink: 0,
                }}
              >
                1
              </div>
              <div>
                <div style={{ fontSize: 20, fontWeight: 700, color: "#FFFFFF" }}>
                  3 to 4 High-Efficiency Solar Panels
                </div>
                <div style={{ fontSize: 15, color: Theme.colors.textMuted, marginTop: 2 }}>
                  Generates 1,200W – 1,600W direct high-voltage DC (Peak sun at noon = max cooling)
                </div>
              </div>
            </div>

            {/* Step 2: Direct MC4 Lines */}
            <div
              style={{
                transform: `scale(${step2Scale})`,
                transformOrigin: "left center",
                display: "flex",
                alignItems: "center",
                gap: 20,
                background: "rgba(0, 242, 254, 0.06)",
                padding: "16px 20px",
                borderRadius: 16,
                border: "1px solid rgba(0, 242, 254, 0.25)",
              }}
            >
              <div
                style={{
                  width: 44,
                  height: 44,
                  borderRadius: 22,
                  background: "linear-gradient(135deg, #00F2FE 0%, #0284C7 100%)",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  fontSize: 20,
                  fontWeight: 900,
                  color: "#0A0E1A",
                  boxShadow: "0 4px 12px rgba(0, 242, 254, 0.4)",
                  flexShrink: 0,
                }}
              >
                2
              </div>
              <div>
                <div style={{ fontSize: 20, fontWeight: 700, color: "#FFFFFF" }}>
                  Direct MC4 Lines to Outdoor Condenser
                </div>
                <div style={{ fontSize: 15, color: Theme.colors.cyan, marginTop: 2 }}>
                  Zero bulky inverters, zero complex battery wiring, zero double-conversion loss
                </div>
              </div>
            </div>

            {/* Step 3: Variable-Speed DC Compressor */}
            <div
              style={{
                transform: `scale(${step3Scale})`,
                transformOrigin: "left center",
                display: "flex",
                alignItems: "center",
                gap: 20,
                background: "rgba(16, 185, 129, 0.06)",
                padding: "16px 20px",
                borderRadius: 16,
                border: "1px solid rgba(16, 185, 129, 0.25)",
              }}
            >
              <div
                style={{
                  width: 44,
                  height: 44,
                  borderRadius: 22,
                  background: "linear-gradient(135deg, #10B981 0%, #059669 100%)",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  fontSize: 20,
                  fontWeight: 900,
                  color: "#FFFFFF",
                  boxShadow: "0 4px 12px rgba(16, 185, 129, 0.4)",
                  flexShrink: 0,
                }}
              >
                3
              </div>
              <div>
                <div style={{ fontSize: 20, fontWeight: 700, color: "#FFFFFF" }}>
                  Variable-Speed DC Inverter Compressor
                </div>
                <div style={{ fontSize: 15, color: Theme.colors.textMuted, marginTop: 2 }}>
                  Compressor speed ramps with solar irradiance (100% free daytime island cooling)
                </div>
              </div>
            </div>

            {/* Bottom Breakthrough Banner */}
            <div
              style={{
                transform: `scale(${bannerScale})`,
                transformOrigin: "center center",
                background: "linear-gradient(90deg, #10B981 0%, #059669 100%)",
                borderRadius: 16,
                padding: "16px 24px",
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                boxShadow: "0 8px 24px rgba(16, 185, 129, 0.35)",
                marginTop: 8,
              }}
            >
              <div>
                <div style={{ fontSize: 18, fontWeight: 900, color: "#FFFFFF" }}>
                  100% INDEPENDENT OF $25,000 BATTERIES
                </div>
                <div style={{ fontSize: 14, color: "rgba(255, 255, 255, 0.85)", marginTop: 2 }}>
                  Standard 110V/220V plug sips grid backup only after sundown
                </div>
              </div>
              <div
                style={{
                  background: "rgba(255, 255, 255, 0.2)",
                  padding: "6px 14px",
                  borderRadius: 10,
                  fontSize: 14,
                  fontWeight: 800,
                  color: "#FFFFFF",
                }}
              >
                PROVEN
              </div>
            </div>
          </div>
        </SpringCard>
      </div>
    </div>
  );
};
