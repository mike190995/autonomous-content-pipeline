import React from "react";
import { spring, useCurrentFrame, useVideoConfig } from "remotion";
import { Theme } from "../components/Theme";
import { DoubleBezelChassis } from "../components/DoubleBezelChassis";
import { NumberTicker } from "../components/NumberTicker";
import { SegmentedGauge } from "../components/SegmentedGauge";

export const RateComparisonV2: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // Entrance timing choreography
  const mainlandScale = spring({
    frame: Math.max(0, frame - 8),
    fps,
    config: Theme.springs.snappy,
  });

  const islandCardSpring = spring({
    frame: Math.max(0, frame - 16),
    fps,
    config: Theme.springs.heavy,
  });

  const itemizationOpacity = Math.min(1, Math.max(0, (frame - 38) / 14));

  return (
    <div
      style={{
        width: 1080,
        height: 1920,
        position: "relative",
        background: "transparent",
      }}
    >
      {/* 
        Bounded Placement: Y = 160 to 1160 (leaves lower 40% open for talking-head PiP bubble & acoustic subtitles)
      */}
      <div style={{ position: "absolute", top: 180, left: 60, width: 960 }}>
        <DoubleBezelChassis
          delay={0}
          tiltX={2.5}
          tiltY={-3.5}
          accentGlow={Theme.colors.vermillionGlow}
          accentBorder="rgba(255, 59, 48, 0.35)"
          tag="FORENSIC UTILITY AUDIT"
          referenceCode="JPS // LUMA // BL&P • REF: FPA-2026"
        >
          {/* Headline with tight Swiss tracking and compressed leading */}
          <h2
            style={{
              fontFamily: Theme.fonts.display,
              fontSize: 44,
              fontWeight: 800,
              lineHeight: 1.15,
              letterSpacing: "-0.03em",
              margin: "0 0 26px 0",
              color: Theme.colors.textPrimary,
            }}
          >
            The Island Electricity Monopoly Trap
          </h2>

          {/* Asymmetrical Comparison Matrix (32% Baseline vs 68% Island Disruption) */}
          <div
            style={{
              display: "flex",
              alignItems: "stretch",
              gap: 16,
              marginBottom: 24,
            }}
          >
            {/* Left: Mainland US Baseline Anchor */}
            <div
              style={{
                flex: "0 0 34%",
                background: "rgba(255, 255, 255, 0.025)",
                borderRadius: 16,
                padding: "20px 20px",
                border: `1px solid ${Theme.colors.borderHairline}`,
                display: "flex",
                flexDirection: "column",
                justifyContent: "space-between",
                transform: `scale(${mainlandScale})`,
                transformOrigin: "left center",
              }}
            >
              <div>
                <div
                  style={{
                    fontFamily: Theme.fonts.mono,
                    fontSize: 12,
                    fontWeight: 700,
                    letterSpacing: "0.10em",
                    color: Theme.colors.textMuted,
                    textTransform: "uppercase",
                    marginBottom: 10,
                  }}
                >
                  Mainland US
                </div>
                <div
                  style={{
                    fontFamily: Theme.fonts.display,
                    fontSize: 54,
                    fontWeight: 800,
                    color: Theme.colors.textSecondary,
                    lineHeight: 1,
                    letterSpacing: "-0.04em",
                  }}
                >
                  $0.14
                </div>
              </div>

              <div
                style={{
                  fontFamily: Theme.fonts.mono,
                  fontSize: 11.5,
                  color: Theme.colors.textFaint,
                  marginTop: 14,
                  lineHeight: 1.35,
                }}
              >
                per kWh avg
                <br />
                (Hydro / Gas / Coal)
              </div>
            </div>

            {/* Right: Caribbean Island Grid (The Tariff Trap) */}
            <div
              style={{
                flex: 1,
                background: "linear-gradient(160deg, rgba(255, 59, 48, 0.08) 0%, rgba(13, 15, 21, 0.85) 100%)",
                borderRadius: 18,
                padding: "20px 24px",
                border: "1px solid rgba(255, 59, 48, 0.40)",
                boxShadow: Theme.shadows.vermillionImpact,
                transform: `scale(${islandCardSpring})`,
                transformOrigin: "right center",
              }}
            >
              {/* Card Subheader with 3.0X Multiplier Badge */}
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  marginBottom: 10,
                }}
              >
                <span
                  style={{
                    fontFamily: Theme.fonts.mono,
                    fontSize: 12,
                    fontWeight: 700,
                    letterSpacing: "0.10em",
                    color: Theme.colors.vermillion,
                    textTransform: "uppercase",
                  }}
                >
                  Caribbean Island Grid
                </span>
                <span
                  style={{
                    fontFamily: Theme.fonts.mono,
                    fontSize: 11,
                    fontWeight: 800,
                    background: Theme.colors.vermillion,
                    color: "#FFFFFF",
                    padding: "3px 9px",
                    borderRadius: 6,
                    letterSpacing: "0.06em",
                  }}
                >
                  ▲ 300% SPIKE
                </span>
              </div>

              {/* Massive Tabular Number Display */}
              <div
                style={{
                  fontFamily: Theme.fonts.display,
                  fontSize: 62,
                  fontWeight: 900,
                  color: "#FFFFFF",
                  lineHeight: 1,
                  letterSpacing: "-0.04em",
                  marginBottom: 14,
                }}
              >
                <NumberTicker
                  from={0.14}
                  to={0.42}
                  prefix="$"
                  startFrame={18}
                  durationFrames={36}
                  decimals={2}
                  style={{ color: "#FFFFFF" }}
                />
                <span
                  style={{
                    fontSize: 34,
                    fontWeight: 700,
                    color: Theme.colors.vermillion,
                    marginLeft: 2,
                  }}
                >
                  +
                </span>
                <span
                  style={{
                    fontFamily: Theme.fonts.mono,
                    fontSize: 16,
                    fontWeight: 500,
                    color: Theme.colors.textMuted,
                    marginLeft: 8,
                  }}
                >
                  / kWh
                </span>
              </div>

              {/* Forensic Itemized Ledger (Anatomy of the Surcharge) */}
              <div
                style={{
                  opacity: itemizationOpacity,
                  background: "rgba(0, 0, 0, 0.45)",
                  borderRadius: 10,
                  padding: "10px 14px",
                  border: `1px solid ${Theme.colors.divider}`,
                  fontFamily: Theme.fonts.mono,
                  fontSize: 12,
                  lineHeight: 1.5,
                }}
              >
                <div
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    color: Theme.colors.textMuted,
                  }}
                >
                  <span>Base Energy Tariff:</span>
                  <span style={{ color: Theme.colors.textSecondary }}>16.2¢ / kWh</span>
                </div>
                <div
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    color: Theme.colors.vermillion,
                    fontWeight: 700,
                    borderTop: `1px solid ${Theme.colors.divider}`,
                    paddingTop: 4,
                    marginTop: 4,
                  }}
                >
                  <span>Fuel Surcharge (FPA):</span>
                  <span>+25.8¢ / kWh</span>
                </div>
              </div>
            </div>
          </div>

          {/* Segmented AC Energy Load Telemetry */}
          <SegmentedGauge
            totalSegments={10}
            activeTarget={7}
            startFrame={50}
            label="AC Compressor Load on Utility Bill"
          />

          {/* Direct Financial Footnote */}
          <div
            style={{
              display: "flex",
              alignItems: "center",
              gap: 10,
              marginTop: 18,
              paddingTop: 14,
              borderTop: `1px solid ${Theme.colors.divider}`,
            }}
          >
            <span
              style={{
                fontFamily: Theme.fonts.mono,
                fontSize: 14,
                color: Theme.colors.vermillion,
                fontWeight: 800,
              }}
            >
              ⚠
            </span>
            <span
              style={{
                fontFamily: Theme.fonts.mono,
                fontSize: 12,
                color: Theme.colors.textSecondary,
                lineHeight: 1.4,
              }}
            >
              Running daytime mini-splits on the island grid burns{" "}
              <strong style={{ color: "#FFFFFF" }}>$350 – $600/month</strong> in pure fuel surcharges.
            </span>
          </div>
        </DoubleBezelChassis>
      </div>
    </div>
  );
};
