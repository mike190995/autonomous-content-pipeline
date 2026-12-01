import React from "react";
import { interpolate, useCurrentFrame, Easing } from "remotion";

interface NumberTickerProps {
  from: number;
  to: number;
  prefix?: string;
  suffix?: string;
  startFrame?: number;
  durationFrames?: number;
  decimals?: number;
  style?: React.CSSProperties;
}

export const NumberTicker: React.FC<NumberTickerProps> = ({
  from,
  to,
  prefix = "",
  suffix = "",
  startFrame = 0,
  durationFrames = 45,
  decimals = 2,
  style,
}) => {
  const frame = useCurrentFrame();

  const currentVal = interpolate(
    frame,
    [startFrame, startFrame + durationFrames],
    [from, to],
    {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
      easing: Easing.out(Easing.cubic),
    }
  );

  return (
    <span
      style={{
        fontVariantNumeric: "tabular-nums",
        letterSpacing: "-0.02em",
        ...style,
      }}
    >
      {prefix}
      {currentVal.toFixed(decimals)}
      {suffix}
    </span>
  );
};
