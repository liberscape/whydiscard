# Mahjong Soul game log saver

[中文](README.md) · [English](README.en.md) · [日本語](README.ja.md)

When you open a four-player or three-player replay, the script saves the game as `majsoul_<id>.json`. Drop that file into WhyDiscard to analyse it.

1. Install the [Tampermonkey](https://www.tampermonkey.net/) browser extension.
2. **Allow it to run scripts.** On your browser's extensions page, open Tampermonkey's Details and turn on "Allow User Scripts". Since Chrome 138 it is off by default, and without it the script will not run at all.
3. Start WhyDiscard, open "How to save a log from Mahjong Soul" on the home page, click "log saver script" and then "Install". The link opens in your default browser; if Tampermonkey is in a different browser, copy the address shown on the home page there. You can also create a new script in Tampermonkey and paste in all of `majsoul_record_saver.user.js`.
4. Reload Mahjong Soul. A green "Game log saver is running" message at the top means it works. Open a four-player or three-player replay and the `.json` downloads automatically.

If nothing happens:
- No "running" message: the script is not running. Check step 2, make sure the script is enabled in Tampermonkey, then reload Mahjong Soul.
- The message appears but opening a replay downloads nothing: look for a red message, and check whether the browser blocked the download.
- Versions 0.2.0 and earlier did nothing when the same replay was opened again. Please update.

The script manager checks this project's GitHub repository for new versions automatically. To stop that, turn off the update check in this script's Settings tab in Tampermonkey.

It only reads replays you open yourself, sends no extra requests and records no login details. Tested on the Chinese server, `game.maj-soul.com`. The global and Japanese servers use the same client and the script will run there, but this has not been tried. Messages follow your browser language (Chinese, English or Japanese).
Since 0.4.0 it also records the game type (east-only or east-south) and the ura dora indicators, which WhyDiscard uses to warn about east-only games and to count han exactly. These two have only been tested with simulated data so far. If they cannot be read they are left out, and saving still works.
Since 0.5.0 it supports three-player games and records the han and fu given by Mahjong Soul. The result was checked against 4 three-player games published online, but no three-player game has yet been saved from the actual Mahjong Soul page. Three-player files need WhyDiscard 0.3.0 or later.
The file contains all players' names, so check it before sharing. Mahjong Soul may not approve of third-party reading, and using this may put your account at risk.

`node userscript/test.js` is a simulated test.
