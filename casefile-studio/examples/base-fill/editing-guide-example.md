# Example production guide (fictional demo of the base-image format)

**Standing boundaries:** Fictional example. Keep narration unchanged; mute source audio on footage cards; real voices come only from the Soundbites section below; label archive images honestly.

## Project setup

- Case: Harbor Vale (fictional example)
- Victim: Alex Rivers
- Suspect: Sam Drake
- Avoid tags: graphic
- Avoid in CHAPTER 1: residential

## Script-by-script placement

### HOOK

### 1. Narration beat

**At:** “Alex Rivers was a fictional student”
**Fill:** V / portrait
**Show:** No footage of this moment exists. The editor covers it with victim portraits.
**Care:** Archive images only; never imply they show the narrated moment.

### CHAPTER 1

### 2. Narration beat

**At:** “On a quiet evening a camera”
**Show:** Street camera view near the tracks, muted.
**Preview:** [Local news report, ~0:10–0:14](https://example.org/news-report) (`S01`).
**Label:** Harbor Vale News | June 2024.
**Care:** Wide view only.
**Fill:** C / location
**Source ID:** S01
**Crop fill:** The 4 s window plays once; a location base image covers the rest of the scene.
**Your timing:** `00:00:08,000 --> 00:00:20,000`

### 3. Narration beat

**At:** “His mother Dana stood”
**Fill:** V / family
**Show:** No clip of the mother is available; family and portrait base images stand in.

### 4. Narration beat

**At:** “The family held a vigil”
**Fill:** V / memorial
**Show:** No vigil footage available; memorial base images stand in.

### 5. Narration beat

**At:** “Months later Sam Drake”
**Fill:** S / court
**Show:** No courtroom footage available; court base images of the suspect stand in.

## Soundbites

The real voices. Casefile reads this section when the guide is loaded and puts each soundbite on
the Edit page: the narration stops at "Cut from", the clip plays with its own picture and sound,
and the narration carries on from "Cut to". Cut from / Cut to are times on the recorded narration
(fictional here). "(optional)" in the Chapter cell = it comes in switched off.

| RC | Chapter | Cut from | Cut to | Length | Captions |
|---|---|---|---|---|---|
| RC-01 | 1 | 00:24.00 | 00:24.40 | 14.0 s | delete |
| RC-02 | 1 (optional) | 00:41.20 | 00:41.60 | 6.0 s | delete |

### The clips that will play

| RC | Chapter | Who | Clip | Window | Words |
|---|---|---|---|---|---|
| RC-01 | 1 | Dana Rivers (mother) | [Harbor Vale News](https://example.org/family-appeal) (`S02`) | 1:05.00–1:19.00 | "We just want to know what happened to our son that night. Someone out there knows." |
| RC-02 | 1 | Officer Lane (police spokesperson) | [Harbor Vale News](https://example.org/family-appeal) (`S02`) | 2:10.00–2:16.00 | "The investigation remains open." |

### Cutaways

Times are inside the clip (0:00 = the clip's first frame). The speaker is on screen first and last.

| RC | From | To | Show | Words |
|---|---|---|---|---|
| RC-01 | 0:05.00 | 0:09.00 | `BASE-V--portrait--01.jpg` | "what happened to our son" |

## Source library

### S01 — Harbor Vale News: street report
- Uploader: Harbor Vale News · Upload: 2024-06-02
- YouTube: https://example.org/news-report
- Save as: `S01.mp4` · Window: 0:10–0:14

### S02 — Harbor Vale News: family appeal
- Uploader: Harbor Vale News · Upload: 2024-06-05
- YouTube: https://example.org/family-appeal
- Save as: `S02.mp4` · Soundbites (RC-01 1:05–1:19, RC-02 2:10–2:16) and base items (0:12, 0:24, 0:30–0:42, 0:44–0:56); no footage card uses these windows

## Base clips

Real clips and images of the victim, the suspect and the location. The editor uses them for any
stretch of narration with no matching clip, with relevant tags. **Clips first:** where the real
footage moves, the base item is a clip with an 8–20 s window (it plays real movement, and each use
starts at a different point inside the window); a frame only where a still is the real thing.
Casefile cuts and names every file from the S-ID and window on its row (Fetch from guide, or Cut
from my footage), so nothing is trimmed or renamed by hand.

| Save as | What it shows | Source and window or time | Clip or frame | Tag |
|---|---|---|---|---|
| `BASE-V--portrait--01.jpg` | victim portrait (official photo) | `S02` 0:12 | frame (a photo is the real thing) | portrait |
| `BASE-V--portrait--02.jpg` | second portrait (family photo shown in the appeal) | `S02` 0:24 | frame (a photo is the real thing) | portrait |
| `BASE-V--family--01.mp4` | the family walking to the appeal, wide | `S02` 0:30–0:42 | clip | family |
| `BASE-V--memorial--01.mp4` | candles and neighbours at the vigil | `S02` 0:44–0:56 | clip | memorial |
| `BASE-S--court--01.jpg` | court sketch of the suspect at his hearing | `S01` 1:30 | frame (only a sketch exists: no cameras in court) | court |
| `BASE-C--location--01.mp4` | Mill Street towards the tracks, slow pan | `S01` 0:20–0:32 | clip | location |
| `BASE-C--location--02.mp4` | officers sealing the street | `S01` 0:40–0:52 | clip | location |

Clips and frames per bucket: V 2 clips, 2 frames (the frames are photos) · S 0 clips, 1 frame (only a
court sketch exists) · C 2 clips. Every clip window is 12 s, clear of the card window S01 0:10–0:14 and
of the soundbite windows S02 1:05–1:19 and 2:10–2:16.

## File checklist

| Save as | Type | Where to get it | Window |
|---|---|---|---|
| `S01.mp4` | footage | https://example.org/news-report | 0:10–0:14 |
| `S02.mp4` | soundbites (full video, not trimmed) | https://example.org/family-appeal | 1:05–1:19, 2:10–2:16 |
| every `BASE-` file above | base images | see the table above | n/a |
