<img src="app/web/icon.svg" width="96" height="96" alt="">

# WhyDiscard

[中文](README.md) · [English](README.en.md) · [日本語](README.ja.md)

**Other AIs tell you what to discard. This one tells you why.**

WhyDiscard is a post-game review app for riichi mahjong. It is free, open source and runs on Windows, for four-player and three-player games. Besides showing what the AI would discard, it changes the conditions in the game record, has the AI rate the position again, and measures how much riichi, scores, dealership, dora and other factors weighed in that decision. You can also write down the reason you had at the time and have it tested.

**[Download the installer](https://github.com/liberscape/whydiscard/releases/latest)** · [An example](#an-example) · [What it does](#what-it-does) · [How it works](#how-it-works) · [How reliable it is](#how-reliable-it-is) · [Known limits](#known-limits) · [Install and use](#install-and-use) · [Privacy](#privacy-and-network-use)

![Review page: table and hand on the left, timeline and factor chart on the right](docs/images/replay-en.png)

All screenshots on this page come from the sample record included in the app. It is an AI self-play game, not a game between real people.

## An example

The picture above shows turn 13 of South 3. You are the dealer, in last place with only 6600 points, and both Toimen and Shimocha have declared riichi. You discarded East. The AI slightly prefers 3s.

A typical explanation would say "you have to balance efficiency and defense". WhyDiscard breaks that balance into numbers:

| Factor | Effect | Meaning |
|---|---|---|
| Position with riichi | **−3.95** | Facing two riichi, with the factors below left out, the AI leans toward folding |
| Score situation | **+3.46** | Last place with 6600 points pushes the AI to attack |
| Turn count | **+0.64** | On turn 13, compared with turn 7, the AI is more willing to attack |
| Endgame timing | +0.30 | Under 0.5: no clear effect |
| **Total** | **+0.45** | The two sides are very close |

Positive numbers favor discarding 3s (push). Negative numbers favor discarding East (fold). The results show three things:

- Against two riichi the position itself leans toward folding. The score situation brings it back to about even. The total is under 0.5, so discarding East was not a mistake.
- If all four players had the same score, the AI would clearly switch to East: the total goes from +0.45 to −3.61.
- Without the two riichi, the AI would prefer 3s much more strongly: the total becomes +4.60.

These numbers are not made up by a language model. They are computed again after the record is changed.

## What it does

### Replays the whole game step by step

- Step from the first deal of East 1 to the end of the game. Hands, discards, calls, dora and scores are all on the table. You can play it automatically or jump by turn or by round.
- Your discard has a black frame, and the AI's first choice has a colored one. The taller the bar above a tile, the more the AI wants to discard it.
- The timeline lists every choice you made. Colors separate choices that match the AI, choices that differ and clear mistakes, a background band marks push/fold spots, and each round ends with its result. Click a mark to jump there.
- When a game opens, the three decisions that differ most from the AI are listed first, so you do not have to search for them.
- At the end of each round you see the winning hand's yaku, han, fu and points.
- Games you have analyzed are listed on the home page, so you can reopen them without analyzing again.

### Breaks down any two choices

By default it compares pushing with folding, but you can pick the two sides yourself. On any of your decisions you can compare any two discards, or a call or riichi against passing. If you pick a tile the AI hardly considers, the app warns you that the numbers are less reliable.

### Tests the reason you had

Write one sentence about why you made that choice, or ask "What if…?". An LLM (large language model) turns the sentence into changes that can be tested, the program changes the record and computes it again, and the LLM explains the results.

![Testing a reason: it partly holds, with the numbers before and after two tests](docs/images/ask-en.png)

In this picture the numbers of the two tests were really computed by the app. The LLM's text comes from a simulated service used for testing. It was written in advance and does not show how good a real LLM is.

To keep the LLM from making things up:
- It has to write down its predictions before it can see any recomputed result.
- Every number in its explanation must match the computed results (repeating your own words is fine), and an effect under 0.5 may not be given as a reason. Text that fails is sent back. If it keeps failing, the program writes the explanation itself from the numbers.
- Whether the verdict can be "holds", "partly holds" or "does not hold" is decided by the recomputed results, not chosen freely by the LLM. If even one test contradicts your reason, the verdict cannot be "holds".

This feature needs your own LLM connection: any service compatible with the OpenAI format, or one on your own computer. Everything else works without it.

### Reviews three-player games too

![Reviewing a three-player game: a table for three, the North tiles set aside, and a factor chart with two kita factors](docs/images/sanma-en.png)

Everything that works for four-player games works for three-player games as well: replay, list of mistakes, factor charts, comparing any two choices, testing your reasons and several AIs side by side. The app recognizes the number of players when you open a log.

- Declaring kita is a choice like any other, and the AI judges whether you should.
- There are two more factors: "Your kita" and "Riichi player's kita".
- Three-player games need their own AI. Hakugin is recommended, and Miai's three-player model works too. You pick the AIs for four-player and three-player games separately.

### Compares several AIs at once

![Three AIs side by side, each with its own color on the hand and in the factor chart](docs/images/compare-en.png)

You can switch to another open-source mahjong AI, or pick two or three and see them side by side. Decisions where the AIs disagree are marked. That is useful to know: if even the AIs disagree, there is little point in memorizing one answer.

### Lets you see every step

<img src="docs/images/trace-en.png" width="620" alt="Process view: every step taken by the program and the LLM">

"View process" lists everything the program has done since the record was imported, including the exact text sent to the LLM, its thinking (if the provider returns it), its raw replies and the statements the program rejected. You can export the whole log.

### And more

- Switch between Chinese, English and Japanese at any time.
- AI colors, button size, layout, keyboard shortcuts and the definition of a clear mistake can all be changed, and most things shown on screen have a switch.
- Under "Advanced" you can turn on manual reruns: change scores, your hand, discards or the dora indicator yourself and see how the AI reacts.

<img src="docs/images/settings-en.png" width="720" alt="Settings page">

## How it works

```mermaid
flowchart TD
  A[Import a record] --> B[AI rates each of<br>your choices]
  B --> C[Find push/fold spots]
  C --> D[Remove factors,<br>try every combination]
  D --> E[AI rates them again]
  E --> F[Effect of each factor]
  G[Your reason] --> H[LLM proposes tests,<br>predicts first]
  H --> E
  F --> I[LLM explains,<br>program checks numbers]
```

1. **Rating.** The AI gives every available choice a score. The gap between two choices is the "total".
2. **Finding push/fold spots.** When someone else has declared riichi (or nobody has, but one player has three or more calls) and you have not, a decision is broken down automatically if you and the AI chose differently, or if the attacking tile and the safe tile are not the same. It is marked as a push/fold spot when one side is clearly more dangerous than the other.
3. **Removing factors.** For example, it levels the four scores, replaces the dora or removes one player's riichi. Every changed record has to pass a rules check first. Illegal ones are not used.
4. **Trying every combination.** Four factors give 16 combinations, and the AI rates each one. A factor's effect is its average contribution over the combinations (its Shapley value).
5. **Taking the riichi as given.** There is no push/fold question until someone declares riichi, so if a riichi is ranked together with scores and dora it almost always comes first, which tells you nothing. By default, the other factors are compared using only the combinations where the riichi is still there. They add up, together with "position with riichi", exactly to the total. What the total would be without the riichi is written below the chart. You can switch back to ranking everything together in the settings.
6. **Checking whether danger is the reason.** The dangerous tile is made genbutsu against the opponent and the position is computed again. The opponent is the riichi player or, when nobody is in riichi, the player with three or more calls. A large change means the danger of that tile is the key point. A small one means it is something else. If no tile in that player's discards can be swapped, this step is not possible and the app leaves the sentence out.
7. **Reducing error.** Swapping the suits does not change what a hand means, but the AI's scores move slightly. So each position is computed with 6 suit arrangements and averaged. About 0.2 of variation remains, which is why anything under 0.5 is labeled "no clear effect". Once the four scores are levelled, your place among the tied players would depend only on your seat, so the possible places are also used in turn and averaged. On positions that vary more, the limit rises to twice the variation; you can turn this off in the settings. Some factors have no clear effect on average, yet removing just that one changes the total a lot. A note below the chart points these out.

The factors it can separate are each player's riichi, each player's calls, the turn count, the score situation, endgame timing, being the dealer, the riichi player being the dealer, a player with three or more calls being the dealer (when nobody is in riichi), and dora in your hand. Three-player games add your own kita and the riichi player's kita.

**How calls and the turn count are separated.** For calls, the app assumes that player never called, with the same discards; a player's calls become a separate factor from two calls on. For the turn count, it assumes a few turns earlier. This applies from turn 9 on, and a note below the chart says which two turns are compared. Both keep your hand, every kind of tile you can draw to improve it, and the safety of every number tile the same, so what is measured is the calls or the turn count and nothing else. You can turn both off in the settings.

Step 7 describes four-player games. Three-player games have no 2–8 of characters, so only 3 or 4 arrangements are possible. With Hakugin the variation is only about 0.03; the limit is still 0.5.

For more detail see the [technical notes](docs/技术说明.md) (Chinese only).

## How reliable it is

Experiments came before the app. The full results, including what failed, are in the [experiment report](docs/实验结论.md) (Chinese only).

**What holds up:**
- Removing a riichi changed the AI's first choice in 43.4% of positions, while merely swapping suits changed it in 4.1%. The effect of the changes is far larger than the error (3000 positions with a riichi on the table).
- Adding up single-factor results predicts whether the AI pushes or folds in combinations that were not computed separately, with 92.7% accuracy. Guessing from each factor's average gives 76% (2904 combinations).
- Common rules of thumb often fail in a specific hand. Take "in third place from South 3 on, attack more". It is true on average, but in 284 hard spots it clearly favored attacking in only 38%, made no difference in 49% and favored defending in 13%.
- Calls and the turn count, separated since 0.5.0, were tested the same way, on 1238 hard spots from AI self-play and 5992 combinations that include them. The same prediction was right 95.5% of the time, against 83.7% when assuming they have no effect. Among hard spots with a riichi on the table, 42% used to show no clear factor besides the riichi. Now it is 27%.
- Three-player games were tested separately, on 411 hard spots from Hakugin's self-play (no games between people). The same prediction was right 95.7% of the time, against 88.2% when guessing from averages (5369 combinations). The samples differ, so these figures cannot be compared directly with the four-player ones.

**What does not:**
- Using this method to diagnose the cause of simple mistakes. In a test on 2823 mistakes with known causes, treating "the first choice changed when the condition changed" as the cause was right only 42% of the time, and it found a "reason" for 38% of random slips. So the app does not draw such conclusions. It only reports how large each factor is in push/fold spots.

**What has not been shown:**
- There is no evidence that using it makes you a better player.
- The experiments only show that it describes the AI's preferences accurately, not that the AI's judgement is right.

## Known limits

- **The numbers are the preferences of the AI in use, not points and not the correct answer.** Another AI may weigh things differently.
- Whether discards came from the hand or were just drawn, and signs of a flush, cannot be separated yet. They are all part of "position itself". So are a single call and the turn count before turn 9, because their effect is mostly too small or cannot be measured reliably.
- "Someone's calls" measures the whole effect of having called. It is not divided further into speed, value and yaku. Once the calls are removed, the tiles in them are no longer visible, so the safety of a few honor tiles and the number of tiles left to draw can differ by one or two.
- In some decisions there is no clean way to separate a factor. It is then left out, and a note below the chart says so. For example, when the dora is also in another player's calls, the dora in your hand cannot be removed on its own.
- Most of the hard spots in the experiments came from AI self-play. For four-player games only Mortal 298k was tested; for three-player games it was mainly Hakugin.
- **In east-only games, the numbers get less reliable toward the end.** Apart from Miai, the four-player AIs and Hakugin assume an east-south game with the South round still to come, so they underrate scores and placement. In a test with four-player east-south logs, making Mortal 298k treat South 4 as East 4 changed its first choice in 16.8% of 143 positions. The app tells you when a game is east-only. When Miai analyzes an east-only game, "endgame timing" is separated from East 2 on. The other AIs do not know the game is east-only, so for them it cannot be separated.
- Mahjong Soul and Tenhou games are supported, four-player or three-player. Other platforms are not. Mahjong Soul games are handled under the ranked-match rules and must be saved with the companion script. Tenhou games follow the rules recorded in the log (red fives, open tanyao). Friendly games with custom starting points (anything other than 25000 for four players or 35000 for three) are not supported.
- **Tenhou support is new in 0.4.0.** It was checked against 39 real logs from the Houou (Phoenix) tables (21 four-player, 18 three-player; 328 hands, 283 wins): what each player sees is consistent, the scores carry over from hand to hand, and the han, fu and yakuman all match Tenhou's own record. Tables without red fives or without open tanyao, and `.mjlog` files, were only tested with made-up logs. If a log does not open or something looks wrong, please open an [issue](https://github.com/liberscape/whydiscard/issues). The log ID is enough; do not attach the file.
- **Three-player support is new in 0.3.0 and has seen little real use.** It was checked against 4 three-player Mahjong Soul games published online (friendly rooms against computer players, 14 hands): everything was read completely, and the han and fu of every win matched Mahjong Soul's own record. Those games contain no exhaustive draw, though, and no three-player game has yet been saved from the actual Mahjong Soul page. If a log does not open or something looks wrong, please open an [issue](https://github.com/liberscape/whydiscard/issues).
- Yaku, han and fu are worked out from the hand and shown only when they match the points in the log. The exact number of ura dora needs a log saved with script 0.4.0 or later. For older logs it is inferred from the points, and from mangan up it may only be a range. Wins with liability payment (pao) show no han and fu.
- The LLM's numbers are checked, but its wording can still mislead. Trust the factor chart and the test results first.
- Not tested yet: computers running Windows 10, old CPUs without AVX2, and 125% or 150% display scaling. The installed version has only been tested with a simulated LLM service; real services have only been tried when running from source. The Mahjong Soul script has only been tried on the Chinese server, not on the international or Japanese ones.
- The English and Japanese texts have not been checked by native speakers.

## Install and use

You need 64-bit Windows 10 (1809 or later) or Windows 11, a CPU with AVX2 (most Intel and AMD CPUs made after 2013) and about 600 MB of disk space. You do not need Python, any other software or administrator rights.

### 1. Install

Download `WhyDiscard-<version>-setup.exe` from the [Releases page](https://github.com/liberscape/whydiscard/releases/latest) and run it. The installer is available in Chinese, English and Japanese.

**Windows will show a blue "Windows protected your PC" screen.** The installer has no code signing certificate. A certificate costs money every year, and this project takes none. Click "More info", then "Run anyway". If you want to be sure, compare the SHA-256 on the release page (`Get-FileHash` in PowerShell) or [build it from source](#run-from-source).

### 2. Add the AI weights

<img src="docs/images/guide-en.png" width="720" alt="Instructions shown the first time the app is opened">

The weights are the file that holds a trained AI. Other people trained and published them, so they are not included here and you need to download them once (125 MB for four-player games, 95 MB for three-player games; one of the two is enough to start). The first time you open the app, it shows the download link and the steps. Drop the file into the window, and the app checks that it matches the published file. The download pages are on Hugging Face (four-player) and GitHub (three-player), which can only be reached through a proxy in some regions, such as mainland China.

### 3. Open the sample or import your own game

To start right away, click "Four-player" or "Three-player" next to "No log yet? Try the sample" on the home page. To analyze your own games, it depends on where you play.

**Mahjong Soul** needs a browser script that saves the logs:

1. Install the [Tampermonkey](https://www.tampermonkey.net/) extension and turn on "Allow User Scripts" in the extension's details page. Without it the script does not run and shows no message.
2. Install the script from the link under "How to save a log from Mahjong Soul" on the home page.
3. Reload Mahjong Soul and open the replay of a four-player or three-player game. A `.json` file is downloaded automatically. Drop it into WhyDiscard.

If nothing happens, see the [script notes](userscript/README.en.md).

> **Account risk**: the script only reads records you open yourself, sends no extra requests to the server and does not record login information. Even so, Mahjong Soul may not approve of it, so there may be a risk to your account. Please decide for yourself whether to use it.

**Tenhou** needs no script. Use either of these:

- By link: open "How to open a log from Tenhou" on the home page, paste the address of the log (`https://tenhou.net/0/?log=…`) and click "Open". The app downloads that one log from Tenhou.
- By file: drop a `.mjlog` saved by the Tenhou Windows app, or JSON exported from [tenhou.net/6](https://tenhou.net/6/), into WhyDiscard.

> **Tenhou holds the copyright to its logs and forbids redistributing them** (see [Tenhou's manual](https://tenhou.net/man/), in Japanese). Please use them for review only, and do not send the files to others or post them online.

### 4. Set up an LLM (optional)

Enter your provider's address, key and model name under "LLM connection" in the settings. Your provider bills you directly, and this project is not involved. A question usually takes 2 calls, or a few more if the text fails the checks. There is a token limit per question, which you can change.

### Uninstall

Uninstall it under Settings → Apps in Windows. The uninstaller asks whether to delete your data and keeps it by default.

## Privacy and network use

- All analysis runs on your computer. There is no account, no usage tracking and no automatic update check. To look for a new version, click "Check for updates" under Settings → About.
- The app goes online in only four cases: when you use the LLM, it connects to the provider you entered; when you choose to install an extra component, it downloads from the official GitHub, PyTorch and Python sources; when you click "Check for updates", it looks up the version number on this project's GitHub releases page once; when you paste a Tenhou log link and click "Open", it downloads that one log from Tenhou, sending only the log ID.
- The window uses Microsoft Edge WebView2, which is part of Windows. Microsoft decides what WebView2 itself sends. Your script manager checks this project's GitHub repository for script updates, which you can turn off in Tampermonkey.
- Only the position, the computed numbers and what you write are sent to the LLM, never player names.
- Your data is kept in `C:\Users\<user name>\.nazekiru`: settings, analyzed games (including the players' nicknames), weights and components. You can delete game records one by one or all at once, or turn them off in the settings.
- Your LLM key is stored encrypted in `llm.json` in that folder. Only your Windows account on this computer can decrypt it, so you need to enter it again on a new computer. This protects the file if someone else gets it, but not against malware running on your computer.

## Supported mahjong AIs

Four-player games use Mortal 298k by default, and Hakugin is recommended for three-player games. Download other weights from their original pages, put them in the folder opened by "Open model folder" in the settings, and follow each license:

| AI | Download page | License |
|---|---|---|
| Mortal 298k | https://huggingface.co/VoidShine/mortal-298k | AGPL-3.0 |
| Mortal v3 b40c192 | https://huggingface.co/hhim8826/mortal3-b40c192 | AGPL-3.0 |
| Mortal S42 | https://huggingface.co/haor/Mortal-S42 | Apache-2.0 |
| Mortal style (style fine-tunes) | https://huggingface.co/jjeyxb/mia-mortal-style | AGPL-3.0 |
| Mortal 582500 | https://huggingface.co/Yuchen1457/mortal-582500 | AGPL-3.0 |
| Miai (Miai Mahjong by nanomena, https://riichi.miai.moe/ ) | https://github.com/nanomena/mikiri/releases | Model: Miai Model License 1.0; Mikiri engine: MIT |
| Janri v1 (GrandDuke1106) | https://github.com/GrandDuke1106/Janri/releases | MIT |
| RiichiLM (Draft12138) | https://huggingface.co/Draft12138/RiichiLM-Base | Code: Apache-2.0; weights: CC-BY-NC-4.0 (non-commercial) |
| Akochan (critter) | https://github.com/critter-mj/akochan | akochan terms of use (non-profit) |

For three-player games:

| AI | Download page | License |
|---|---|---|
| Hakugin (Nagarashima): download `hakugin-v8-boost1b-best.pth` | https://github.com/Nagarashima/sanma-mahjong-ai-hakugin/releases | Engine: AGPL-3.0-or-later (included with the app); weights: CC-BY-NC-SA-4.0 (non-commercial) |
| Miai's three-player model, such as `riichi-3p-2612.safetensors` | https://github.com/nanomena/mikiri/releases | Same as Miai above |

Most other Mortal weights (v1 to v4) are recognized too. Miai needs its Mikiri engine (win-x64.zip on Windows) next to the model. The four-player and three-player models are two separate files. Using several AIs at once is slower and uses more memory, and the app tells you roughly how much slower. Factor charts are computed in the background, so you can look at other things meanwhile.

Some AIs need an extra runtime that the installer does not include. The app offers it the first time you pick such an AI, installs it with one click into your data folder without touching other programs, and lets you remove it at any time:
- RiichiLM needs the PyTorch runtime: the CPU version is about a 0.2 GB download; with an NVIDIA GPU the GPU version is recommended (about 2 GB, 3–4 times faster).
- Miai runs on the CPU by itself. With the GPU version of the PyTorch runtime installed it switches to the GPU automatically: same results, factor charts 3–4 times faster.
- Akochan runs on the CPU only and is much slower than Mortal. Its page offers only source code, so for now you have to build it with `packaging/build_akochan.sh`. If you publish results computed with Akochan, do so only non-commercially and credit Akochan.

## Run from source

You need Windows, Python 3.13, Node 18 or later, Rust and the Visual Studio C++ build tools. Run these commands in order. The second to last one opens the app (add `--browser` to use your browser instead), and the last one builds the installer.

```
git clone https://github.com/liberscape/whydiscard.git
cd whydiscard
git clone https://github.com/Equim-chan/Mortal.git vendor/Mortal
git -C vendor/Mortal checkout 0cff2b52982be5b1163aa9a62fb01f03ce91e0d2
git clone https://github.com/GrandDuke1106/Janri.git vendor/Janri
git -C vendor/Janri checkout 30bb9d7782bf63a47a954131b2ae59ab70883a4c
git clone https://github.com/nanomena/mikiri.git vendor/mikiri
git -C vendor/mikiri checkout b60a57b7db9b3b7c559ee2616c01f5b613d0826f
git clone https://github.com/Nagarashima/sanma-mahjong-ai-hakugin.git vendor/hakugin
git -C vendor/hakugin checkout 7fe7ee2
cargo build -p libriichi --lib --release --manifest-path vendor/Mortal/Cargo.toml
cargo build --release --manifest-path prototype/janri/Cargo.toml
cargo build --lib --release --manifest-path vendor/hakugin/libriichi/Cargo.toml
copy vendor\Mortal\target\release\riichi.dll vendor\libriichi.pyd
mkdir vendor\sanma
copy vendor\hakugin\libriichi\target\release\libriichi.dll vendor\sanma\libriichi.pyd
copy prototype\janri\target\release\nazekiru_janri.dll vendor\nazekiru_janri.dll
pip install -r prototype/requirements.txt
npm install --ignore-scripts --prefix prototype
python -m app
python packaging/build.py
```

| Folder | Contents |
|---|---|
| `app/` | The app itself: local server, interface, LLM part, tests |
| `prototype/` | Core algorithm: read and change records, run the AIs, compute factors |
| `userscript/` | Browser script that saves Mahjong Soul games |
| `packaging/` | Packaging and installer |
| `experiments/` | Scripts and raw output of the feasibility experiments |
| `docs/` | Technical notes and experiment report (Chinese) |

To send feedback or help improve the app, see [CONTRIBUTING.md](CONTRIBUTING.md).

Comments in the code are in Chinese.

## Made with the help of AI

Most of this project's code, tests, documents, icon and translations were written by AI under human direction. Tests guard the core calculations: AI inference was compared with the official Mortal code on 2712 positions (largest difference 0.0000134) and Hakugin on 335 positions (0.0000023), and changing and restoring records was checked repeatedly on AI self-play games. This does not guarantee that there are no errors. If you find one, or if the English or Japanese reads wrong, please open an [issue](https://github.com/liberscape/whydiscard/issues).

## License

This project is open source under AGPL-3.0-or-later (see [LICENSE](LICENSE)) and will always be free. Third-party components and their licenses are listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). The tile faces were drawn for this project; no Mahjong Soul artwork is used.

For post-game review only. It gives no advice during a game. This project is not affiliated with Mahjong Soul, Tenhou, Mortal or the authors of the other AIs.
