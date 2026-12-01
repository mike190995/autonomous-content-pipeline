import React from "react";
import { spring, useCurrentFrame, useVideoConfig } from "remotion";
import { Theme } from "./Theme";

interface SpringCardProps {
  delay?: number;
  tiltX?: number;
  tiltY?: number;
  glowColor?: string;
  borderColor?: string;
  children: React.ReactNode;
  style?: React.CSSProperties;
}

export const SpringCard: React.FC<SpringCardProps> = ({
  delay = 0,
  tiltX = 0,
  tiltY = 0,
  glowColor = Theme.colors.cyanGlow,
  borderColor = Theme.colors.borderCyan,
  children,
  style,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const adjustedFrame = Math.max(0, frame - delay);

  // Elastic spring entrance with subtle overshoot
  const scale = spring({
    frame: adjustedFrame,
    fps,
    config: Theme.springs.snappy,
  });

  const opacity = Math.min(1, Math.max(0, adjustedFrame / 10));

  // Dynamic subtle floating wave after settling
  const settleProgress = Math.min(1, Math.max(0, (adjustedFrame - 20) / 30));
  const floatY = Math.sin((frame + delay * 5) * 0.05) * 6 * settleProgress;

  return (
    <div
      style={{
        opacity,
        transform: `
          perspective(1200px)
          translate3d(0, ${floatY}px, 0)
          rotateX(${tiltX}deg)
          rotateY(${tiltY}deg)
          scale(${scale})
        `,
        transformStyle: "preserve-3d",
        background: Theme.colors.cardBg,
        borderRadius: 24,
        border: `2px solid ${borderColor}`,
        boxShadow: `0 25px 50px -12px rgba(0, 0, 0, 0.75), 0 0 35px ${glowColor}`,
        backdropFilter: "blur(24px)",
        WebkitBackdropFilter: "blur(24px)",
        padding: "32px 36px",
        color: Theme.colors.textWhite,
        fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, sans-serif',
        ...style,
      }}
    >
      {children}
    </div>
  );
};
