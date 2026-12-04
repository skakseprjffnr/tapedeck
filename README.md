# BPB

A personal YouTube playlist builder for Arch Linux, Windows and Android. Songs
live in categories and play as audio. No Google account needed.

BPB used to be called Tapedeck. Updating moves everything over by itself: on
the computer, the library, settings and saved songs move to BPB's folders the
first time it starts; the phone app installs as an update, songs and all.
Share and library codes made before the rename still work.

## Install

```sh
cd bpb
makepkg -si
```

This pulls in `pyside6`, `yt-dlp`, `yt-dlp-ejs` (which brings `deno`) and
`mpv`, then adds BPB to your app launcher. Remove it later with
`sudo pacman -R bpb`.

Optional extras: `ttf-ibm-plex` (the intended typeface), `mpv-mpris`
(media keys and desktop controls), `ffmpeg` (videos above 360p, and MP3s),
`jre-openjdk` (NewPipe as the downloader).

Only one BPB runs at a time: opening it again brings the open window
forward, since two would overwrite each other's library.

To run it without installing:

```sh
sudo pacman -S --needed pyside6 yt-dlp yt-dlp-ejs mpv
python bpb.py
```

## Using it

| Do this | To |
|---|---|
| Click a category in the left sidebar | Open its own page with every song |
| Click **All categories** | Go back to the two-column overview |
| Click **+** (bottom right) | Add a song, add a category, or import a playlist. On a category's page, that category is pre-ticked |
| **+** → **Import Playlist** | Paste a YouTube playlist link, a BPB share code, a whole-library code, or YouTube links (one per line); its songs go into a new category or into categories you pick |
| Right-click a category or its tab → **Share or export…** | Copy a share code for other BPB users, or the songs' YouTube links. Category pages also have a share button |
| Double-click a category's **title** | Rename it, on its card or its page (Enter saves, Esc cancels). Its subtitle works the same way |
| Click **▶** on a category | Play it top to bottom (click **■** to stop) |
| Click **shuffle** on a category | Play it in random order, or switch shuffle on or off mid-song |
| Click **▶** on a song | Play just that song. While its category is playing, jump to it instead |
| Use the bar along the bottom | Shuffle, previous, play/pause, next, repeat, volume and mute |
| Click **repeat** in the bottom bar | Play the current song over and over; click again to stop |
| Click the **gear** at the top of the sidebar | Settings: accent color (any hex code) and saving songs for instant play |
| Click the **phone** at the top of the sidebar | Copy your whole library to the Android app (see below) |
| Click or drag the locator bar | Jump anywhere in the song |
| Click the song in the bottom bar | Open its category's page at that song |
| Drag the **☰** handle | Move a song up or down (the play order follows) |
| Double-click a song's **number** | Send it to a position (type the number, press Enter) |
| Double-click a song's **title** | Rename it (clear the text to go back to the video's title) |
| Right-click any song | **Add to categories…**: tick every category it should be in, untick to take it out. Also works on the song in the bottom bar |
| Right-click a song, **Copy YouTube link** or **Copy YouTube Music link** | Put the song's link on the clipboard. Also works on the song in the bottom bar |
| Click a song's name | Play it (the same as its play button) |
| Right-click a song, **Rename…** | Give it your own title |
| The **arrow** at the right of the bottom bar | Expand the player: the song's video, or a way to download it |
| Right-click a song, **Save for instant play** | Save it now, and keep it saved even with automatic saving off |
| Right-click a category, **Save all for instant play** | The same for all its songs (also the download button on its page) |
| Right-click a song, **Remove from this category** | Take it out of just that category |
| Right-click a category or its tab | Rename or delete the category |

Every category shows its song count and total length ("12 songs, 47 min"), and
the overview shows the whole library's. While some lengths are still being
looked up, it says "at least". Cards on the overview show a category's first
40 songs; **See all** opens its page with the rest.

Keyboard: **Space** play/pause, **←/→** back or forward 5 seconds, **F11**
full screen, **Ctrl+,** settings, **Ctrl+Q** quit (also stops playback).

Zoom: **Ctrl+scroll** or **Ctrl+plus/minus** makes everything bigger or
smaller, from 70% to 180%; **Ctrl+0** goes back to 100%. BPB remembers
your zoom, and music keeps playing while it changes.

## Sharing playlists

**Share or export** a category to get either:

- **A share code** (starts with `bpb:1:`). A friend pastes it into
  **+** → **Import Playlist** and gets the same name, subtitle, song order and
  renamed titles. It's about 18 characters per song, so 100 songs come to
  roughly 1,800 characters; very long codes can be sent as a text file.
- **YouTube links**, one per line, for sharing anywhere else. BPB can
  import a list like that too.

**Keeping a playlist in step with a friend.** Copies made from share codes
remember where they came from. When either of you sends a newer code, pasting
it offers to **update** your copy to match: it adds and removes songs, takes
their order, and picks up renames. Changes only travel when someone sends a
new code, and updating replaces your version with theirs, so if you both
edited it, agree on whose copy to keep first.

## Syncing with your phone

Click the **phone** button at the top of the sidebar. BPB shows a QR code; in
the Android app, tap the **sync** button (the circling arrow at the top), then
**Scan your computer's code**. Syncing goes both ways: songs and categories
you added, removed, renamed or deleted on either one since the last sync end
up on both.

- New songs from the phone go to the top of their category here, and are saved
  the way songs you add yourself are.
- If both sides renamed the same category, the computer's name wins.
- A category deleted on one side is deleted on the other, unless it was changed
  there in the meantime: then it stays, so nothing you added is lost.
- The first sync (or a phone that never synced before) only adds: nothing is
  removed or deleted until both sides have a sync in common.
- The phone remembers each sync, so the computer doesn't need to: any number
  of phones can sync with the same computer.
- Daily library backups (see "Where things are kept") cover anything you'd
  rather have back.

- Your phone and computer need to be on the same Wi-Fi. If your computer asks
  whether BPB may use the network, allow it (private networks are enough).
- Songs already saved on this computer are copied straight to the phone over
  Wi-Fi, which is much faster than YouTube. The window counts them and shows
  the speed ("Sending songs to your phone: 37 of 85, 12.4 MB/s"); keep it open
  until it says they're all sent. If you close it early, the phone gets the
  rest from YouTube.
- The QR code only works while that window is open, and it's a one-time
  address that serves nothing else.
- On another network, click **Copy code** instead, send the code to your phone
  (a message to yourself works), and paste it into the app's **Sync & import**
  screen. That copies one way only: the phone's own changes stay on the phone
  until you sync.
- The same code also works in **+** → **Import Playlist** on another computer,
  for moving your whole library there.

## The expanded player and videos

The arrow at the right of the bottom bar expands the player over the window. If
the song's video is downloaded, mpv shows it there, with the song's own sound
and clock; otherwise you see the artwork and a **Download the video** button,
with its quality and format. The player stays expanded as songs go by, until you
lower it (the arrow again, or Esc).

Add song also has **Download audio** (ticked to start with) and **Download
video**, each with its settings below. Settings, under **When adding a song**,
chooses which are ticked to start with and the video quality and format.

- mpv draws inside BPB's window on X11 and Windows. On a Wayland desktop,
  BPB runs through XWayland for this (set `QT_QPA_PLATFORM` yourself to
  override it).
- Above 360p, YouTube sends video and sound separately, and joining them needs
  ffmpeg (Arch has it with mpv; on Windows, `winget install ffmpeg`).

## Appearance and where songs go

Settings, under **Appearance**, switches between BPB's dark theme and your
system's theme (its colors, light or dark, and its accent), and follows the
system when it changes. KDE's colors come through directly; on GNOME, Qt uses
GTK's colors when `QT_QPA_PLATFORMTHEME=gtk3` is set in your environment.

The songs folder (Settings, **Change**) can be anywhere; saved songs and
videos move there in the background.

## Downloader: yt-dlp or NewPipe

Settings, under **Downloader**, picks what finds and downloads songs:

- **yt-dlp** (the default): the most complete, and it can sign in for
  age-restricted songs.
- **NewPipe**: NewPipeExtractor, the library the phone app uses, through a small
  Java helper. It finds songs quicker and needs no JavaScript runtime, but it
  can't sign in, so anything it can't get (age-restricted songs, say) comes
  through yt-dlp instead. MP3s are converted by yt-dlp too.

NewPipe needs Java 17 or later: `sudo pacman -S jre-openjdk` (on Windows,
`winget install EclipseAdoptium.Temurin.21.JRE`). The helper is built when you
build the package: `makepkg -si` installs Gradle and a JDK for that, and
`makepkg -sri` removes them again afterwards.

## Audio quality and saving by hand

Settings, under **Audio**, picks the format and quality of songs from now on:

- **Format**: the best available (usually Opus), Opus (.webm), AAC (.m4a), or MP3.
  Opus and AAC come from YouTube as they are; MP3 is converted with ffmpeg
  (`sudo pacman -S ffmpeg`; on Windows, `winget install ffmpeg`), which takes a
  little longer and loses a little quality.
- **Quality**: best, about 128 kbps, or about 64 kbps (the smallest files).

Songs already saved keep their format. Streaming uses the same choice (an MP3
choice streams the original).

**Save songs for instant play** saves every song automatically. With it off,
only the songs and categories you save by hand (from their right-click menus,
or the download button on a category's page) are saved, and they stay saved.
With it on, saving by hand puts those songs first in line.

## Age-restricted songs

YouTube plays age-restricted videos only for a signed-in account old enough to
see them. Google blocks its sign-in page inside apps like this one, so BPB
uses the YouTube sign-in of a web browser instead:

1. Sign in at youtube.com in your browser (Firefox is the most dependable).
2. In BPB, open Settings (the gear), choose the browser under **YouTube
   account**, and click **Check** to make sure the sign-in is there.
3. Click **Save**. Songs that failed because of their age restriction try again.

Instead of a browser, you can use a cookies.txt file exported from one while
signed in at youtube.com (close that browser window afterwards, or YouTube may
replace the sign-in in it). Notes:

- YouTube can limit accounts used by download tools, so a second Google account
  is the safest one to sign in with.
- On Windows, Chrome and Edge lock their sign-in away from other apps: use
  Firefox, or a cookies.txt file.
- On Linux, Chromium-based browsers need Python's secretstorage module:
  `sudo pacman -S python-secretstorage`.

The phone app can't sign in (its YouTube engine has no accounts), and it doesn't
need to: age-restricted songs saved on your computer reach the phone when you
sync, and then play from the phone's own copy, offline.

## Following playlists

A category can follow a YouTube playlist: songs added to the playlist are added
to the category. That makes YouTube your quickest way to add songs, from any
device: add a song to the playlist in the YouTube app, and BPB picks it up.

- To follow one, tick **Keep adding new songs** when you import a playlist, or
  choose **Follow a YouTube playlist…** from a category's menu (right-click it).
- BPB checks every followed playlist each time it starts. To check
  sooner, use the circling-arrow button at the top of the sidebar (all of
  them) or on a category's page (just that one). It tells you what came in.
- Only songs BPB hasn't seen in the playlist before are added, at the top
  of the category, and saved like songs you add yourself. Songs removed from
  the playlist stay in BPB, and a song you remove from the category
  doesn't come back.
- Public and unlisted playlists work as they are; private ones (such as
  Watch later) need yt-dlp signed in. Mixes can't be followed, since YouTube
  makes a new one each time.
- **Stop following the playlist**, in the category's menu, keeps its songs.

## Importing playlists

Public and unlisted playlists work, including YouTube Music playlists and
mixes. Private playlists and your own lists (Watch later, Liked videos) need
a signed-in account, so they can't be imported. Songs keep the playlist's
order and go to the top of each category you choose. Importing the same
playlist again only adds songs the category doesn't have yet. Deleted and
private videos in a playlist are left out.

## How songs start instantly

YouTube makes every player wait about five seconds before a song's audio is
available, and there's no way around that. So BPB saves each song's
audio to disk once, and plays saved songs straight from there: they start
immediately, and back-to-back songs play without a gap.

Songs are saved as soon as you paste their link, when they're coming up next,
when you open their category's page, and in the background for the rest of
your library. The sidebar's bottom corner shows how many are saved and how
much space they use (about 3 to 5 MB each). Click it to turn saving off or to
delete the saved copies.

A song that isn't saved yet streams after YouTube's wait (the bottom bar says
so), and is saved for next time.

## Windows

The Windows version comes with mpv, yt-dlp and Deno built in, so Windows
users have nothing else to install.

### Making the .exe

The Windows files have to be built on Windows. There are two ways.

**On GitHub, no Windows PC needed.** Put this folder in a GitHub repository,
open its **Actions** tab, choose **Windows build** and click **Run workflow**.
After about ten minutes, download **BPB-windows** from the run's
Artifacts. It contains:

- `BPB-1.2.1-windows-setup.exe`, an installer that needs no admin rights
- `BPB-1.2.1-windows-portable.zip`, which runs from any folder

Pushing a tag such as `v1.2.1` builds the same files (and the Android app) and
attaches them to that release, which makes them easy to share.

**On a Windows PC.** Install Python 3.11 or newer, plus Inno Setup 6 if you
want the installer (without it you get just the zip). Then, from this folder:

```powershell
powershell -ExecutionPolicy Bypass -File windows\build.ps1
```

The files land in `windows\out`.

### Notes for Windows users

- The installer isn't code-signed, so Windows SmartScreen may say it
  "protected your PC". Click **More info**, then **Run anyway**.
- The library and settings live in `%APPDATA%\BPB`; saved songs,
  thumbnails and the log in `%LOCALAPPDATA%\BPB`. Uninstalling keeps
  them, so reinstalling brings everything back.
- BPB updates its copy of yt-dlp about once a day, because YouTube
  changes often.

## Android

The Android app is a separate program in the `android` folder, written for
Android itself (it can't run mpv).

It plays your library, synced with your computer: play, shuffle and
repeat-one, in the background with lock-screen and notification controls. Drag
the bar under the player to move back or forward through a song. You can add
songs, copy a song's links, remove songs, and delete categories, and the next
sync takes all of that to your computer.

### Adding songs

Tap **+** at the top, paste one or more YouTube links (videos or a playlist),
pick the categories (or name a new one), and tap **Add**. Quicker still: in
the YouTube app, tap **Share** on a video or playlist and choose **BPB**.

- New songs go to the top of each category you pick, with their titles and
  lengths filled in.
- They're saved for offline like the rest; with automatic saving off, a switch
  keeps them saved anyway. Another switch downloads their videos too.
- A category's own menu has **Add songs** as well, with that category ticked.

### How the phone gets songs

Two YouTube engines, one after the other: NewPipeExtractor (the library behind
the NewPipe app) first, because it answers in about a second, and yt-dlp
whenever NewPipe can't get a song. A song only fails if both fail.

- yt-dlp comes with its own Python and QuickJS (for YouTube's JavaScript
  checks), through youtubedl-android. It updates itself at most once a day, so
  when YouTube changes something it usually keeps working without a new APK.
- Carrying Python makes the APK much larger than before. It includes the two
  kinds of processors phones use (64-bit and older 32-bit ARM).
- Neither engine can sign in, so age-restricted songs come from your computer
  when you sync.

### Playing offline

Right after a sync, the phone saves every song in the background: the ones
your computer has saved come straight from it over Wi-Fi (while its Sync with
your phone window is open), and the rest from YouTube. A progress bar at the
top of the library (and a notification) shows how far along it is, with the
speed: "Saving songs for offline: 37 of 120", "Copying from your computer at
18.3 MB/s". You can play songs meanwhile: saved ones, marked with a check,
start instantly and work offline, and the rest stream.

- Saving uses Wi-Fi only, unless you allow mobile data in Settings (each song
  is about 3 to 5 MB). Without Wi-Fi the bar says it's waiting.
- Copying from your computer is the fastest way. If songs are coming from
  YouTube, the panel suggests scanning your computer's code; songs partway
  through then switch over and finish from the computer.
- From YouTube, songs are fetched in pieces of up to 8 MB, the way YouTube's own
  player does it: YouTube slows a single open-ended download to a crawl.
- It keeps going with the screen off, and picks up where it left off if the
  app or the phone restarts.
- Songs you remove, here or on your computer (once you sync), are deleted from
  the phone.
- Jumping anywhere in a song is instant: the player keeps the whole song loaded,
  including what's already played.
- Settings has **Clear cache**, which deletes stored songs, song images and
  remembered stream addresses, and turns automatic saving off so they stay
  deleted. **Clear and re-save all** deletes them and saves every song again in
  the format and quality chosen now (for example, after changing the quality).
- Progress shows in a notification only if BPB may show notifications. If
  you said no when it asked, the saving panel has a shortcut to turn them on.
- If saving ever seems stuck, open Settings and tap **Copy saving details**. It
  lists what's saving, what it's waiting for, and any errors, ready to paste
  wherever you're asking for help.

### Videos

Videos can be saved on the phone too: **Download the video** in a song's menu,
or **Download all videos** in a category's menu. Tap the player bar at the
bottom to open the playing song's screen: a saved video plays there, in step
with the song, and if it isn't saved yet there's a button to download it.

- Choose the quality in Settings (360p to 1080p). A 4-minute video is about
  50 MB at 720p.
- Videos come from YouTube, over Wi-Fi unless saving may use mobile data, and
  are kept with the songs (in the place chosen in Settings).
- The picture is only decoded while you're watching, so playing in the
  background costs no more battery than before.

### Settings

Tap the **gear** at the top of the library (it also shows where saved songs are
kept; they're in the player's own format, inside BPB's private storage, so
file managers can't open them):

- **Accent color**, as on the computer: the same eight presets, or any hex code,
  with a live preview and a warning if a color is hard to see on the black
  background. **Use my computer's color** (on at first) brings the computer's
  color along whenever you copy your library; picking a color here turns it off.
- **Audio quality**: format (automatic, Opus, AAC) and quality (best, 128 kbps,
  64 kbps) for songs saved from YouTube. Songs copied from your computer come in
  its format, so choose MP3 there if you want MP3s.
- **Saving songs**: saving every song automatically, mobile data, and deleting
  saved songs. **Saved songs folder** chooses this phone, the phone's shared
  storage (reachable over USB, in Android/data/app.tapedeck.player) or an SD
  card; the songs move when BPB next starts (**Restart now** does it). With automatic saving off, a song's or category's menu saves it
  by hand (**Save to this phone**), and **Remove from this phone** deletes it.

### Installing it

Download `BPB-<version>-android.apk` from your GitHub release on the
phone and open it. Android asks you to allow installing apps from your browser
or file manager the first time.

### The signing key (one-time setup)

Every APK has to be signed with the same key, or Android won't install an
update over the old version. Your key is in `android/signing/`, which git
ignores. Back that folder up somewhere safe, then give it to GitHub once:

```sh
base64 -w0 android/signing/tapedeck.keystore | gh secret set ANDROID_KEYSTORE
gh secret set ANDROID_KEYSTORE_PASSWORD --body "$(cat android/signing/password.txt)"
```

Without these, builds still work, but each one is signed with a throwaway key,
so updating means uninstalling first, which deletes the phone's library (you
can send it again from your computer).

### Building it

On GitHub: **Actions** → **Android build** → **Run workflow**, then download
**BPB-android** from the run's Artifacts. Tag pushes build it
automatically, alongside the Windows files. To build it yourself, open the
`android` folder in Android Studio.

### Notes

- If YouTube changes something, yt-dlp usually catches up by itself within a
  day or so. If songs still fail on the phone, a newer NewPipeExtractor or
  youtubedl-android is the fix: change its version in
  `android/app/build.gradle.kts` and push a new tag.
- NewPipeExtractor and youtubedl-android are licensed under the GPLv3, so the
  app built with them is too. That's fine for you and your friends; since the
  source is in your public repository, sharing the APK already meets the
  license's terms.

## Where things are kept (Linux)

Settings has an **Open folder** button for the saved songs.

- Library: `~/.local/share/bpb/library.json` (plain JSON, safe to back up)
- Library backups: `~/.local/share/bpb/backups/` (one a day, the last
  seven). To go back to one, quit BPB and copy it over `library.json`.
- Settings (volume, saving on/off): `~/.local/share/bpb/settings.json`
- Saved songs: `~/.cache/bpb/audio/` (removed songs are deleted from here)
- Thumbnails: `~/.cache/bpb/thumbs/`
- Log: `~/.local/state/bpb/bpb.log`

## Checking changes

`python tests/run.py` runs every check: the desktop suites (against stand-ins
for Qt, so no display is needed), plus checks of the Android sources, the
Windows build files and the phone app's icons. GitHub runs it on every push.
The QR test reads codes with OpenCV: `pip install numpy opencv-python-headless`.
None of this is installed with BPB.

## If playback stops working

1. Read the message BPB shows. It names the problem when it can.
2. Update first, since yt-dlp usually fixes YouTube changes within days:
   `sudo pacman -Syu`.
3. Run `bpb --debug` (or `python bpb.py --debug`) from a terminal
   and try again. Everything yt-dlp and mpv report appears there and in the
   log file, along with their versions.
