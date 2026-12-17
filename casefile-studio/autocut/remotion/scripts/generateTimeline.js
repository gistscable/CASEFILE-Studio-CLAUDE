const fs = require("fs-extra");
const path = require("path");

const srtPath = path.join(__dirname, "..", "data", "captions.srt");
const imagesFolder = path.join(__dirname, "..", "public", "images");
const outputPath = path.join(__dirname, "..", "data", "timeline.json");

// Convert SRT timestamp to seconds
function toSeconds(time) {
  const [h, m, rest] = time.split(":");
  const [s, ms] = rest.split(",");

  return (
    Number(h) * 3600 +
    Number(m) * 60 +
    Number(s) +
    Number(ms) / 1000
  );
}

// Read the SRT file
const srt = fs.readFileSync(srtPath, "utf8");

// Extract caption timings
const regex =
  /(\d{2}:\d{2}:\d{2},\d{3}) --> (\d{2}:\d{2}:\d{2},\d{3})/g;

const captions = [];
let match;

while ((match = regex.exec(srt)) !== null) {
  captions.push({
    start: toSeconds(match[1]),
    end: toSeconds(match[2]),
  });
}

// Read all images from public/images
const images = fs
  .readdirSync(imagesFolder)
  .filter((file) => /\.(png|jpg|jpeg)$/i.test(file))
  .sort((a, b) => a.localeCompare(b, undefined, { numeric: true }));

// Make sure every caption has one image
if (images.length !== captions.length) {
  console.error("");
  console.error("❌ IMAGE / CAPTION COUNT MISMATCH");
  console.error(`Images   : ${images.length}`);
  console.error(`Captions : ${captions.length}`);
  console.error("");
  console.error("There must be exactly one image for every caption.");
  process.exit(1);
}

// Generate timeline
const timeline = captions.map((caption, index) => ({
  image: images[index],
  start: caption.start,
  end: caption.end,
}));

// Save timeline.json
fs.writeJsonSync(outputPath, timeline, { spaces: 2 });

console.log("");
console.log("✅ Timeline generated successfully!");
console.log(`Scenes: ${timeline.length}`);
console.log(`Saved to: ${outputPath}`);