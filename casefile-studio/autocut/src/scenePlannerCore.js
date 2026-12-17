const SRT_TIMING =
  /^(\d{2}:\d{2}:\d{2},\d{3})\s+-->\s+(\d{2}:\d{2}:\d{2},\d{3})$/;

const WORD_PATTERN =
  /[\p{L}\p{N}]+(?:['’][\p{L}\p{N}]+)*/gu;

const STRONG_NEW_IDEA =
  /^(but|however|instead|meanwhile|elsewhere|later|then|next|finally|today|now|romans|egyptians|christians|muslims|jews|researchers|scientists|doctors|hospitals)\b/i;

const normalizeWord = (word) =>
  word
    .toLocaleLowerCase()
    .replaceAll("’", "'");

export const timestampToMilliseconds = (
  timestamp
) => {
  const [
    hours,
    minutes,
    secondsAndMilliseconds,
  ] = timestamp.split(":");

  const [seconds, milliseconds] =
    secondsAndMilliseconds.split(",");

  return (
    Number(hours) * 3_600_000 +
    Number(minutes) * 60_000 +
    Number(seconds) * 1_000 +
    Number(milliseconds)
  );
};

export const parseSrt = (contents) => {
  const blocks = contents
    .replace(/\r\n/g, "\n")
    .trim()
    .split(/\n{2,}/);

  const captions = blocks.map(
    (block, blockIndex) => {
      const lines = block
        .split("\n")
        .map((line) => line.trim());

      const timingIndex =
        lines.findIndex((line) =>
          SRT_TIMING.test(line)
        );

      if (timingIndex === -1) {
        throw new Error(
          `Caption block ${
            blockIndex + 1
          } has no valid SRT timestamp.`
        );
      }

      const timingMatch =
        lines[timingIndex].match(
          SRT_TIMING
        );

      const text = lines
        .slice(timingIndex + 1)
        .filter(Boolean)
        .join(" ");

      if (!text) {
        throw new Error(
          `Caption block ${
            blockIndex + 1
          } has no text.`
        );
      }

      const startTimestamp =
        timingMatch[1];

      const endTimestamp =
        timingMatch[2];

      const startMs =
        timestampToMilliseconds(
          startTimestamp
        );

      const endMs =
        timestampToMilliseconds(
          endTimestamp
        );

      if (endMs <= startMs) {
        throw new Error(
          `Caption block ${
            blockIndex + 1
          } has an invalid duration.`
        );
      }

      return {
        sourceIndex: blockIndex + 1,
        startTimestamp,
        endTimestamp,
        startMs,
        endMs,
        durationMs: endMs - startMs,
        text,
      };
    }
  );

  for (
    let index = 1;
    index < captions.length;
    index += 1
  ) {
    if (
      captions[index].startMs <
      captions[index - 1].endMs
    ) {
      throw new Error(
        `Original captions ${
          index
        } and ${index + 1} overlap.`
      );
    }
  }

  return captions;
};

const tokenizeScript = (script) => {
  const matches = [
    ...script.matchAll(WORD_PATTERN),
  ];

  return matches.map(
    (match, index) => {
      const nextStart =
        matches[index + 1]?.index ??
        script.length;

      const punctuationAfter =
        script.slice(
          match.index +
            match[0].length,
          nextStart
        );

      return {
        normalized:
          normalizeWord(match[0]),
        endsSentence:
          /[.!?]/.test(
            punctuationAfter
          ),
      };
    }
  );
};

const markScriptBoundaries = (
  captions,
  script
) => {
  const scriptTokens =
    tokenizeScript(script);

  let cursor = 0;

  return captions.map((caption) => {
    const captionWords =
      caption.text.match(
        WORD_PATTERN
      ) || [];

    let lastMatchedIndex = -1;

    for (const captionWord of captionWords) {
      const normalized =
        normalizeWord(captionWord);

      let foundIndex = -1;

      for (
        let candidate = cursor;
        candidate <
          Math.min(
            scriptTokens.length,
            cursor + 18
          );
        candidate += 1
      ) {
        if (
          scriptTokens[candidate]
            .normalized === normalized
        ) {
          foundIndex = candidate;
          break;
        }
      }

      if (foundIndex !== -1) {
        lastMatchedIndex =
          foundIndex;
        cursor = foundIndex + 1;
      }
    }

    return {
      ...caption,
      endsSentence:
        lastMatchedIndex !== -1
          ? scriptTokens[
              lastMatchedIndex
            ].endsSentence
          : /[.!?]["')\]]?$/.test(
              caption.text
            ),
    };
  });
};

const canMergeCaptions = (
  currentCaption,
  nextCaption
) => {
  if (currentCaption.endsSentence) {
    return false;
  }

  if (
    STRONG_NEW_IDEA.test(
      nextCaption.text.trim()
    )
  ) {
    return false;
  }

  return true;
};

export const buildScene = (
  captions,
  sourceStart,
  sourceEnd
) => {
  const selected = captions.slice(
    sourceStart - 1,
    sourceEnd
  );

  if (selected.length === 0) {
    throw new Error(
      "A scene cannot be empty."
    );
  }

  const first = selected[0];
  const last =
    selected[selected.length - 1];

  return {
    sourceStart,
    sourceEnd,
    startTimestamp:
      first.startTimestamp,
    endTimestamp: last.endTimestamp,
    startMs: first.startMs,
    endMs: last.endMs,
    durationMs:
      last.endMs - first.startMs,
    text: selected
      .map((caption) => caption.text)
      .join(" "),
  };
};

export const planScenes = ({
  captions,
  script,
  longCaptionMs = 4_000,
  targetMinimumMs = 5_000,
  maximumSceneMs = 8_000,
}) => {
  const annotated =
    markScriptBoundaries(
      captions,
      script
    );

  const scenes = [];
  let index = 0;

  while (index < annotated.length) {
    const first = annotated[index];
    let finalIndex = index;

    if (
      first.durationMs <
      longCaptionMs
    ) {
      while (
        finalIndex + 1 <
        annotated.length
      ) {
        const current =
          annotated[finalIndex];
        const next =
          annotated[finalIndex + 1];

        const proposedDuration =
          next.endMs - first.startMs;

        if (
          next.durationMs >=
            longCaptionMs ||
          proposedDuration >
            maximumSceneMs ||
          !canMergeCaptions(
            current,
            next
          )
        ) {
          break;
        }

        finalIndex += 1;

        if (
          proposedDuration >=
          targetMinimumMs
        ) {
          break;
        }
      }
    }

    scenes.push(
      buildScene(
        annotated,
        index + 1,
        finalIndex + 1
      )
    );

    index = finalIndex + 1;
  }

  return scenes;
};

export const compressScenesToExactCount = ({
  captions,
  scenes,
  targetCount,
}) => {
  if (!Array.isArray(captions) || captions.length === 0) {
    throw new Error("Original captions are required.");
  }

  if (!Array.isArray(scenes) || scenes.length === 0) {
    throw new Error("Prepared scenes are required.");
  }

  if (
    !Number.isInteger(targetCount) ||
    targetCount < 1 ||
    targetCount > scenes.length
  ) {
    throw new Error(
      `Target scene count must be a whole number from 1 to ${scenes.length}.`
    );
  }

  validateSceneRanges(
    captions,
    scenes.map((scene) => ({
      sourceStart: scene.sourceStart,
      sourceEnd: scene.sourceEnd,
    }))
  );

  if (targetCount === scenes.length) {
    return scenes.map((scene) =>
      buildScene(
        captions,
        scene.sourceStart,
        scene.sourceEnd
      )
    );
  }

  const timelineStart = scenes[0].startMs;
  const timelineEnd =
    scenes[scenes.length - 1].endMs;
  const timelineDuration =
    timelineEnd - timelineStart;
  const compressed = [];
  let groupStartIndex = 0;

  for (
    let groupNumber = 1;
    groupNumber < targetCount;
    groupNumber += 1
  ) {
    const remainingGroups =
      targetCount - groupNumber;
    const maximumEndIndex =
      scenes.length - remainingGroups - 1;
    const idealBoundary =
      timelineStart +
      (timelineDuration * groupNumber) /
        targetCount;

    let bestEndIndex = groupStartIndex;
    let bestDistance =
      Number.POSITIVE_INFINITY;

    for (
      let candidateIndex = groupStartIndex;
      candidateIndex <= maximumEndIndex;
      candidateIndex += 1
    ) {
      const distance = Math.abs(
        scenes[candidateIndex].endMs -
          idealBoundary
      );

      if (distance < bestDistance) {
        bestDistance = distance;
        bestEndIndex = candidateIndex;
      }
    }

    compressed.push(
      buildScene(
        captions,
        scenes[groupStartIndex].sourceStart,
        scenes[bestEndIndex].sourceEnd
      )
    );

    groupStartIndex = bestEndIndex + 1;
  }

  compressed.push(
    buildScene(
      captions,
      scenes[groupStartIndex].sourceStart,
      scenes[scenes.length - 1].sourceEnd
    )
  );

  validateSceneRanges(
    captions,
    compressed.map((scene) => ({
      sourceStart: scene.sourceStart,
      sourceEnd: scene.sourceEnd,
    }))
  );

  if (compressed.length !== targetCount) {
    throw new Error(
      `Could not create exactly ${targetCount} scenes.`
    );
  }

  return compressed;
};

export const validateSceneRanges = (
  captions,
  ranges
) => {
  if (
    !Array.isArray(ranges) ||
    ranges.length === 0
  ) {
    throw new Error(
      "The scene plan is empty."
    );
  }

  let expectedStart = 1;

  for (
    let index = 0;
    index < ranges.length;
    index += 1
  ) {
    const range = ranges[index];

    if (
      !Number.isInteger(
        range.sourceStart
      ) ||
      !Number.isInteger(
        range.sourceEnd
      ) ||
      range.sourceStart !==
        expectedStart ||
      range.sourceEnd <
        range.sourceStart ||
      range.sourceEnd >
        captions.length
    ) {
      throw new Error(
        `Scene ${
          index + 1
        } does not use a safe original-caption boundary.`
      );
    }

    expectedStart =
      range.sourceEnd + 1;
  }

  if (
    expectedStart !==
    captions.length + 1
  ) {
    throw new Error(
      "The scene plan must include every original caption exactly once."
    );
  }

  return ranges.map((range) =>
    buildScene(
      captions,
      range.sourceStart,
      range.sourceEnd
    )
  );
};

export const scenesToSrt = (
  scenes
) =>
  `${scenes
    .map(
      (scene, index) =>
        `${index + 1}\n${
          scene.startTimestamp
        } --> ${
          scene.endTimestamp
        }\n${scene.text}`
    )
    .join("\n\n")}\n`;

export const scenesToManifest = (
  scenes
) => ({
  version: 1,
  sceneCount: scenes.length,
  imageCountRequired:
    scenes.length,
  timestampPolicy:
    "Original CapCut caption boundaries only",
  scenes: scenes.map(
    (scene, index) => ({
      scene: index + 1,
      sourceCaptionStart:
        scene.sourceStart,
      sourceCaptionEnd:
        scene.sourceEnd,
      start:
        scene.startTimestamp,
      end: scene.endTimestamp,
      durationSeconds:
        Number(
          (
            scene.durationMs / 1_000
          ).toFixed(3)
        ),
      text: scene.text,
      expectedImage:
        `${String(
          index + 1
        ).padStart(3, "0")}.png`,
    })
  ),
});
