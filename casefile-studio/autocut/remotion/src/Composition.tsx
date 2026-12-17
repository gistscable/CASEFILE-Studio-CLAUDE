import React from "react";
import {
  AbsoluteFill,
  Audio,
  cancelRender,
  continueRender,
  delayRender,
  Easing,
  Img,
  Sequence,
  interpolate,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import timeline from "../data/timeline.json";
import displayCaptions from "../data/display-captions.json";
import renderSettings from "../data/render-settings.json";

const fps = 30;

type Props = {
  hasAudio?: boolean;
};

type TimelineItem = {
  image: string;
  start: number;
  end: number;
};

type DisplayCaption = {
  text: string;
  startMs: number;
  endMs: number;
};

type BackgroundTrack = {
  file: string;
  startSeconds: number;
  endSeconds: number | null;
  volume: number;
  loop: boolean;
};

const timelineItems =
  timeline as TimelineItem[];

const videoEndSeconds =
  timelineItems.length > 0
    ? timelineItems[
        timelineItems.length - 1
      ].end
    : 1;

const resolveMotion = (
  requested: string,
  index: number,
  requestedOrder: string[]
) => {
  if (requested !== "alternate") {
    return requested;
  }

  const fallbackOrder = [
    "zoom-in",
    "pan-left",
    "zoom-out",
    "pan-right",
  ];

  const motionOrder =
    Array.isArray(requestedOrder) &&
    requestedOrder.length > 0
      ? requestedOrder
      : fallbackOrder;

  return motionOrder[
    index % motionOrder.length
  ];
};

const filterForEffect = (
  effect: string
) => {
  if (effect === "cinematic") {
    return "contrast(1.08) saturate(0.9) brightness(0.94)";
  }

  if (effect === "warm") {
    return "sepia(0.16) saturate(1.12) contrast(1.03)";
  }

  if (effect === "monochrome") {
    return "grayscale(1) contrast(1.08)";
  }

  if (effect === "vivid") {
    return "saturate(1.35) contrast(1.08) brightness(1.02)";
  }

  if (effect === "cool") {
    return "sepia(0.12) hue-rotate(155deg) saturate(1.12) contrast(1.04)";
  }

  if (effect === "vintage") {
    return "sepia(0.34) saturate(0.78) contrast(0.94) brightness(0.98)";
  }

  if (effect === "dreamy") {
    return "brightness(1.07) saturate(0.86) contrast(0.9)";
  }

  if (effect === "noir") {
    return "grayscale(0.94) contrast(1.25) brightness(0.9)";
  }

  if (effect === "soft") {
    return "contrast(0.9) brightness(1.06) saturate(0.88)";
  }

  return "none";
};

const getSceneMotionTransform = ({
  index,
  localFrame,
  durationInFrames,
}: {
  index: number;
  localFrame: number;
  durationInFrames: number;
}) => {
  const progress =
    durationInFrames <= 1
      ? 0
      : interpolate(
          localFrame,
          [0, durationInFrames - 1],
          [0, 1],
          {
            easing: Easing.bezier(
              0.45,
              0,
              0.55,
              1
            ),
            extrapolateLeft: "clamp",
            extrapolateRight: "clamp",
          }
        );

  const motion = resolveMotion(
    renderSettings.visualStyle.motion,
    index,
    renderSettings.visualStyle
      .motionOrder
  );

  let scale = 1;
  let translateX = 0;
  let translateY = 0;

  const strength =
    renderSettings.visualStyle
      .motionStrength === "gentle"
      ? 0.65
      : renderSettings.visualStyle
            .motionStrength ===
          "strong"
        ? 1.45
        : 1;

  const zoomAmount = 0.09 * strength;
  const panAmount = 2.2 * strength;

  if (motion === "zoom-in") {
    scale = interpolate(
      progress,
      [0, 1],
      [1, 1 + zoomAmount]
    );
  } else if (motion === "zoom-out") {
    scale = interpolate(
      progress,
      [0, 1],
      [1 + zoomAmount, 1]
    );
  } else if (motion === "pan-left") {
    scale = 1 + 0.08 * strength;
    translateX = interpolate(
      progress,
      [0, 1],
      [panAmount, -panAmount]
    );
  } else if (motion === "pan-right") {
    scale = 1 + 0.08 * strength;
    translateX = interpolate(
      progress,
      [0, 1],
      [-panAmount, panAmount]
    );
  } else if (motion === "pan-up") {
    scale = 1 + 0.08 * strength;
    translateY = interpolate(
      progress,
      [0, 1],
      [panAmount, -panAmount]
    );
  } else if (motion === "pan-down") {
    scale = 1 + 0.08 * strength;
    translateY = interpolate(
      progress,
      [0, 1],
      [-panAmount, panAmount]
    );
  } else if (
    motion === "zoom-in-left"
  ) {
    scale = interpolate(
      progress,
      [0, 1],
      [1, 1 + zoomAmount]
    );
    translateX = interpolate(
      progress,
      [0, 1],
      [0, -1.5 * strength]
    );
  } else if (
    motion === "zoom-in-right"
  ) {
    scale = interpolate(
      progress,
      [0, 1],
      [1, 1 + zoomAmount]
    );
    translateX = interpolate(
      progress,
      [0, 1],
      [0, 1.5 * strength]
    );
  }

  return `translate(${translateX}%, ${translateY}%) scale(${scale})`;
};

const AnimatedScene: React.FC<{
  item: TimelineItem;
  index: number;
}> = ({ item, index }) => {
  const frame = useCurrentFrame();
  const durationInFrames = Math.max(
    1,
    Math.ceil(
      (item.end - item.start) * fps
    )
  );

  const requestedFadeFrames =
    Math.round(
      Number(
        renderSettings.visualStyle
          .fadeSeconds
      ) * fps
    );

  const fadeFrames = Math.min(
    requestedFadeFrames,
    Math.floor(
      durationInFrames / 3
    )
  );

  const fadeIn =
    fadeFrames > 0
      ? interpolate(
          frame,
          [0, fadeFrames],
          [0, 1],
          {
            extrapolateLeft:
              "clamp",
            extrapolateRight:
              "clamp",
          }
        )
      : 1;

  const fadeOut =
    fadeFrames > 0
      ? interpolate(
          frame,
          [
            durationInFrames -
              fadeFrames -
              1,
            durationInFrames - 1,
          ],
          [1, 0],
          {
            extrapolateLeft:
              "clamp",
            extrapolateRight:
              "clamp",
          }
        )
      : 1;

  const opacity = Math.min(
    fadeIn,
    fadeOut
  );

  return (
    <AbsoluteFill
      style={{
        overflow: "hidden",
        backgroundColor: "black",
      }}
    >
      <Img
        src={staticFile(
          `images/${item.image}`
        )}
        style={{
          width: "100%",
          height: "100%",
          objectFit: "cover",
          opacity,
          filter: filterForEffect(
            renderSettings.visualStyle
              .effect
          ),
          transform:
            getSceneMotionTransform({
              index,
              localFrame: frame,
              durationInFrames,
            }),
          transformOrigin: "center",
        }}
      />
    </AbsoluteFill>
  );
};

const TransitionImage: React.FC<{
  item: TimelineItem;
  index: number;
  localFrame: number;
  style?: React.CSSProperties;
}> = ({
  item,
  index,
  localFrame,
  style,
}) => {
  const durationInFrames = Math.max(
    1,
    Math.ceil(
      (item.end - item.start) * fps
    )
  );

  return (
    <AbsoluteFill
      style={{
        overflow: "hidden",
        ...style,
      }}
    >
      <Img
        src={staticFile(
          `images/${item.image}`
        )}
        style={{
          width: "100%",
          height: "100%",
          objectFit: "cover",
          filter: filterForEffect(
            renderSettings.visualStyle
              .effect
          ),
          transform:
            getSceneMotionTransform({
              index,
              localFrame,
              durationInFrames,
            }),
          transformOrigin: "center",
        }}
      />
    </AbsoluteFill>
  );
};

const SceneTransition: React.FC<{
  previous: TimelineItem;
  current: TimelineItem;
  previousIndex: number;
  currentIndex: number;
  overlayStartFrame: number;
  transition: string;
  durationInFrames: number;
}> = ({
  previous,
  current,
  previousIndex,
  currentIndex,
  overlayStartFrame,
  transition,
  durationInFrames,
}) => {
  const frame = useCurrentFrame();
  const globalFrame =
    overlayStartFrame + frame;
  const previousLocalFrame =
    globalFrame -
    Math.floor(previous.start * fps);
  const currentLocalFrame =
    globalFrame -
    Math.floor(current.start * fps);

  const progress = interpolate(
    frame,
    [0, durationInFrames - 1],
    [0, 1],
    {
      easing: Easing.inOut(
        Easing.cubic
      ),
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    }
  );

  let previousStyle:
    React.CSSProperties = {};
  let currentStyle:
    React.CSSProperties = {};
  let flashOpacity = 0;

  if (transition === "crossfade") {
    previousStyle.opacity =
      1 - progress;
    currentStyle.opacity = progress;
  } else if (transition === "mix") {
    previousStyle = {
      opacity: 1 - progress,
      transform: `scale(${
        1 + progress * 0.04
      })`,
    };
    currentStyle = {
      opacity: progress,
      transform: `scale(${
        0.96 + progress * 0.04
      })`,
    };
  } else if (
    transition === "black-fade"
  ) {
    previousStyle.opacity =
      progress < 0.5
        ? 1 - progress * 2
        : 0;
    currentStyle.opacity =
      progress < 0.5
        ? 0
        : (progress - 0.5) * 2;
  } else if (
    transition === "slide-left"
  ) {
    previousStyle.transform =
      `translateX(${
        -progress * 100
      }%)`;
    currentStyle.transform =
      `translateX(${
        100 - progress * 100
      }%)`;
  } else if (
    transition === "slide-right"
  ) {
    previousStyle.transform =
      `translateX(${
        progress * 100
      }%)`;
    currentStyle.transform =
      `translateX(${
        -100 + progress * 100
      }%)`;
  } else if (
    transition === "slide-up"
  ) {
    previousStyle.transform =
      `translateY(${
        -progress * 100
      }%)`;
    currentStyle.transform =
      `translateY(${
        100 - progress * 100
      }%)`;
  } else if (
    transition === "slide-down"
  ) {
    previousStyle.transform =
      `translateY(${
        progress * 100
      }%)`;
    currentStyle.transform =
      `translateY(${
        -100 + progress * 100
      }%)`;
  } else if (
    transition === "wipe-left"
  ) {
    currentStyle.clipPath =
      `inset(0 0 0 ${
        100 - progress * 100
      }%)`;
  } else if (
    transition === "wipe-right"
  ) {
    currentStyle.clipPath =
      `inset(0 ${
        100 - progress * 100
      }% 0 0)`;
  } else if (
    transition === "page-left"
  ) {
    previousStyle = {
      transform: `perspective(1800px) rotateY(${
        progress * 90
      }deg)`,
      transformOrigin: "left center",
      backfaceVisibility: "hidden",
    };
    currentStyle = {
      transform: `perspective(1800px) rotateY(${
        -90 + progress * 90
      }deg)`,
      transformOrigin: "right center",
      backfaceVisibility: "hidden",
    };
  } else if (
    transition === "page-right"
  ) {
    previousStyle = {
      transform: `perspective(1800px) rotateY(${
        -progress * 90
      }deg)`,
      transformOrigin:
        "right center",
      backfaceVisibility: "hidden",
    };
    currentStyle = {
      transform: `perspective(1800px) rotateY(${
        90 - progress * 90
      }deg)`,
      transformOrigin: "left center",
      backfaceVisibility: "hidden",
    };
  } else if (
    transition === "zoom-through"
  ) {
    previousStyle = {
      opacity: 1 - progress,
      transform: `scale(${
        1 + progress * 0.22
      })`,
    };
    currentStyle = {
      opacity: progress,
      transform: `scale(${
        0.82 + progress * 0.18
      })`,
    };
  } else if (
    transition === "blur-dissolve"
  ) {
    previousStyle = {
      opacity: 1 - progress,
      filter: `blur(${progress * 14}px)`,
    };
    currentStyle = {
      opacity: progress,
      filter: `blur(${
        (1 - progress) * 14
      }px)`,
    };
  } else if (
    transition === "white-flash"
  ) {
    previousStyle.opacity =
      progress < 0.5 ? 1 : 0;
    currentStyle.opacity =
      progress < 0.5 ? 0 : 1;
    flashOpacity =
      1 -
      Math.abs(progress - 0.5) *
        2;
  }

  return (
    <AbsoluteFill
      style={{
        overflow: "hidden",
        backgroundColor: "black",
      }}
    >
      <TransitionImage
        item={previous}
        index={previousIndex}
        localFrame={previousLocalFrame}
        style={previousStyle}
      />
      <TransitionImage
        item={current}
        index={currentIndex}
        localFrame={currentLocalFrame}
        style={currentStyle}
      />

      {transition ===
      "white-flash" ? (
        <AbsoluteFill
          style={{
            backgroundColor:
              "white",
            opacity: flashOpacity,
          }}
        />
      ) : null}
    </AbsoluteFill>
  );
};

const TransitionOverlays: React.FC =
  () => {
    const requestedTransition =
      renderSettings.visualStyle
        .transition;

    if (
      requestedTransition ===
        "none" ||
      timelineItems.length < 2
    ) {
      return null;
    }

    return (
      <>
        {timelineItems
          .slice(1)
          .map((current, index) => {
            const previous =
              timelineItems[index];

            const transitionOrder =
              renderSettings
                .visualStyle
                .transitionOrder;

            const transition =
              requestedTransition ===
              "alternate"
                ? transitionOrder[
                    index %
                      transitionOrder.length
                  ]
                : requestedTransition;

            if (
              !transition ||
              transition === "none"
            ) {
              return null;
            }

            const previousFrames =
              Math.max(
                1,
                Math.ceil(
                  (previous.end -
                    previous.start) *
                    fps
                )
              );

            const currentFrames =
              Math.max(
                1,
                Math.ceil(
                  (current.end -
                    current.start) *
                    fps
                )
              );

            const requestedFrames =
              Math.max(
                2,
                Math.round(
                  Number(
                    renderSettings
                      .visualStyle
                      .transitionSeconds
                  ) * fps
                )
              );

            const safeMaximum =
              Math.floor(
                Math.min(
                  previousFrames,
                  currentFrames
                ) * 0.8
              );

            if (safeMaximum < 2) {
              return null;
            }

            const durationInFrames =
              Math.min(
                requestedFrames,
                safeMaximum
              );

            const boundaryFrame =
              Math.floor(
                current.start * fps
              );

            const from = Math.max(
              Math.floor(
                previous.start * fps
              ),
              boundaryFrame -
                Math.floor(
                  durationInFrames / 2
                )
            );

            return (
              <Sequence
                key={`transition-${index}-${current.image}`}
                from={from}
                durationInFrames={
                  durationInFrames
                }
                premountFor={fps}
              >
                <SceneTransition
                  previous={previous}
                  current={current}
                  previousIndex={index}
                  currentIndex={index + 1}
                  overlayStartFrame={from}
                  transition={
                    transition
                  }
                  durationInFrames={
                    durationInFrames
                  }
                />
              </Sequence>
            );
          })}
      </>
    );
  };

const CustomFontLoader: React.FC =
  () => {
    const customFontFile =
      renderSettings.subtitleStyle
        .customFontFile;

    const [renderHandle] =
      React.useState(() =>
        delayRender(
          "Loading custom subtitle font"
        )
      );

    React.useEffect(() => {
      if (!customFontFile) {
        continueRender(
          renderHandle
        );
        return;
      }

      const font = new FontFace(
        "NyRA Custom Subtitle",
        `url("${staticFile(
          `fonts/${customFontFile}`
        )}")`,
        {
          weight: "800",
          style: "normal",
        }
      );

      font
        .load()
        .then((loadedFont) => {
          document.fonts.add(
            loadedFont
          );
          continueRender(
            renderHandle
          );
        })
        .catch((error) => {
          cancelRender(
            error instanceof Error
              ? error
              : new Error(
                  String(error)
                )
          );
        });
    }, [
      customFontFile,
      renderHandle,
    ]);

    return null;
  };

const SubtitleLayer: React.FC = () => {
  const position =
    renderSettings.subtitleStyle
      .position;

  const justifyContent =
    position === "top"
      ? "flex-start"
      : position === "center"
        ? "center"
        : "flex-end";

  const { width, height } =
    useVideoConfig();

  /*
   * Casefile 9:16: keep subtitles clear of the app buttons and captions at
   * the bottom of Shorts, TikTok and Reels (the bottom 20%, as Casefile's own
   * 9:16 safe area) and of the top bar. 16:9 is exactly as before.
   */
  const portrait = height > width;

  const verticalPadding =
    position === "center"
      ? 0
      : 72;

  const paddingTop = portrait
    ? position === "top"
      ? Math.round(height * 0.08)
      : verticalPadding
    : verticalPadding;

  const paddingBottom = portrait
    ? position === "bottom"
      ? Math.round(height * 0.2)
      : verticalPadding
    : verticalPadding;

  const subtitleMaxWidth = portrait
    ? width - 200
    : 1600;

  return (
    <AbsoluteFill
      style={{
        pointerEvents: "none",
      }}
    >
      {(
        displayCaptions as DisplayCaption[]
      ).map((caption, index) => {
        const from = Math.floor(
          (caption.startMs / 1000) *
            fps
        );

        const durationInFrames =
          Math.max(
            1,
            Math.ceil(
              ((caption.endMs -
                caption.startMs) /
                1000) *
                fps
            )
          );

        return (
          <Sequence
            key={`${caption.startMs}-${index}`}
            from={from}
            durationInFrames={
              durationInFrames
            }
            premountFor={fps}
          >
            <AbsoluteFill
              style={{
                justifyContent,
                alignItems: "center",
                paddingTop,
                paddingBottom,
                paddingLeft: 100,
                paddingRight: 100,
              }}
            >
              <div
                style={{
                  maxWidth:
                    subtitleMaxWidth,
                  padding:
                    renderSettings
                      .subtitleStyle
                      .backgroundOpacity >
                    0
                      ? "12px 22px"
                      : 0,
                  borderRadius: 12,
                  backgroundColor: `rgba(0, 0, 0, ${renderSettings.subtitleStyle.backgroundOpacity})`,
                  color:
                    renderSettings
                      .subtitleStyle
                      .color,
                  fontFamily:
                    renderSettings
                      .subtitleStyle
                      .customFontFile
                      ? "NyRA Custom Subtitle"
                      : renderSettings
                          .subtitleStyle
                          .fontFamily,
                  fontSize:
                    renderSettings
                      .subtitleStyle
                      .fontSize,
                  fontWeight: 800,
                  lineHeight: 1.16,
                  textAlign: "center",
                  whiteSpace: "pre-line",
                  WebkitTextStroke: `${renderSettings.subtitleStyle.strokeWidth}px ${renderSettings.subtitleStyle.strokeColor}`,
                  paintOrder:
                    "stroke fill",
                  textShadow:
                    "0 4px 14px rgba(0, 0, 0, 0.4)",
                }}
              >
                {caption.text}
              </div>
            </AbsoluteFill>
          </Sequence>
        );
      })}
    </AbsoluteFill>
  );
};

const BackgroundAudioLayer: React.FC =
  () => {
    return (
      <>
        {(
          renderSettings.backgroundTracks as BackgroundTrack[]
        ).map((track, index) => {
          const startFrame = Math.floor(
            track.startSeconds * fps
          );

          const endSeconds =
            track.endSeconds ??
            videoEndSeconds;

          const durationInFrames =
            Math.max(
              1,
              Math.ceil(
                (endSeconds -
                  track.startSeconds) *
                  fps
              )
            );

          const fadeFrames = Math.min(
            Math.round(0.6 * fps),
            Math.floor(
              durationInFrames / 3
            )
          );

          return (
            <Sequence
              key={`${track.file}-${index}`}
              from={startFrame}
              durationInFrames={
                durationInFrames
              }
              premountFor={fps}
            >
              <Audio
                src={staticFile(
                  `background-audio/${track.file}`
                )}
                loop={track.loop}
                volume={(localFrame) => {
                  if (
                    fadeFrames <= 0
                  ) {
                    return track.volume;
                  }

                  const fade = interpolate(
                    localFrame,
                    [
                      0,
                      fadeFrames,
                      durationInFrames -
                        fadeFrames,
                      durationInFrames,
                    ],
                    [0, 1, 1, 0],
                    {
                      extrapolateLeft:
                        "clamp",
                      extrapolateRight:
                        "clamp",
                    }
                  );

                  return (
                    track.volume * fade
                  );
                }}
              />
            </Sequence>
          );
        })}
      </>
    );
  };

export const MyComposition: React.FC<
  Props
> = ({ hasAudio = false }) => {
  return (
    <AbsoluteFill
      style={{
        backgroundColor: "black",
      }}
    >
      <CustomFontLoader />

      {(timeline as TimelineItem[]).map(
        (item, index) => (
          <Sequence
            key={`${item.image}-${index}`}
            from={Math.floor(
              item.start * fps
            )}
            durationInFrames={Math.max(
              1,
              Math.ceil(
                (item.end -
                  item.start) *
                  fps
              )
            )}
            premountFor={fps}
          >
            <AnimatedScene
              item={item}
              index={index}
            />
          </Sequence>
        )
      )}

      <TransitionOverlays />

      {hasAudio ? (
        <Audio
          src={staticFile(
            "audio/voice.mp3"
          )}
        />
      ) : null}

      <BackgroundAudioLayer />
      <SubtitleLayer />
    </AbsoluteFill>
  );
};
