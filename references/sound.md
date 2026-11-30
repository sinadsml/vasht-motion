# Music, sound effects and voice

`titles/score.py` writes `build/music.wav` and `build/effects.wav`. Both are optional. `soundkit.py` has instruments,
effects and mixing tools but no songs, so choose a new tempo, key, set of instruments and structure for each film. Its
docstring shows the basic script.

## Score

- Let the subject suggest the instruments and rhythm. A workshop can make its own percussion, and a quiet product may
  only need one instrument.
- Music is optional. If it has a beat, choose the tempo early. One beat lasts `60 / BPM` seconds, so set shot
  lengths to fit.
- Use `start["shot"]` for times, so the music moves with the picture.
- Build the arrangement in stages, and leave something out for later.
- Make the main moment stand out in a way that suits this film, such as a key change, a new instrument or less
  sound. `silence_before()` is one option, so don't use it every time.
- Pan small parts left and right, and keep bass and drums in the middle.

| Need | Functions |
|---|---|
| Drums | `kick`, `clap`, `drum`, `noise_hit` |
| Notes | `bass`, `pluck`, `bell`, `string`, `felt`, `saws` (MIDI notes; fractions give quarter tones) |
| Effects | `whoosh`, `knock`, `texture`, `shimmer`, `riser`, `impact` |
| Mixing | `Track`, `reverb` (wet only), `echo` (includes the dry sound), `duck`, `silence_before`, `finish`, `save` |

## Sound effects

Sound makes objects feel real. Every contact, slide, switch and fast camera move should have a sound or a reason for
silence.

- Match the material. `knock()` takes `(frequency, strength, decay)` modes, and its docstring has starting values for
  wood, glass and metal. Change the pitch, strength and pan a little on repeated hits.
- Start a hit on its contact frame. Whooshes peak in the middle and risers end on the hit.
- Use a quiet `texture()` for wind, rain or a room.
- Use different effects for different films. The same whoosh on every cut sounds like a template.

`edit.py` balances the parts, lowers the music and effects under the voice, and sets the final loudness. Change the
levels in the `mix` section of `timeline.json`. Music and effects are separate files, so one can change without the
other.

You can use licensed music or effects instead. Keep the source file and its licence in the film folder, and save the
sound as `build/music.wav` or `build/effects.wav`. Any `score.py` in the film runs on every edit, so stop it from
writing the same file. An ffmpeg command or a short `score.py` can do the conversion.

## Voice-over

Use a recording, or a text-to-speech service the person already has, such as ElevenLabs. Choose a new voice for each
film.

1. **Write it to be spoken.** Use short, natural sentences in the audience's everyday language. Two or three words a
   second is a good start. Read it aloud with a timer.
2. **Help with names.** Spell out abbreviations and numbers as they should sound. In Persian or Arabic, add vowel marks
   to names that could be misread. Some models also accept directions such as `[warmly]`. Keep these out of the titles.
3. **Ask before generating.** Show the script, voice, model and expected cost, then wait for a yes. Ask again before
   every paid retry. The person signs in or enters keys, and no keys go in the film folder. Check that the voice and
   plan allow this use. Never clone a real person's voice without their permission.
4. **Check the words.** This runs locally, but the first run downloads a speech model, so ask first:

   ```
   python -m pip install faster-whisper
   python SKILL_DIR/scripts/voice.py words FILM/assets/voice.mp3 --language fa
   ```

   Compare the transcript with the script. Whisper often misspells names and informal words, so a mistake in the
   transcript may not be in the recording. A person still needs to listen to the names, stress and tone. Always use
   the original script for the titles, never the transcript.
5. **Find the sentences:**

   ```
   python SKILL_DIR/scripts/voice.py sentences FILM/assets/voice.mp3
   ```

   If sentences are joined, use a higher `--quiet` value, such as `-34`, or a smaller `--gap`. If they are split too
   often, do the opposite.
6. **Place each sentence on its shot** in `timeline.json`. Let the picture begin just before its line, and leave room
   between sentences. Change shot lengths before you speed up the voice. Then time the titles with `Titles.say()` and
   the word times.
7. **Ask for a listen** on headphones and on a phone. The loudness check can't judge a performance, a misread name or
   music that covers the voice.
