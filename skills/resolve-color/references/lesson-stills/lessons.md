# Grading lesson index

Two lessons by two colourists. Use these timecodes to locate the steps in your own copy of each lesson.

- **Secrets**: "5 Color Grading Secrets That Make Pro Filmmakers Stand Out" (7 min, English captions).
- **Masterclass**: "How I Grade this Ad" (13.6 min). Its only caption file is an Arabic translation, so the timings and wording below come from that and from what is on screen.

## 01 Secrets 1: add saturation without wrecking luminance or hue

- 0:40: normal saturation drags highlights and mids on the waveform

- 1:03: right-click Color Space, set HSV; Channels, turn off 1 (hue) and 3 (value)

- 1:25: Gain now only adds saturation, waveform barely moves

- 1:38: without / with saturation, skin stays clean

- 1:44: result frame

## 02 Secrets 2: Editable Splines for a smooth S-curve and milky shadows

- 1:52: Curves: three-dot menu, Editable Splines on

- 2:06: lift the shadows, pull the highlights down for the soft compressed look

- 2:30: detail comes back in the shadows, still has contrast

## 03 Secrets 3: Color Slice keys a colour with no mask

- 2:48: pick the Yellow slice, drag the hue slider

- 2:55: jacket keyed cleanly, no mask, no qualifier

- 3:08: hue pushed to red

- 3:16: saturation and brightness sliders on the same slice

## 04 Secrets 4: Layer Mixer nodes (Opt+L) protect a keyed area

- 3:30: add a node (Opt+S) then a layer node (Opt+L)

- 3:50: key and grade the skin tone in the top layer

- 4:08: later adjustments hit only the background, skin is protected

- 4:40: without layer nodes a later change wrecks the skin grade

## 05 Secrets 5: put the LUT on the last node, grade the log underneath

- 5:40: LUT on the first node: later changes work on already-converted colour

- 5:55: LUT moved to the last node, grading the original S-Log3

- 6:15: Color Warper with LUT first: colours already choked to the edge

- 6:28: LUT last: room left to push, colour is maxed only at the end

- 6:42: result

## 06 Masterclass: the finished Christmas ad look to aim at

- 10:00: graded frame after the parallel nodes, warm practicals, skin and scarf controlled

- 13:05: final frame with Dehancer on

## 07 Masterclass: the 17-node tree (3 serial, 4 parallel, 3 serial, 4 parallel, 2 end)

- 0:55: full node tree

- 1:12: tree with the graded image and scopes

- 3:10: extra nodes kept after the Rec.709 CST for halation, grain and similar

## 08 Masterclass: ungraded flat log vs graded (Shift+D bypass)

- 1:15: flat ungraded camera log

- 1:20: still flat, scopes show the log range

- 1:09: graded

## 09 Masterclass: colour management by CST, not automatic

- 1:55: project settings: DaVinci YRGB, no automatic colour management

- 2:05: timeline space DaVinci WG/Intermediate, output Rec.709 Gamma 2.4

- 2:30: first node CST: camera log and gamut in, DaVinci Wide Gamut Intermediate out

- 2:55: tree after the first CST

- 4:03: CST back to Rec.709 Gamma 2.4 placed before the last nodes

## 10 Masterclass: read the scopes, play the clip, set exposure, check skin

- 4:18: scopes first: the flare is just the lamp

- 4:56: HDR wheels, Global exposure raised a little

- 5:15: saturation trimmed, watching the scopes

- 5:45: skin check on the vectorscope skin line

## 11 Masterclass: Kodak 2383 film print LUT as a compound node near the end

- 6:10: print LUT added after the base grade

- 6:35: Show Compound Node: gamma 2.4 out, Cine Film Log in, print LUT

- 6:50: on / off

## 12 Masterclass: tame the lamp with a window, Highlights and Gain, then warm it

- 7:10: before the fix, the lamp is blown out

- 7:30: soft window, scopes moved aside

- 7:50: Highlights lowered

- 7:56: Gain lowered a little

- 8:15: result, node toggled on and off

## 13 Masterclass: parallel nodes, lift the subject then the inverted outside

- 8:45: start of the parallel section, subject before the lift

- 9:05: soft window around the subject, lifted with Gain

- 9:25: invert the window feed into the next node for the outside

- 10:00: both combined

## 14 Masterclass: fix a hot red scarf, qualifier, protect skin, Sat vs Lum curve

- 10:05: scopes show the red peak

- 10:30: 3D qualifier on the scarf

- 10:45: matte cleaned up

- 11:05: tracked window protecting the skin

- 11:20: Curves Sat vs Lum, flat

- 11:45: pull luminance down where saturation is highest

- 11:50: after

## 15 Masterclass: film halation, bloom and glow after the Rec.709 node, kept subtle

- 12:25: Dehancer node after the 709 conversion

- 12:58: Dehancer panel, halation and glow

- 13:02: glow around the face

- 13:15: settings at low strength


## How this reads for our RED footage (a reading, not from the videos, not tried on our footage)

- Both lessons grade from camera log (ARRI LogC in the masterclass, S-Log3 in Secrets). For R3D the same idea applies with the RED log and gamut as the CST input. Set that up in the first node and keep the output conversion near the end (stills 05, 09).
- Keep the print or look LUT last, so every node above it works on the wide, unclipped image (stills 05, 11).
- Skin: protect it with a tracked window or a layer node while the rest is pushed (stills 04, 14).
- Fix hot practicals and over-saturated reds with a window plus Highlights, Gain and Sat vs Lum, not with a global move (stills 12, 14).
- The masterclass ad is warm, bright and saturated by brief. Match the look to our own brief before copying any numbers.
