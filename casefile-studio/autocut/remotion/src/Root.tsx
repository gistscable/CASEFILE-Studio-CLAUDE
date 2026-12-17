import { Composition } from "remotion";
import { MyComposition } from "./Composition";
import timeline from "../data/timeline.json";
import renderSettings from "../data/render-settings.json";

const FPS = 30;

/*
 * Casefile: the frame size comes from render-settings.json, so the same
 * project renders 16:9 (1920x1080, the default and the desktop app's only
 * size) or 9:16 (1080x1920). Anything else falls back to 1920x1080.
 */
const getSize = () => {
  const settings = renderSettings as {
    width?: unknown;
    height?: unknown;
  };

  if (
    settings.width === 1080 &&
    settings.height === 1920
  ) {
    return { width: 1080, height: 1920 };
  }

  return { width: 1920, height: 1080 };
};

const getDuration = () => {
  if (!Array.isArray(timeline) || timeline.length === 0) {
    return FPS;
  }

  const lastItem = timeline[timeline.length - 1];

  if (
    typeof lastItem.end !== "number" ||
    !Number.isFinite(lastItem.end)
  ) {
    return FPS;
  }

  return Math.max(1, Math.ceil(lastItem.end * FPS));
};

export const RemotionRoot = () => {
  return (
    <Composition
      id="MyComp"
      component={MyComposition}
      durationInFrames={getDuration()}
      fps={FPS}
      width={getSize().width}
      height={getSize().height}
      defaultProps={{
        hasAudio: false,
      }}
    />
  );
};
