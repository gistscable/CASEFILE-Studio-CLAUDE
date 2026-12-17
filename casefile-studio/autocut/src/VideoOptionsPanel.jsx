import { useState } from "react";

const getNameFromPath = (filePath) =>
  filePath
    ?.split(/[\\/]/)
    .filter(Boolean)
    .at(-1) || "Audio track";

const NumberField = ({
  label,
  value,
  min,
  max,
  step,
  placeholder,
  disabled = false,
  onChange,
}) => (
  <label className="option-field">
    <span>{label}</span>
    <input
      type="number"
      value={value}
      min={min}
      max={max}
      step={step}
      placeholder={placeholder}
      disabled={disabled}
      onChange={(event) =>
        onChange(event.target.value)
      }
    />
  </label>
);

export const defaultSubtitleStyle = {
  fontFamily: "Arial",
  customFontPath: "",
  fontSize: 64,
  color: "#ffffff",
  strokeWidth: 4,
  strokeColor: "#000000",
  position: "bottom",
  backgroundOpacity: 0,
};

export const defaultVisualStyle = {
  /*
   * Casefile: output format. 16:9 (1920x1080) is the desktop app's only
   * format and stays the default; 9:16 renders 1080x1920.
   */
  aspectRatio: "16:9",
  motion: "alternate",
  motionOrder: [
    "zoom-in",
    "pan-left",
    "zoom-out",
    "pan-right",
  ],
  motionStrength: "normal",
  fadeSeconds: 0,
  effect: "none",
  transition: "none",
  transitionOrder: [
    "crossfade",
    "mix",
    "page-left",
    "wipe-left",
  ],
  transitionSeconds: 0.45,
};

const motionDescriptions = {
  none: {
    start: "Still image",
    end: "Still image",
    detail:
      "No movement is added.",
  },
  alternate: {
    start: "Varies by scene",
    end: "Varies by scene",
    detail:
      "NyRA rotates between zoom in, pan left, zoom out and pan right.",
  },
  "zoom-in": {
    start: "100% size",
    end: "109% size",
    detail:
      "The image slowly moves closer for the full scene.",
  },
  "zoom-out": {
    start: "109% size",
    end: "100% size",
    detail:
      "The image slowly moves away for the full scene.",
  },
  "pan-left": {
    start: "Right side",
    end: "Left side",
    detail:
      "The camera view travels horizontally across the image.",
  },
  "pan-right": {
    start: "Left side",
    end: "Right side",
    detail:
      "The camera view travels horizontally across the image.",
  },
  "pan-up": {
    start: "Lower area",
    end: "Upper area",
    detail:
      "The camera view travels upward across the image.",
  },
  "pan-down": {
    start: "Upper area",
    end: "Lower area",
    detail:
      "The camera view travels downward across the image.",
  },
  "zoom-in-left": {
    start: "Full image",
    end: "Closer, left",
    detail:
      "A slow zoom finishes slightly toward the left side.",
  },
  "zoom-in-right": {
    start: "Full image",
    end: "Closer, right",
    detail:
      "A slow zoom finishes slightly toward the right side.",
  },
};

const motionChoices = [
  ["none", "No movement"],
  ["zoom-in", "Slow zoom in"],
  ["zoom-out", "Slow zoom out"],
  ["pan-left", "Pan left"],
  ["pan-right", "Pan right"],
  ["pan-up", "Pan upward"],
  ["pan-down", "Pan downward"],
  [
    "zoom-in-left",
    "Zoom toward left",
  ],
  [
    "zoom-in-right",
    "Zoom toward right",
  ],
];

const transitionDescriptions = {
  none:
    "A direct cut. The next image appears immediately.",
  alternate:
    "NyRA applies your repeating transition order at consecutive scene boundaries.",
  crossfade:
    "The outgoing image fades away while the incoming image fades in.",
  mix:
    "A soft dissolve with a subtle scale blend between both images.",
  "black-fade":
    "The outgoing image fades to black, then the incoming image appears.",
  "slide-left":
    "The next image slides in from the right and pushes left.",
  "slide-right":
    "The next image slides in from the left and pushes right.",
  "slide-up":
    "The next image slides upward from the bottom.",
  "slide-down":
    "The next image slides downward from the top.",
  "wipe-left":
    "The next image is revealed progressively from right to left.",
  "wipe-right":
    "The next image is revealed progressively from left to right.",
  "page-left":
    "A 3D page-turn style reveal rotating from the left edge.",
  "page-right":
    "A 3D page-turn style reveal rotating from the right edge.",
  "zoom-through":
    "The outgoing image pushes closer while the next image zooms into place.",
  "blur-dissolve":
    "The next image sharpens as both images dissolve together.",
  "white-flash":
    "A fast white flash covers the cut before revealing the next image.",
};

const transitionChoices = [
  ["none", "None — direct cut"],
  ["crossfade", "Crossfade"],
  ["mix", "Dissolve mix"],
  ["black-fade", "Black fade"],
  ["slide-left", "Slide left"],
  ["slide-right", "Slide right"],
  ["slide-up", "Slide upward"],
  ["slide-down", "Slide downward"],
  ["wipe-left", "Wipe left"],
  ["wipe-right", "Wipe right"],
  ["page-left", "Page turn left"],
  ["page-right", "Page turn right"],
  ["zoom-through", "Zoom through"],
  [
    "blur-dissolve",
    "Blur dissolve",
  ],
  ["white-flash", "White flash"],
];

export default function VideoOptionsPanel({
  disabled,
  hasDisplaySubtitles,
  subtitleStyle,
  setSubtitleStyle,
  visualStyle,
  setVisualStyle,
  backgroundTracks,
  setBackgroundTracks,
}) {
  const [expanded, setExpanded] =
    useState(true);

  const updateTrack = (
    id,
    changes
  ) => {
    setBackgroundTracks(
      (previous) =>
        previous.map((track) =>
          track.id === id
            ? {
                ...track,
                ...changes,
              }
            : track
        )
    );
  };

  const addBackgroundTracks =
    async () => {
      const selected =
        await window.electronAPI
          .selectBackgroundAudioFiles();

      if (
        !Array.isArray(selected) ||
        selected.length === 0
      ) {
        return;
      }

      setBackgroundTracks(
        (previous) => [
          ...previous,
          ...selected.map(
            (filePath, index) => ({
              id: `${Date.now()}-${
                previous.length + index
              }`,
              path: filePath,
              startSeconds: 0,
              endSeconds: "",
              volume: 15,
              loop: true,
            })
          ),
        ]
      );
    };

  const chooseCustomFont =
    async () => {
      const selected =
        await window.electronAPI
          .selectSubtitleFontFile();

      if (!selected) {
        return;
      }

      setSubtitleStyle(
        (previous) => ({
          ...previous,
          customFontPath: selected,
        })
      );
    };

  const motionDescription =
    motionDescriptions[
      visualStyle.motion
    ] || motionDescriptions.none;

  const updateMotionOrder = (
    index,
    motion
  ) => {
    setVisualStyle(
      (previous) => ({
        ...previous,
        motionOrder:
          previous.motionOrder.map(
            (item, itemIndex) =>
              itemIndex === index
                ? motion
                : item
          ),
      })
    );
  };

  const moveMotionStep = (
    index,
    direction
  ) => {
    setVisualStyle(
      (previous) => {
        const nextOrder = [
          ...previous.motionOrder,
        ];

        const nextIndex =
          index + direction;

        if (
          nextIndex < 0 ||
          nextIndex >=
            nextOrder.length
        ) {
          return previous;
        }

        [
          nextOrder[index],
          nextOrder[nextIndex],
        ] = [
          nextOrder[nextIndex],
          nextOrder[index],
        ];

        return {
          ...previous,
          motionOrder: nextOrder,
        };
      }
    );
  };

  const updateTransitionOrder = (
    index,
    transition
  ) => {
    setVisualStyle(
      (previous) => ({
        ...previous,
        transitionOrder:
          previous.transitionOrder.map(
            (item, itemIndex) =>
              itemIndex === index
                ? transition
                : item
          ),
      })
    );
  };

  const moveTransitionStep = (
    index,
    direction
  ) => {
    setVisualStyle(
      (previous) => {
        const nextOrder = [
          ...previous.transitionOrder,
        ];

        const nextIndex =
          index + direction;

        if (
          nextIndex < 0 ||
          nextIndex >=
            nextOrder.length
        ) {
          return previous;
        }

        [
          nextOrder[index],
          nextOrder[nextIndex],
        ] = [
          nextOrder[nextIndex],
          nextOrder[index],
        ];

        return {
          ...previous,
          transitionOrder:
            nextOrder,
        };
      }
    );
  };

  return (
    <section className="video-options">
      <button
        type="button"
        className="options-heading"
        onClick={() =>
          setExpanded(
            (previous) => !previous
          )
        }
      >
        <div>
          <span className="eyebrow">
            OPTIONAL ENHANCEMENTS
          </span>
          <h3>
            Subtitles, motion and sound
          </h3>
        </div>
        <span>
          {expanded ? "−" : "+"}
        </span>
      </button>

      {expanded ? (
        <div className="options-content">
          <div className="option-group">
            <div className="option-group-heading">
              <div>
                <h4>
                  Video format
                </h4>
                <p>
                  16:9 for YouTube, or 9:16
                  for Shorts, TikTok and
                  Reels. Images fill the
                  frame and are centre-cropped,
                  so use portrait images for
                  9:16.
                </p>
              </div>
              <span className="option-state option-state-on">
                {visualStyle.aspectRatio ===
                "9:16"
                  ? "1080 × 1920"
                  : "1920 × 1080"}
              </span>
            </div>

            <div className="option-grid">
              <label className="option-field">
                <span>Aspect ratio</span>
                <select
                  value={
                    visualStyle.aspectRatio ===
                    "9:16"
                      ? "9:16"
                      : "16:9"
                  }
                  disabled={disabled}
                  onChange={(event) =>
                    setVisualStyle(
                      (previous) => ({
                        ...previous,
                        aspectRatio:
                          event.target
                            .value,
                      })
                    )
                  }
                >
                  <option value="16:9">
                    16:9 · YouTube
                  </option>
                  <option value="9:16">
                    9:16 · Shorts, TikTok, Reels
                  </option>
                </select>
              </label>
            </div>
          </div>

          <div className="option-group">
            <div className="option-group-heading">
              <div>
                <h4>
                  Display subtitles
                </h4>
                <p>
                  Styling applies only to
                  the optional raw CapCut
                  subtitle file.
                </p>
              </div>
              <span
                className={
                  hasDisplaySubtitles
                    ? "option-state option-state-on"
                    : "option-state"
                }
              >
                {hasDisplaySubtitles
                  ? "Enabled"
                  : "No subtitle file"}
              </span>
            </div>

            <div className="option-grid">
              <label className="option-field">
                <span>Font</span>
                <select
                  value={
                    subtitleStyle.fontFamily
                  }
                  disabled={
                    disabled ||
                    !hasDisplaySubtitles
                  }
                  onChange={(event) =>
                    setSubtitleStyle(
                      (previous) => ({
                        ...previous,
                        fontFamily:
                          event.target
                            .value,
                      })
                    )
                  }
                >
                  <option value="Arial">
                    Arial
                  </option>
                  <option value="Arial Black">
                    Arial Black
                  </option>
                  <option value="Druk Wide">
                    Druk Wide
                  </option>
                  <option value="Avenir Next">
                    Avenir Next
                  </option>
                  <option value="Avenir Next Condensed">
                    Avenir Next Condensed
                  </option>
                  <option value="Futura">
                    Futura
                  </option>
                  <option value="Helvetica Neue">
                    Helvetica Neue
                  </option>
                  <option value="Gill Sans">
                    Gill Sans
                  </option>
                  <option value="Copperplate">
                    Copperplate
                  </option>
                  <option value="Verdana">
                    Verdana
                  </option>
                  <option value="Trebuchet MS">
                    Trebuchet
                  </option>
                  <option value="Georgia">
                    Georgia
                  </option>
                  <option value="Impact">
                    Impact
                  </option>
                </select>
              </label>

              <NumberField
                label="Font size"
                value={
                  subtitleStyle.fontSize
                }
                min="24"
                max="120"
                step="1"
                disabled={
                  disabled ||
                  !hasDisplaySubtitles
                }
                onChange={(value) =>
                  setSubtitleStyle(
                    (previous) => ({
                      ...previous,
                      fontSize: value,
                    })
                  )
                }
              />

              <label className="option-field">
                <span>Text colour</span>
                <input
                  type="color"
                  value={
                    subtitleStyle.color
                  }
                  disabled={
                    disabled ||
                    !hasDisplaySubtitles
                  }
                  onChange={(event) =>
                    setSubtitleStyle(
                      (previous) => ({
                        ...previous,
                        color:
                          event.target
                            .value,
                      })
                    )
                  }
                />
              </label>

              <NumberField
                label="Stroke width"
                value={
                  subtitleStyle.strokeWidth
                }
                min="0"
                max="12"
                step="1"
                disabled={
                  disabled ||
                  !hasDisplaySubtitles
                }
                onChange={(value) =>
                  setSubtitleStyle(
                    (previous) => ({
                      ...previous,
                      strokeWidth:
                        value,
                    })
                  )
                }
              />

              <label className="option-field">
                <span>Stroke colour</span>
                <input
                  type="color"
                  value={
                    subtitleStyle.strokeColor
                  }
                  disabled={
                    disabled ||
                    !hasDisplaySubtitles
                  }
                  onChange={(event) =>
                    setSubtitleStyle(
                      (previous) => ({
                        ...previous,
                        strokeColor:
                          event.target
                            .value,
                      })
                    )
                  }
                />
              </label>

              <label className="option-field">
                <span>Position</span>
                <select
                  value={
                    subtitleStyle.position
                  }
                  disabled={
                    disabled ||
                    !hasDisplaySubtitles
                  }
                  onChange={(event) =>
                    setSubtitleStyle(
                      (previous) => ({
                        ...previous,
                        position:
                          event.target
                            .value,
                      })
                    )
                  }
                >
                  <option value="bottom">
                    Bottom
                  </option>
                  <option value="center">
                    Centre
                  </option>
                  <option value="top">
                    Top
                  </option>
                </select>
              </label>
            </div>

            <div className="custom-font-row">
              <div>
                <strong>
                  Exact custom font
                </strong>
                <span>
                  {subtitleStyle
                    .customFontPath
                    ? getNameFromPath(
                        subtitleStyle
                          .customFontPath
                      )
                    : "No font file selected"}
                </span>
              </div>

              <div className="inline-actions">
                {subtitleStyle
                  .customFontPath ? (
                  <button
                    type="button"
                    className="text-button"
                    disabled={disabled}
                    onClick={() =>
                      setSubtitleStyle(
                        (previous) => ({
                          ...previous,
                          customFontPath:
                            "",
                        })
                      )
                    }
                  >
                    Use font list
                  </button>
                ) : null}

                <button
                  type="button"
                  className="choose-button"
                  disabled={
                    disabled ||
                    !hasDisplaySubtitles
                  }
                  onClick={
                    chooseCustomFont
                  }
                >
                  Choose font file
                </button>
              </div>
            </div>

            <p className="option-help">
              CapCut’s DrukWide is not
              automatically shared with
              other apps. Choose a legally
              obtained Druk Wide font file
              here for the exact look.
              Otherwise NyRA uses the font
              selected above.
            </p>

            {hasDisplaySubtitles ? (
              <div
                className="subtitle-preview"
                style={{
                  fontFamily:
                    subtitleStyle
                      .customFontPath
                      ? "Arial Black"
                      : subtitleStyle
                          .fontFamily,
                  fontSize: `${Math.max(
                    16,
                    Number(
                      subtitleStyle.fontSize
                    ) / 2.6
                  )}px`,
                  color:
                    subtitleStyle.color,
                  WebkitTextStroke: `${
                    Number(
                      subtitleStyle.strokeWidth
                    ) / 2
                  }px ${
                    subtitleStyle.strokeColor
                  }`,
                }}
              >
                NyRA subtitle preview
              </div>
            ) : null}
          </div>

          <div className="option-group">
            <div className="option-group-heading">
              <div>
                <h4>
                  Image motion and effects
                </h4>
                <p>
                  NyRA automatically creates
                  the start and end keyframes
                  for every image.
                </p>
              </div>
            </div>

            <div className="option-grid option-grid-three">
              <label className="option-field">
                <span>Keyframe motion</span>
                <select
                  value={visualStyle.motion}
                  disabled={disabled}
                  onChange={(event) =>
                    setVisualStyle(
                      (previous) => ({
                        ...previous,
                        motion:
                          event.target
                            .value,
                      })
                    )
                  }
                >
                  <option value="none">
                    None
                  </option>
                  <option value="alternate">
                    Alternate automatically
                  </option>
                  <option value="zoom-in">
                    Slow zoom in
                  </option>
                  <option value="zoom-out">
                    Slow zoom out
                  </option>
                  <option value="pan-left">
                    Pan left
                  </option>
                  <option value="pan-right">
                    Pan right
                  </option>
                  <option value="pan-up">
                    Pan upward
                  </option>
                  <option value="pan-down">
                    Pan downward
                  </option>
                  <option value="zoom-in-left">
                    Zoom toward left
                  </option>
                  <option value="zoom-in-right">
                    Zoom toward right
                  </option>
                </select>
              </label>

              <label className="option-field">
                <span>Motion amount</span>
                <select
                  value={
                    visualStyle.motionStrength
                  }
                  disabled={disabled}
                  onChange={(event) =>
                    setVisualStyle(
                      (previous) => ({
                        ...previous,
                        motionStrength:
                          event.target
                            .value,
                      })
                    )
                  }
                >
                  <option value="gentle">
                    Gentle
                  </option>
                  <option value="normal">
                    Normal
                  </option>
                  <option value="strong">
                    Strong
                  </option>
                </select>
              </label>

              <label className="option-field">
                <span>Image effect</span>
                <select
                  value={visualStyle.effect}
                  disabled={disabled}
                  onChange={(event) =>
                    setVisualStyle(
                      (previous) => ({
                        ...previous,
                        effect:
                          event.target
                            .value,
                      })
                    )
                  }
                >
                  <option value="none">
                    None
                  </option>
                  <option value="cinematic">
                    Cinematic
                  </option>
                  <option value="warm">
                    Warm
                  </option>
                  <option value="monochrome">
                    Monochrome
                  </option>
                  <option value="vivid">
                    Vivid
                  </option>
                  <option value="cool">
                    Cool
                  </option>
                  <option value="vintage">
                    Vintage
                  </option>
                  <option value="dreamy">
                    Dreamy
                  </option>
                  <option value="noir">
                    Noir
                  </option>
                  <option value="soft">
                    Soft
                  </option>
                </select>
              </label>

              <NumberField
                label="Fade at cuts (seconds)"
                value={
                  visualStyle.fadeSeconds
                }
                min="0"
                max="1.5"
                step="0.05"
                disabled={disabled}
                onChange={(value) =>
                  setVisualStyle(
                    (previous) => ({
                      ...previous,
                      fadeSeconds:
                        value,
                    })
                  )
                }
              />

              <label className="option-field">
                <span>Transition effect</span>
                <select
                  value={
                    visualStyle.transition
                  }
                  disabled={disabled}
                  onChange={(event) =>
                    setVisualStyle(
                      (previous) => ({
                        ...previous,
                        transition:
                          event.target
                            .value,
                      })
                    )
                  }
                >
                  <option value="none">
                    None — direct cut
                  </option>
                  <option value="alternate">
                    Alternate automatically
                  </option>
                  <option value="crossfade">
                    Crossfade
                  </option>
                  <option value="mix">
                    Dissolve mix
                  </option>
                  <option value="black-fade">
                    Black fade
                  </option>
                  <option value="slide-left">
                    Slide left
                  </option>
                  <option value="slide-right">
                    Slide right
                  </option>
                  <option value="slide-up">
                    Slide upward
                  </option>
                  <option value="slide-down">
                    Slide downward
                  </option>
                  <option value="wipe-left">
                    Wipe left
                  </option>
                  <option value="wipe-right">
                    Wipe right
                  </option>
                  <option value="page-left">
                    Page turn left
                  </option>
                  <option value="page-right">
                    Page turn right
                  </option>
                  <option value="zoom-through">
                    Zoom through
                  </option>
                  <option value="blur-dissolve">
                    Blur dissolve
                  </option>
                  <option value="white-flash">
                    White flash
                  </option>
                </select>
              </label>

              <NumberField
                label="Transition duration (seconds)"
                value={
                  visualStyle.transitionSeconds
                }
                min="0.1"
                max="1.5"
                step="0.05"
                disabled={
                  disabled ||
                  visualStyle.transition ===
                    "none"
                }
                onChange={(value) =>
                  setVisualStyle(
                    (previous) => ({
                      ...previous,
                      transitionSeconds:
                        value,
                    })
                  )
                }
              />
            </div>

            {visualStyle.motion ===
            "alternate" ? (
              <div className="motion-order-editor">
                <div className="motion-order-heading">
                  <div>
                    <strong>
                      Repeating motion order
                    </strong>
                    <span>
                      Scene 1 uses step 1,
                      scene 2 uses step 2,
                      and the list repeats.
                    </span>
                  </div>

                  <button
                    type="button"
                    className="choose-button"
                    disabled={
                      disabled ||
                      visualStyle
                        .motionOrder
                        .length >= 12
                    }
                    onClick={() =>
                      setVisualStyle(
                        (previous) => ({
                          ...previous,
                          motionOrder: [
                            ...previous.motionOrder,
                            "zoom-in",
                          ],
                        })
                      )
                    }
                  >
                    Add step
                  </button>
                </div>

                <div className="motion-order-list">
                  {visualStyle.motionOrder.map(
                    (motion, index) => (
                      <div
                        className="motion-order-row"
                        key={`${index}-${motion}`}
                      >
                        <span className="motion-step-number">
                          {index + 1}
                        </span>

                        <select
                          value={motion}
                          disabled={disabled}
                          onChange={(event) =>
                            updateMotionOrder(
                              index,
                              event.target
                                .value
                            )
                          }
                        >
                          {motionChoices.map(
                            ([
                              value,
                              label,
                            ]) => (
                              <option
                                key={value}
                                value={value}
                              >
                                {label}
                              </option>
                            )
                          )}
                        </select>

                        <button
                          type="button"
                          className="order-button"
                          title="Move up"
                          disabled={
                            disabled ||
                            index === 0
                          }
                          onClick={() =>
                            moveMotionStep(
                              index,
                              -1
                            )
                          }
                        >
                          ↑
                        </button>

                        <button
                          type="button"
                          className="order-button"
                          title="Move down"
                          disabled={
                            disabled ||
                            index ===
                              visualStyle
                                .motionOrder
                                .length -
                                1
                          }
                          onClick={() =>
                            moveMotionStep(
                              index,
                              1
                            )
                          }
                        >
                          ↓
                        </button>

                        <button
                          type="button"
                          className="order-button order-remove"
                          title="Remove step"
                          disabled={
                            disabled ||
                            visualStyle
                              .motionOrder
                              .length <= 1
                          }
                          onClick={() =>
                            setVisualStyle(
                              (
                                previous
                              ) => ({
                                ...previous,
                                motionOrder:
                                  previous.motionOrder.filter(
                                    (
                                      _item,
                                      itemIndex
                                    ) =>
                                      itemIndex !==
                                      index
                                  ),
                              })
                            )
                          }
                        >
                          ×
                        </button>
                      </div>
                    )
                  )}
                </div>
              </div>
            ) : null}

            {visualStyle.transition ===
            "alternate" ? (
              <div className="motion-order-editor transition-order-editor">
                <div className="motion-order-heading">
                  <div>
                    <strong>
                      Repeating transition
                      order
                    </strong>
                    <span>
                      Cut 1 uses step 1, cut
                      2 uses step 2, and the
                      list repeats.
                    </span>
                  </div>

                  <button
                    type="button"
                    className="choose-button"
                    disabled={
                      disabled ||
                      visualStyle
                        .transitionOrder
                        .length >= 12
                    }
                    onClick={() =>
                      setVisualStyle(
                        (previous) => ({
                          ...previous,
                          transitionOrder: [
                            ...previous.transitionOrder,
                            "crossfade",
                          ],
                        })
                      )
                    }
                  >
                    Add step
                  </button>
                </div>

                <div className="motion-order-list">
                  {visualStyle.transitionOrder.map(
                    (
                      transition,
                      index
                    ) => (
                      <div
                        className="motion-order-row"
                        key={`${index}-${transition}`}
                      >
                        <span className="motion-step-number">
                          {index + 1}
                        </span>

                        <select
                          value={transition}
                          disabled={disabled}
                          onChange={(event) =>
                            updateTransitionOrder(
                              index,
                              event.target
                                .value
                            )
                          }
                        >
                          {transitionChoices.map(
                            ([
                              value,
                              label,
                            ]) => (
                              <option
                                key={value}
                                value={value}
                              >
                                {label}
                              </option>
                            )
                          )}
                        </select>

                        <button
                          type="button"
                          className="order-button"
                          title="Move up"
                          disabled={
                            disabled ||
                            index === 0
                          }
                          onClick={() =>
                            moveTransitionStep(
                              index,
                              -1
                            )
                          }
                        >
                          ↑
                        </button>

                        <button
                          type="button"
                          className="order-button"
                          title="Move down"
                          disabled={
                            disabled ||
                            index ===
                              visualStyle
                                .transitionOrder
                                .length -
                                1
                          }
                          onClick={() =>
                            moveTransitionStep(
                              index,
                              1
                            )
                          }
                        >
                          ↓
                        </button>

                        <button
                          type="button"
                          className="order-button order-remove"
                          title="Remove step"
                          disabled={
                            disabled ||
                            visualStyle
                              .transitionOrder
                              .length <= 1
                          }
                          onClick={() =>
                            setVisualStyle(
                              (
                                previous
                              ) => ({
                                ...previous,
                                transitionOrder:
                                  previous.transitionOrder.filter(
                                    (
                                      _item,
                                      itemIndex
                                    ) =>
                                      itemIndex !==
                                      index
                                  ),
                              })
                            )
                          }
                        >
                          ×
                        </button>
                      </div>
                    )
                  )}
                </div>
              </div>
            ) : null}

            <div className="motion-explainer">
              <div>
                <span>START KEYFRAME</span>
                <strong>
                  {motionDescription.start}
                </strong>
              </div>
              <span className="motion-arrow">
                →
              </span>
              <div>
                <span>END KEYFRAME</span>
                <strong>
                  {motionDescription.end}
                </strong>
              </div>
              <p>
                {motionDescription.detail}{" "}
                The start keyframe is the
                first frame of a scene; the
                end keyframe is its final
                frame. NyRA fills in every
                frame between them smoothly.
              </p>
            </div>

            <p className="option-help">
              Effects change the colour and
              tone of an image. They do not
              alter scene timing.{" "}
              <strong>
                {transitionDescriptions[
                  visualStyle.transition
                ] ||
                  transitionDescriptions.none}
              </strong>{" "}
              Transition duration is
              automatically shortened when
              neighbouring scenes are too
              short. Keep Fade at cuts at 0
              when using a transition unless
              you deliberately want an
              additional black fade.
            </p>
          </div>

          <div className="option-group">
            <div className="option-group-heading">
              <div>
                <h4>Background sound</h4>
                <p>
                  Add multiple tracks,
                  control placement and loop
                  shorter audio when needed.
                </p>
              </div>

              <button
                type="button"
                className="choose-button"
                disabled={disabled}
                onClick={
                  addBackgroundTracks
                }
              >
                Add audio
              </button>
            </div>

            {backgroundTracks.length ? (
              <div className="background-track-list">
                {backgroundTracks.map(
                  (track, index) => (
                    <article
                      className="background-track"
                      key={track.id}
                    >
                      <div className="track-heading">
                        <div>
                          <span>
                            Track{" "}
                            {index + 1}
                          </span>
                          <strong
                            title={
                              track.path
                            }
                          >
                            {getNameFromPath(
                              track.path
                            )}
                          </strong>
                        </div>

                        <button
                          type="button"
                          className="text-button"
                          disabled={disabled}
                          onClick={() =>
                            setBackgroundTracks(
                              (previous) =>
                                previous.filter(
                                  (
                                    item
                                  ) =>
                                    item.id !==
                                    track.id
                                )
                            )
                          }
                        >
                          Remove
                        </button>
                      </div>

                      <div className="track-controls">
                        <NumberField
                          label="Start at"
                          value={
                            track.startSeconds
                          }
                          min="0"
                          step="0.1"
                          disabled={disabled}
                          onChange={(value) =>
                            updateTrack(
                              track.id,
                              {
                                startSeconds:
                                  value,
                              }
                            )
                          }
                        />

                        <NumberField
                          label="End at"
                          value={
                            track.endSeconds
                          }
                          min="0"
                          step="0.1"
                          placeholder="Video end"
                          disabled={disabled}
                          onChange={(value) =>
                            updateTrack(
                              track.id,
                              {
                                endSeconds:
                                  value,
                              }
                            )
                          }
                        />

                        <NumberField
                          label="Volume %"
                          value={
                            track.volume
                          }
                          min="0"
                          max="100"
                          step="1"
                          disabled={disabled}
                          onChange={(value) =>
                            updateTrack(
                              track.id,
                              {
                                volume:
                                  value,
                              }
                            )
                          }
                        />

                        <label className="track-check">
                          <input
                            type="checkbox"
                            checked={
                              track.loop
                            }
                            disabled={
                              disabled
                            }
                            onChange={(
                              event
                            ) =>
                              updateTrack(
                                track.id,
                                {
                                  loop:
                                    event
                                      .target
                                      .checked,
                                }
                              )
                            }
                          />
                          Loop to fill
                        </label>
                      </div>
                    </article>
                  )
                )}
              </div>
            ) : (
              <div className="empty-audio">
                No background audio added.
                Narration remains separate.
              </div>
            )}
          </div>
        </div>
      ) : null}
    </section>
  );
}
