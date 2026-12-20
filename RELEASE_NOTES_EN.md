## iRacing Race Engineer KR v0.5.3 — Engineer personality · fun facts

Made by: Minsoo Seo (TRL Racing) · Discord @chiyokokutsuki · iRacing Minsoo Seo

### Engineer personality (Settings → AI keys → Engineer personality)
- **Style**: Calm (default, same as before) / Hyped / Best buddy (rough banter and teasing).
  - Best buddy keeps it to mild words and never uses insults about region, gender, politics, the dead or looks.
- **Humor**: a separate switch. Now and then the engineer ends an answer with a short joke.
- Whatever the personality, numbers stay exact and answers stay at 2 sentences max. In urgent moments like crashes or damage it goes straight to the point.
- The personality only changes how the AI answers. Automatic callouts like "Box box" stay the same.

### Motorsport fun facts
- Say "I'm bored" or "tell me a fun fact" and the engineer tells you an F1 · motorsport · car fact (works without an AI key).
- **Fun fact level**: Casual · Fan · Driver, 50 facts each. No repeats until all 50 have been told.

### Fixed
- English mode no longer sends the Korean glossary to the AI.

Report a bug: Discord @chiyokokutsuki

---

## iRacing Race Engineer KR v0.5.2 — English version

Made by: Minsoo Seo (TRL Racing) · Discord @chiyokokutsuki · iRacing Minsoo Seo

### Korean / English
- After an update or on first start, a **language window** asks you to pick 한국어 or English.
- To change it later: Settings → **Team · tools → Language**. The program restarts by itself.
- In English the settings window, overlays, voice callouts, AI answers, quick answers and speech recognition are all in English.
  - The Edge voice defaults to an English voice (en-US-GuyNeural), and the voice list shows English voices.
  - The Korean glossary (corrections) is not used in English mode.
- Settings, API keys and records stay as they are.

### Fixed
- Changing many settings very quickly could corrupt config.json and **wipe API keys and settings**. Saves no longer collide, and a file that can't be read is never overwritten.

Report a bug: Discord @chiyokokutsuki

---

## iRacing Race Engineer KR v0.5.1 — Replay · spectating support

Made by: Minsoo Seo (TRL Racing) · Discord @chiyokokutsuki · iRacing Minsoo Seo

### Spotter · Relative in replays and spectating
- In replays and while spectating, the overlays follow **the car the camera is on**. Switch the camera and they switch with it.
- **Relative**: gaps to the cars ahead and behind the camera car, calculated from real lap times and track position even when the replay has no estimated lap times.
- **Spotter**: iRacing doesn't say whether a car is left or right in replays, so a car alongside is drawn as **one dashed box in the middle** with its number and overlap, like `alongside #23 · 2.8m overlap`. Real driving still shows left/right.
- Settings → Spotter → Visibility → **Spectating · replay** is on by default.

Report a bug: Discord @chiyokokutsuki

---

## iRacing Race Engineer KR v0.5.0 — Overlay overhaul

Made by: Minsoo Seo (TRL Racing) · Discord @chiyokokutsuki · iRacing Minsoo Seo

### What changes right away
- **Hotkeys**: ask the AI with **F5**, **F6** cycles all overlays on → move mode → off. F5 · F6 are also iRacing black box keys; change them in Settings → Hotkeys if they clash.
- **The settings window is the program**: closing it asks "Quit?" and Yes closes the overlays and the engineer too. Minimize it during races.
- The black console window is hidden (Team · tools can show it again; the log is in data\console_log.txt).
- On first start a **"Do this before you drive"** guide shows up: place the overlays, add an AI key, check the voice and hotkeys.

### New settings window
- Overlays (Engineer · Relative · Standings · AI radio · Spotter) + Place on monitor + settings (AI keys · voice · hotkeys · wheel buttons · mic · auto voice · colors · setup cover · team · tools)
- Each overlay has tabs: **Layout** · **Visibility** · **General** · **Content** · **Header**
- API keys show only the last 4 characters, and the window only runs on your own PC (127.0.0.1)

### Engineer window — dashboard card
- Big fuel left · laps left, fuel bar with the fuel needed to the checkered, strategy band, and tiles you can turn on/off and reorder

### Standings (new, off by default)
- Standings by class with flags, license, iRating, **iRating change estimate**, tire (D dry / W wet) and many more columns
- Flag images: flag-icons (MIT license)

### iRating change estimate
- Shows in green/red how many points you'd gain or lose if the race ended now (races only, same class)
- Compared with 4 real iRacing results (139 drivers): 0.3–0.5 points off on average for solo/multiclass, 1.5 for team endurance
- Settings → Standings → General → **Tune the iRating estimate**: add result CSV files to tune the formula on your PC

Report a bug: Discord @chiyokokutsuki
