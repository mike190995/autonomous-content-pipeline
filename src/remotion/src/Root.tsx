import React from "react";
import { Composition } from "remotion";
import { HookHeader } from "./compositions/HookHeader";
import { RateComparison } from "./compositions/RateComparison";
import { RateComparisonV2 } from "./compositions/RateComparisonV2";
import { DCSchematicFlow } from "./compositions/DCSchematicFlow";
import { AutonomyChecklist } from "./compositions/AutonomyChecklist";
import { CallToAction } from "./compositions/CallToAction";
import { BeaconReviewSticker } from "./compositions/BeaconReviewSticker";
import { BeaconStopwatch } from "./compositions/BeaconStopwatch";
import { BeaconAllianceBadge } from "./compositions/BeaconAllianceBadge";
import { PrintHeader, PrintSpeedBadge, PrintKeepsakeBadge, PrintCTABadge } from "./compositions/PrintBoothCards";

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition id="HookHeader" component={HookHeader} durationInFrames={120} fps={30} width={1080} height={1920} />
      <Composition id="RateComparison" component={RateComparison} durationInFrames={150} fps={30} width={1080} height={1920} />
      <Composition id="RateComparisonV2" component={RateComparisonV2} durationInFrames={150} fps={30} width={1080} height={1920} />
      <Composition id="DCSchematicFlow" component={DCSchematicFlow} durationInFrames={180} fps={30} width={1080} height={1920} />
      <Composition id="AutonomyChecklist" component={AutonomyChecklist} durationInFrames={150} fps={30} width={1080} height={1920} />
      <Composition id="CallToAction" component={CallToAction} durationInFrames={120} fps={30} width={1080} height={1920} />
      <Composition id="BeaconReviewSticker" component={BeaconReviewSticker} durationInFrames={180} fps={30} width={1080} height={1920} />
      <Composition id="BeaconStopwatch" component={BeaconStopwatch} durationInFrames={180} fps={30} width={1080} height={1920} />
      <Composition id="BeaconAllianceBadge" component={BeaconAllianceBadge} durationInFrames={180} fps={30} width={1080} height={1920} />
      
      {/* Insta-Print Booth Comps */}
      <Composition id="PrintHeader" component={PrintHeader} durationInFrames={300} fps={30} width={1080} height={1920} />
      <Composition id="PrintSpeedBadge" component={PrintSpeedBadge} durationInFrames={150} fps={30} width={1080} height={1920} />
      <Composition id="PrintKeepsakeBadge" component={PrintKeepsakeBadge} durationInFrames={150} fps={30} width={1080} height={1920} />
      <Composition id="PrintCTABadge" component={PrintCTABadge} durationInFrames={150} fps={30} width={1080} height={1920} />
    </>
  );
};

