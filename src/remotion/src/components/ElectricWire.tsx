import React from "react";
import { useCurrentFrame } from "remotion";
import { Theme } from "./Theme";

interface ElectricWireProps {
  startX: number;
  startY: number;
  endX: number;
  endY: number;
  speed?: number;
  color?: string;
  glowColor?: string;
  lineWidth?: number;
}

export const ElectricWire: React.FC<ElectricWireProps> = ({
  startX,
  startY,
  endX,
  endY,
  speed = 10,
  color = Theme.colors.cyan,
  glowColor = Theme.colors.cyanGlow,
  lineWidth = 6,
}) => {
  const frame = useCurrentFrame();

  const pathD = `M ${startX} ${startY} L ${endX} ${endY}`;
  const dashOffset = -(frame * speed) % 80;

  return (
    <svg
      style={{
        position: "absolute",
        top: 0,
        left: 0,
        width: "100%",
        height: "100%",
        pointerEvents: "none",
        zIndex: 5,
        overflow: "visible",
      }}
    >
      <defs>
        <filter id="wire-glow" x="-20%" y="-20%" width="140%" height="140%">
          <feGaussianBlur stdDeviation="6" result="blur" />
          <feComposite in="SourceGraphic" in2="blur" operator="over" />
        </filter>
      </defs>

      {/* Base dormant copper/conduit line */}
      <path
        d={pathD}
        stroke="rgba(255, 255, 255, 0.15)"
        strokeWidth={lineWidth}
        strokeLinecap="round"
        fill="none"
      />

      {/* Energized high-voltage DC pulse stream */}
      <path
        d={pathD}
        stroke={color}
        strokeWidth={lineWidth}
        strokeDasharray="24 16"
        strokeDashoffset={dashOffset}
        strokeLinecap="round"
        fill="none"
        filter="url(#wire-glow)"
        style={{
          boxShadow: `0 0 15px ${glowColor}`,
        }}
      />
    </svg>
  );
};
