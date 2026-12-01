import React from "react";
import { spring, useCurrentFrame, useVideoConfig } from "remotion";
import { Theme } from "./Theme";

interface DoubleBezelChassisProps {
  delay?: number;
  tiltX?: number;
  tiltY?: number;
  accentGlow?: string;
  accentBorder?: string;
  tag?: string;
  referenceCode?: string;
  children: React.ReactNode;
  style?: React.CSSProperties;
}

export const DoubleBezelChassis: React.FC<DoubleBezelChassisProps> = ({
  delay = 0,
  tiltX = 2,
  tiltY = -3,
  accentGlow = Theme.colors.vermillionGlow,
  accentBorder = Theme.colors.borderMedium,
  tag,
  referenceCode,
  children,
  style,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const adjustedFrame = Math.max(0, frame - delay);

  // Heavy, cinematic spring entrance
  const scale = spring({
    frame: adjustedFrame,
    fps,
    config: Theme.springs.heavy,
  });

  const translateY = spring({
    frame: adjustedFrame,
    fps,
    from: 40,
    to: 0,
    config: Theme.springs.snappy,
  });

  const opacity = Math.min(1, Math.max(0, adjustedFrame / 12));

  // Subtle natural floating wave after settling
  const settleProgress = Math.min(1, Math.max(0, (adjustedFrame - 25) / 35));
  const floatY = Math.sin((frame + delay * 4) * 0.04) * 4 * settleProgress;

  return (
    <div
      style={{
        opacity,
        transform: `
          perspective(1400px)
          translate3d(0, ${translateY + floatY}px, 0)
          rotateX(${tiltX}deg)
          rotateY(${tiltY}deg)
          scale(${scale})
        `,
        transformStyle: "preserve-3d",
        position: "relative",
        // Outer Machined Shell (Doppelrand)
        background: `linear-gradient(175deg, ${Theme.colors.chassisOuter} 0%, #050608 100%)`,
        borderRadius: 28,
        padding: "8px", // Concentric gap between outer shell and inner core
        border: `1px solid ${accentBorder}`,
        boxShadow: `0 35px 80px -20px rgba(0, 0, 0, 0.95), 0 0 45px ${accentGlow}`,
        ...style,
      }}
    >
      {/* Corner Registration Crosshairs (Swiss Industrial Telemetry) */}
      <span style={{ position: "absolute", top: 12, left: 14, fontSize: 13, color: Theme.colors.textFaint, fontFamily: Theme.fonts.mono }}>+</span>
      <span style={{ position: "absolute", top: 12, right: 14, fontSize: 13, color: Theme.colors.textFaint, fontFamily: Theme.fonts.mono }}>+</span>
      <span style={{ position: "absolute", bottom: 12, left: 14, fontSize: 13, color: Theme.colors.textFaint, fontFamily: Theme.fonts.mono }}>+</span>
      <span style={{ position: "absolute", bottom: 12, right: 14, fontSize: 13, color: Theme.colors.textFaint, fontFamily: Theme.fonts.mono }}>+</span>

      {/* Inner Precision Core Display */}
      <div
        style={{
          background: `linear-gradient(180deg, ${Theme.colors.chassisInner} 0%, #0A0C12 100%)`,
          borderRadius: 22,
          padding: "28px 32px",
          border: `1px solid ${Theme.colors.borderHairline}`,
          boxShadow: Theme.shadows.subtleInner,
          position: "relative",
          overflow: "hidden",
        }}
      >
        {/* Subtle Technical Mesh / Grid Background lines */}
        <div
          style={{
            position: "absolute",
            inset: 0,
            backgroundImage: `
              linear-gradient(to right, rgba(255, 255, 255, 0.02) 1px, transparent 1px),
              linear-gradient(to bottom, rgba(255, 255, 255, 0.02) 1px, transparent 1px)
            `,
            backgroundSize: "40px 40px",
            pointerEvents: "none",
            opacity: 0.6,
          }}
        />

        {/* Optional Technical Header Bar */}
        {(tag || referenceCode) && (
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              marginBottom: 20,
              paddingBottom: 14,
              borderBottom: `1px solid ${Theme.colors.divider}`,
              position: "relative",
              zIndex: 2,
            }}
          >
            {tag && (
              <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                <span
                  style={{
                    display: "inline-block",
                    width: 7,
                    height: 7,
                    borderRadius: "50%",
                    background: Theme.colors.vermillion,
                    boxShadow: `0 0 8px ${Theme.colors.vermillion}`,
                  }}
                />
                <span
                  style={{
                    fontFamily: Theme.fonts.mono,
                    fontSize: 13,
                    fontWeight: 700,
                    letterSpacing: "0.14em",
                    textTransform: "uppercase",
                    color: Theme.colors.vermillion,
                  }}
                >
                  {tag}
                </span>
              </div>
            )}
            {referenceCode && (
              <span
                style={{
                  fontFamily: Theme.fonts.mono,
                  fontSize: 12,
                  letterSpacing: "0.10em",
                  color: Theme.colors.textMuted,
                  textTransform: "uppercase",
                }}
              >
                {referenceCode}
              </span>
            )}
          </div>
        )}

        <div style={{ position: "relative", zIndex: 2 }}>{children}</div>
      </div>
    </div>
  );
};
