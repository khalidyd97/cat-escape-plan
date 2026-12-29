# Cat Escape Plan: game plan

**Status: approved. Version 1 is built and ready for you to play and review.**

## Decided together

| Choice | Decision |
|---|---|
| Story | The cat escapes from the vet |
| Game type | Pure endless, like Subway Surfers: run until you are caught, beat your best score |
| Engine | Godot 4.7.2 (already installed on this computer) |
| First version | Small: one place, core running, then we review it together |
| Opening | Every run starts with the cat breaking out of the vet |

## Also used in version 1 (you can still change these)

| Choice | Used | Why |
|---|---|---|
| Screen | Portrait, 720 x 1280 | Same as Subway Surfers, easy to swipe with one hand |
| Renderer | Compatibility | Runs on Windows, Android and web from one project |
| First place | Back alley behind the clinic | It has vans to run on top of, which is a big part of the fun |
| Look | Anime: painted textures, two-tone shading, ink lines, manga menus | Chosen after version 1, when the simple shapes looked outdated |
| Cat | Biscuit, a ginger tabby | Bright orange is easy to see on every background |

---

## 1. The idea

Biscuit the cat has a vet appointment. Biscuit disagrees and jumps out of the window. The vet, Dr. Cone, runs after the cat holding the plastic **Cone of Shame**. If Biscuit is caught, Biscuit wears it.

You run forward automatically on three lanes, dodge, jump, slide and collect fish. The game gets faster until you make a mistake.

**What makes it its own game, not a copy**
- The Cone of Shame: funny losing screen instead of a plain "game over"
- Cucumbers: they do not stop you, they scare you, and the vet gets closer
- "Whisker!" bonus for dodging at the last moment
- A cardboard box instead of a hoverboard
- Nine lives instead of keys

---

## 2. Version 1: the small first version

**In**
- Opening scene: Biscuit breaks out of the vet (section 3)
- One place to run in: the back alley
- Biscuit running, changing lane, jumping, sliding
- Dr. Cone chasing
- 5 obstacles: low, high, block, van, cucumber
- Fish to collect
- Speed that increases
- Score, fish count, best score (saved)
- Start screen, pause, game over screen with the cone
- Keyboard and swipe controls
- Basic sound effects

**Not in yet:** power-ups, shop, other cats, missions, lives, music, other places. They come after you have played version 1 and told me what to change.

**Version 1 is finished when**
1. You can start, watch or skip the break-out, run, get caught and restart without a problem.
2. Every random track can be survived (checked by an automatic test).
3. It draws fast enough for 60 frames per second on this computer.
4. You have played it and said what feels good and bad.

---

## 3. Opening scene: the break-out

The start screen is already inside the vet's room, so there is no loading and no cut. Biscuit sits on the exam table under the title. Pressing Start makes the scene play, and it flows straight into the run.

**Full scene, about 5 seconds (first run each time the game is opened)**

| Time | What happens | Camera |
|---|---|---|
| Start screen | Biscuit sits on the exam table, tail flicking. Dr. Cone stands behind with their back turned, getting something ready | In front of the cat, slow drift |
| 0.0 s | Dr. Cone turns around, holding up the Cone of Shame | Same view |
| 0.8 s | Biscuit looks at the cone, then straight at the player. Eyes go wide, ears flat | Quick zoom to the face |
| 1.6 s | Biscuit jumps off the table and knocks over a tray. Dr. Cone reaches out and misses | Pulls back to the side |
| 2.4 s | Biscuit smashes through the window. Big toy-like glass pieces fly, in slow motion for a moment | Follows the cat out through the window |
| 3.4 s | Biscuit lands in the alley, slides a little, and starts running | Swings around behind the cat |
| 4.2 s | Dr. Cone bursts out of the back door, cone in hand | Normal running view |
| 5.0 s | You have control | Normal running view |

**Short version, about 1.5 seconds (when you press Run again)**
Biscuit bursts out of the window, lands and runs. Every run still starts with the break-out, but nobody has to wait.

**Rules**
- Tap or press any key to skip to the landing.
- Distance and score start counting when Biscuit lands.
- No obstacles appear until 2 seconds after you get control.
- The vet's room is removed from memory once it is behind you.

**Vet's room props:** exam table, scale, medicine shelf, cat poster, eye chart with fish on it, lamp, window with blinds, back door to the alley.

---

## 4. Controls

| Action | Keyboard | Phone |
|---|---|---|
| Change lane | Left / Right, or A / D | Swipe left / right |
| Jump | Up, W or Space | Swipe up |
| Slide | Down or S | Swipe down |
| Fast drop | Slide while in the air | Swipe down in the air |
| Pause | Esc or P | Pause button |

Feel rules:
- A swipe works as soon as the finger moves, not when it lifts.
- A jump pressed slightly before landing still counts.
- You can change lane in the air and jump straight out of a slide.

---

## 5. Movement numbers (starting values, tuned after you play)

| Value | Setting |
|---|---|
| Lane spacing | 2.2 m |
| Start speed | 14 m/s |
| Top speed | 28 m/s, reached slowly |
| Lane change | 0.16 s |
| Jump | 2.0 m high, 0.62 s in the air |
| Slide | 0.62 s |

---

## 6. Obstacles in version 1

| Obstacle | In the alley | How to beat it | If you hit it |
|---|---|---|---|
| Low | Cardboard boxes | Jump | Caught |
| High | Washing line with clothes | Slide | Caught |
| Block | Dumpster | Change lane | Caught |
| Van | Delivery van, some with a ramp | Go around, or run up and along the roof | Front: caught. Side: stumble |
| Cucumber | On the ground | Jump or dodge | Stumble |

**Stumble:** the vet gets very close for 5 seconds. A second stumble in that time and you are caught.

---

## 7. Fair track rules

1. One lane is always possible to survive, and it moves by one lane at most between rows.
2. Space between rows is measured in time: 0.95 s at the start, never below 0.62 s.
3. There is always landing space after a van.
4. The first 120 m after the break-out is easy and teaches dodge, jump and slide one at a time.

---

## 8. Score

- 1 point per metre
- 5 points per fish
- 25 points per "Whisker!" near miss
- Best score is saved

---

## 9. Look and sound

Anime style since 28 December 2026. Rules, speeds and difficulty did not change.

- **Paint:** photo textures are flattened into brush-like colours by `tools/paint.py`. Light falls in two tones with a hard edge and purple shade.
- **Ink:** characters and obstacles have a dark outline. The scenery gets thin lines from a screen shader.
- **Street (28 December 2026):** colourful cartoon houses and street things from KayKit City Builder Bits, on a plain road with lane lines, zebra crossings, light bulbs, washing lines and fire escapes. Some windows are lit. The clinic is mint, with green cross signs and the back door the chaser runs out of. `tools/street_paint.py` makes the colours, `tools/build_street.gd` builds the pieces. The older brick alley is in git and in `backup/old_street`; `tools/paint.py` would make its pictures again.
- **Biscuit:** large drawn eyes with four moods: determined, shocked, dizzy, and sad with tears. His poses are held at 18 drawings per second. He slides flat with arms and legs stretched out fully. He stretches in jumps, leaps and lane changes, and squashes when he lands. Since 28 December 2026 he is an anime kitten with a round head, a small muzzle, cheek fluff, a red collar and a gold bell. His shape is made by `tools/build_kitten.py`; his colours and face are drawn in `shaders/kitten.gdshader`. He is also on the clinic posters and the LOST CAT posters in the alley (`tools/poster_cat.gd`, then `tools/posters.py`).
- **Shino:** the clinic's helper and the chaser at first: long dark hair, blue bow, swinging hair and skirt, a small cat-sized cone. She only wants to help. The button "Chased by ..." on the start screen changes between her and Dr. Cone; the choice is saved. Both follow the same rules, so the game is equally hard.
- **Dr. Cone:** mad scientist with wild purple hair and shining round glasses.
- **Story effects:** black-and-white impact frames when the window breaks and when Biscuit is caught, a short freeze when he is caught, sudden close-up, speed lines, sweat drops, dust puffs, red spikes at the edges when Dr. Cone is close.
- **Menus:** slanted ink-edged letters and buttons, shouted-word balloons, and the vet's pink form with printed dots.
- Sounds: jump, slide, fish, stumble, meow, caught, glass breaking, the vet shouting (a funny made-up voice, no real words).

## 10. How it is built in Godot

| Part | File |
|---|---|
| Main scene and game state | `scenes/main.tscn`, `scripts/game.gd` |
| Movement and collision rules | `scripts/rules.gd` |
| One run: score, fish, stumbles | `scripts/sim.gd` |
| Break-out scene | `scripts/intro.gd` |
| Biscuit: movement, then the anime look on top | `scripts/cat_motion.gd`, `scripts/player.gd` |
| Random track and fair rules | `scripts/track.gd` |
| Obstacle, fish, street and vet room models | `scripts/models.gd`, `tools/build_street.gd`, `assets/models/`, `assets/art/` |
| Sky, light, colours | `scripts/stage.gd`, `shaders/` |
| Flying glass, dust, sparkles | `scripts/burst.gd` |
| Dr. Cone: movement, then the anime look on top | `scripts/vet_motion.gd`, `scripts/chaser.gd` |
| Shino: his movements copied to her bones, hair, skirt, face | `scripts/shino.gd`, `shaders/shino.gdshader`, `tools/build_shino.py` |
| Flat paint, ink lines, spikes | `scripts/look.gd` |
| Speed lines, impact frames, sweat drops | `scripts/fx.gd` |
| Menus and score display | `scripts/ui.gd` |
| Sound | `scripts/sfx.gd` |
| Best score | `scripts/save.gd` |
| Automatic tests | `tests/`, run all with `tests/run_all.ps1` |

- The track is made in short pieces ahead of the cat and removed behind it, so the game can run forever.
- Objects are reused instead of created again, which keeps it smooth on phones.
- `scripts/cool.gd` keeps phones cool: 60 pictures per second while running, 30 on the start and result screens, none while paused; the 3D picture is 800 dots wide, with one shadow map and no soft glow. `tests/heat.gd` measures what each part costs. Add `-- --phone` to see the phone settings on a computer.
- The rules are separate from the graphics, so tests can check many random tracks quickly.

---

## 11. After version 1

| Version | Adds |
|---|---|
| **2** | 4 power-ups (yarn magnet, catnip zoomies, golden tuna double score, cardboard box shield), music, nine lives to continue after being caught |
| **3** | More places that change as you run: clinic, rooftops with gaps, fish market, harbour. Moving obstacles such as scooters and robot vacuums |
| **4** | Shop with 6 cats, power-up upgrades, missions that raise your score multiplier |
| **5** | Android release, daily challenge, leaderboard |

---

## 12. Build order for version 1

1. Godot project, camera, lanes, and the cat running, jumping and sliding
2. Obstacles, crash and stumble rules, random track
3. Fairness test
4. The vet, fish, score and speed
5. Alley scenery, lighting, animation
6. Vet room and the break-out scene
7. Start, pause and game over screens, sound
8. Play-test and fixes, then you play it
