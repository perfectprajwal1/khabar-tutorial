# CARD-SPEC — the Excel tutorial's approved spec

**This is pk's approved spec, not a house style.** He locked the rules on 27 December 2026
("Locked as standing rules for the channel", then "Locked as v2", and the contrast pass as v3
at 2:08 PM), and gave the tutorial-format decisions in the same day's notes: the card sits
inside the sheet panel, the captions run on the timeline clock, the face band lives in the slot
at x 81, y 1160. Every number below is either his or measured from `tutorial/ep03.html`, the
page built to his notes. Where this file records geometry, it was measured, not chosen.

Sources: `EXCEL REEL RULES v3` (the script, language, card and pacing rules he locked),
the card spec he reviewed at 1:33 PM on 27 Dec, and his notes of 27 Dec on the ep03 build.

Any new episode must pass every rule here before it is shown to pk.

---

## 0. The one rule

ONE EPISODE, ONE IDEA. One new thing per episode, and the whole episode is about it.
If a second idea is needed to explain the first, that is a different episode.

The narration and the picture must teach the SAME thing. The worst cut we have shipped had the
voice explaining the parts of the IF function while the cards taught greater-than versus
greater-than-or-equal. Both were correct. Together they were nothing. Check this before
anything else.

---

## 1. The frame and its zones

1080 x 1920, 30 fps, H.264. The drawn page sits inside `#top`, scaled 0.85 and offset 81 px on
x, so frame x = 81 + 0.85 x page x, frame y = 0.85 x page y. The numbers below are frame pixels,
measured from `tutorial/ep03.html`.

| y | zone | what lives there |
|---|------|------------------|
| 0-160 | identity | KM mark, "Excel बेसिक्स", the `TUTORIAL 0N` tag, the eyebrow question and the headline |
| 160-335 | headline | the lesson named once, in 58 px display type, one word of it in red |
| 343-935 | sheet panel | the drawn Excel window: title bar, formula bar, column letters, header row, data rows, the explain card |
| 972-1150 | caption band | one sentence per voice line, HTML, `<b>` and `<code>` allowed, 46 px, two lines maximum |
| 1160-1820 | face slot | 918 x 660 at x 81: pk's lip-synced band. A 496-square clip centred in it sits at x 292, y 1332 |
| 1830-1900 | footer | channel line and the progress dots, one dot per voice line, the current one elongated in red |
| 1900-1920 | bottom safe | nothing instructional; clears the platform's handle and caption |

Nothing instructional may sit under the Reels, TikTok or Shorts buttons: the face slot's right
edge is the limit for anything a viewer has to read.

**Frame 0 is the sheet.** No fade from black, no logo sting, no नमस्कार. The recorded page opens
finished (`html.recorded` disables the entrance transitions) because under a voice an entrance
fade reads as a broken export.

---

## 2. The card sits inside the sheet panel

The explain card is a panel inside the drawn Excel window, not a full-width band under it. It
sits at page 100,700, 880 wide (frame x 166, y 595, w 748), over the grid, with the sheet still
visible around it.

- If a card grows, shrink the card, not the sheet. The sheet never reflows to make room.
- The card never covers the header row, and never covers the value of the cell it is annotating.
- A badge or note that points at a cell goes, in this order: beside the cell, then above it,
  then below it. Beside is preferred, aligned to the cell's right edge with a 6 px gap, because
  a label that covers the row above destroys the evidence it is explaining.
- A cell that holds a long formula clips inside its own cell (`min-width: 0` on the flex item).
  A cell never widens and pushes the columns.

---

## 3. Palette and contrast

The palette is fixed. It is the KM red on a near-black field, with the sheet in Excel's own
colours so it reads as Excel and stays the brightest object on screen.

```
--bg      #08080A    page field
--panel   #101014    card and face-slot panels
--red     #B80000    the brand red: rules, the caption bar, the current dot
--red-hot #FF3B3B    the one emphasis in text
--ink     #FFFFFF    body text
--muted   #8C8C96    secondary text, on dark grounds only
--line    rgba(255,255,255,.10)
Excel:    --xgreen #217346, --xsel #107C41, grid #D8D8D8, header #F1F1F1, cell text #1A1A1A
```

Measured contrast, because on a red field the greys stop working:

- `#FFFFFF` on `#B80000`: 6.91:1. Fine for all text.
- `#FFE5E5` for secondary labels on red: 5.79:1. This replaces `#8C8C96` wherever a label sits
  directly on red.
- `#8C8C96` on red: 2.08:1, which fails. Allowed only inside a `#08080A` inset, where it reads
  6.01:1.
- `#FFC400` is an emphasis colour only, large, on red or inside a dark chip (4.33:1 on red,
  12.53:1 on `#08080A`). On the white sheet it is 1.60:1 and invisible, so yellow never touches
  the sheet.
- On the white sheet the markers are `#B80000`, `#08080A` or `#107C41`, never yellow.
- Excel green `#107C41` may also mark the correct answer inside a card's "सही" inset, so it
  looks like the sheet.

**One emphasis element per card.** Two reds on two unrelated things fails the card.

---

## 4. Type

Mukta only (OFL, already licensed, committed in `tutorial/fonts`). Weights 400/500/600/700/800.
All Devanagari is rendered as HTML/CSS in headless Chromium, never as unshaped text in an
image tool, because conjuncts break.

- Display 56 px and up: line-height 1.30 minimum.
- Card body and labels 30-50 px: 1.38.
- Caption band 46 px: 1.34, two lines maximum.
- Standalone digits: 1.05, `tabular-nums` everywhere.
- Wrap by rendered pixel width, never by character count. Never split a number from its unit
  (४० + अंक). Never wrap inside a formula.
- The font must be proven loaded, not assumed: `document.fonts.check('700 40px Mukta')` must be
  true in the recording browser. A machine with a Devanagari fallback will hide a broken
  `@font-face`; a runner without one renders every glyph as a box. Both have happened here.

---

## 5. Captions: one clock

The caption band and the voice read one clock: `tutorial/episodes/<ep>.timeline.json`. The page
does not decide when a caption appears; `__captions(list)` is armed at boot with the timeline's
own windows.

- One caption window per voice line. `from` is the line's start, `to` is the next line's start.
- The band is never empty under a speaking line, including the last one: the final caption holds
  through the end card.
- The caption says what the voice says at that moment, in the same register. A caption that is
  not spoken is invented text and is banned.
- `scripts/check_captions.py` gates the build: every window covers its line, no gap between the
  first line and the end of the last, and on the frames the band is non-empty and different at
  each line start plus 0.2 s. It fails the build; it never warns.

---

## 6. The script

Eight slots, 48-58 spoken words in total, one breath per line, four to nine words each. The
per-line ranges are flexible; the total is the hard number. The episode's own line count follows
the lesson (ep03 teaches in seven), but every slot below has to be filled by some line.

1. **The contradiction** (4-7 words). A real person or value on screen and the result that should
   not be happening. No preamble. *रामको चालीस अंक छ, तैपनि फेल भयो?*
2. **Not the student's fault** (6-9). Say what is not broken before what is.
   *गल्ती Excel को हैन, माथिको formula मा छ।*
3. **The wrong thing, out loud** (5-9). Quote the offending piece and its consequence in the
   same breath. The viewer hears the bug before seeing the fix.
4. **The one move** (5-8). One physical action, said as an action.
5. **The action and the result** (5-8). The key press, then the change.
6. **The control case** (4-7). The row that correctly did NOT change. Never skip it; it proves
   the fix is a fix and not a blanket pass.
7. **Why it works** (5-9). The rule in plain words, no jargon, no restating what was just shown.
8. **The assignment** (5-8). Hand it back to their own laptop. No summary, no congratulation.

The tutorial's ep03 shape, as built: hook question, where to look, the parts, the one move, the
mistake, the correction, the close. The mistake comes before the fix, and the control row is on
screen at the end.

### Language

- तपाईं and गर्नुस् forms. Not तिमी.
- Drop the written -हो- in imperatives: लेख्नुस्, राख्नुस्, हेर्नुस्, थिच्नुस्, चलाउनुस्.
- Nepali owns the sentence: SOV, Nepali case marking, Nepali verb ending. Never an English
  clause inside a Nepali line.
- English only for screen labels and software actions (Excel, formula, sheet, cell, Enter,
  equal sign, copy, paste), and for the words already printed on screen in that episode.
- An English verb takes a Nepali light verb: Enter थिच्नुस्, सेभ गर्नुस्. Never "Enter press".
- Two English islands per sentence at most, unless reading a literal formula.
- Never switch for words Nepali already owns: अंक, फेल, पास, माथि, पछाडि, गल्ती, दुवै, हेर्नुस्.
- English words in Latin script, never phonetic Devanagari: formula, Excel, Enter, equal sign —
  not फर्मुला, एक्सेल, इन्टर. The only naturalized Devanagari forms are पास, फेल, सेभ.
- An English word carrying a Nepali postposition gets a space: Excel को, formula मा, sheet मा.
- Numbers spoken as words (चालीस), on screen as numerals (४०, 39). Cell coordinates (B4, C4)
  stay Latin in both.
- Never put raw Excel syntax in a spoken line. Raw syntax lives in the formula bar and on cards.

### Forbidden

लेख्नुहोस् / राख्नुहोस् / हेर्नुहोस् (use the -नुस् forms) · उद्धरण · निर्णय गर्न सक्नुहुन्छ and any
course-completion line · त्यसैले (use त्यही भएर) · वा / अथवा (use कि) · समावेश हुँदैन (use पर्दैन) ·
प्रयोग गर्नुहोस् / प्रविष्ट गर्नुहोस् (use चलाउनुस् / राख्नुस् / हाल्नुस्) · पंक्ति, स्तम्भ, कक्ष,
प्राप्तांक (use लाइन, अंक, or point at it) · गलती, गायब, लेकिन, क्योंकि, ध्यान से, सीखो (Hindi) ·
सजिलो छ / सरल छ / तपाईंलाई थाहै छ (never comment on difficulty).

---

## 7. Pacing and beats

- No stretch longer than 2.0 s without a meaningful change. A change counts only if it alters
  about a fifth of the content canvas (sheet plus card): a card swap, a zoom of 12% or more, a
  pan of a row height or more, a high-contrast flip across two rows, or a formula-bar edit.
  A blinking cursor, a caption swap alone, or a 2% drift does not count.
- Never the same card twice in a row, and never three consecutive beats on the same channel
  (card / sheet / framing).
- The payoff lands between 55% and 64% of the file, never at the end. In a 57 s episode the fix
  is visibly complete around 31-36 s.
- The voice is never time-stretched. If a line does not fit its slot, the sleep moves and the
  page is re-recorded; the voice is the clock.
- The picture pads to the voice, never the reverse: a recording a little short of the timeline
  holds its last frame up to 1.5 s; a gap wider than that fails the build.

---

## 8. What must not change between episodes

These are the invariants. An episode may change the lesson, the sheet data, the formula, the
card copy and the headline. It may not change any of the following without pk's word.

1. The frame size, frame rate and the zone map in §1.
2. The palette in §3, and the rule of one emphasis element per card.
3. Mukta, and the type scale and line heights in §4.
4. The card sitting inside the sheet panel, and the no-clipping rules in §2.
5. The caption clock: the timeline is the only source of caption timing, and the band is never
   empty under a speaking line.
6. The eight script slots, the 48-58 word total, the register and the forbidden list in §6.
7. The face slot's geometry (x 81, y 1160, 918 x 660), and that the voice that drives the band
   is the same track that is muxed.
8. The pacing rules and the payoff window in §7.
9. Frame 0 is the sheet: no fade, no logo, no greeting.
10. The gates: `check_captions.py`, the recording-versus-timeline check, and the mark-versus-plan
    check all fail the build rather than warn.

---

## 9. The checklist before anything is shown

1. One idea, and the narration and the picture teach the same one.
2. Every line is spoken, in the approved register, inside 48-58 words total.
3. Every number spoken as a word, every number on screen as a numeral, cell coordinates Latin.
4. No phonetic transliteration anywhere except पास, फेल, सेभ.
5. Card register matches voice register (गर्नुस् against गर्नुस्).
6. The control row that correctly does NOT change is on screen at the end.
7. Every caption line was actually spoken. No invented captions.
8. Payoff between 55% and 64%.
9. No second without a visible change; longest still under 2 s.
10. Devanagari conjuncts correct on every card and caption, checked at full size, with Mukta
    proven loaded in the recording browser.
11. One emphasis element per card.
12. The card does not leave the sheet panel, cover the header row, or clip a cell's text.
13. Nothing instructional under the Reels, TikTok or Shorts buttons.
