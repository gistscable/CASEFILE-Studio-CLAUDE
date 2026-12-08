# Your cloned voice on free Google Colab (v0.4.23)

Episode setup → **1 · The voice** → **My cloned voice on free Google Colab**.

1. **Choose my voice clip**: 10 to 20 seconds of only you speaking (MP3, M4A or WAV). Casefile
   keeps a cleaned copy (mono, 24 kHz, at most 20 s); play it back to check it.
2. **Read this**: the locked script, the Episode setup script, or narration you paste. Headings,
   tables, `[VISUAL]` lines, re-cut notes and tags are left out automatically.
   **Pace** (Slower / A little slower / Normal) and **Feeling** (Calm / Normal / More feeling), and if you
   like a set speed in words a minute (see below).
3. **Download the voice pack**: one zip with everything Colab needs.
4. On **Google Colab**: open the Casefile notebook (first time: *download it* from the same card,
   then in Colab **File → Upload notebook**; after that it is in your Google Drive).
   **Runtime → Change runtime type → T4 GPU**. Press ▶ on **Step 1** and wait for the restart,
   then ▶ on **Step 2** and choose the voice pack. The first part plays early so you can stop if it
   sounds wrong. The MP3 downloads by itself. If it stops halfway, press ▶ on Step 2 again with the
   same pack: it carries on.
5. **Add the MP3 from Colab**: it becomes the narration and **Make the timing** starts by itself.
   Then check **Places to check**.

## Set the speed: words a minute (v0.4.98)

**Pace** changes how the voice reads (Chatterbox's `cfg_weight`), not a speed you can count. For a speed you can
count, tick **Set the speed** under Pace and Feeling and type the words a minute (90 to 240). It starts at your Case
desk's **Words a minute**. Off unless ticked; when it is off, everything is exactly as before.

- **What is counted:** the words of the narration divided by the length of the whole narration file, pauses
  included, the same as the Case desk. For example, 1,758 words in 10:32 is 167 words a minute. The card also shows
  the speed while speaking.
- **How it gets there:** only the speaking speeds up or slows down (FFmpeg `atempo`, so your voice keeps its pitch).
  Every pause, meaning quieter than −40 dB for 0.35 s or longer, keeps its exact length and place.
- **On Colab:** the voice pack carries the speed. Step 2 makes the parts as before, then sets the speed before the
  MP3 downloads ("Speed: 167 → 150 words a minute"). Download the notebook again once, from the card, to get this
  step.
- **When you add the MP3:** Casefile measures it again. An MP3 Colab already set to this speed is tagged
  `casefile_wpm=150` and is used exactly as it is. An MP3 from an older pack or notebook, or made at another speed,
  is set now.
- **The narration you already have:** the card shows "Narration now: 167 words a minute". **Set this narration to
  150 words a minute** makes a new narration file (`…-150wpm.mp3`; the original stays in the media library) and
  makes the timing again. This works for your own recording too.
- **Big changes:** speaking more than about 25% faster or slower can start to sound processed. The card warns you;
  listen before you use it. If the pauses alone are longer than the speed allows, it says so.

The same code does the measuring and the pacing in Casefile (`voicepace.py`) and on Colab (the notebook carries
that file), so the two always agree.

## Why Casefile does not run Colab for you

Google gives apps no way to start a free Colab session or press its Run buttons, and the free tier
forbids using a session as a server driven from another app's interface (sessions doing that are
stopped without warning). So the heavy work runs on Google's GPU, and you press ▶ twice.

The voice model is Chatterbox by Resemble AI (MIT licence). Its audio carries an inaudible
watermark that marks it as AI-generated. Clone only your own voice or one you have permission to use.
