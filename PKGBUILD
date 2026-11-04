# Personal package. Build and install with: makepkg -si
pkgname=tapedeck
pkgver=1.0.0
pkgrel=1
pkgdesc="Personal YouTube playlist builder: categories, drag-to-reorder, audio playback via mpv"
arch=('any')
license=('MIT')
depends=('python' 'pyside6' 'yt-dlp' 'yt-dlp-ejs' 'mpv')
makedepends=('gradle' 'java-environment>=17')
optdepends=('ttf-ibm-plex: the typeface the interface is designed around'
            'mpv-mpris: media keys and desktop now-playing controls'
            'java-runtime>=17: NewPipe as the downloader (Settings)'
            'ffmpeg: HD videos and MP3 conversion')
source=('tapedeck.py' 'tapedeck.desktop' 'tapedeck.svg')
sha256sums=('SKIP' 'SKIP' 'SKIP')

build() {
  # Tapedeck's NewPipe helper: NewPipeExtractor in one jar (Gradle fetches the libraries)
  cd "$startdir/desktop/newpipe"
  gradle --no-daemon --quiet jar
}

package() {
  install -Dm755 tapedeck.py "$pkgdir/usr/bin/tapedeck"
  install -Dm644 "$startdir/desktop/newpipe/build/libs/tapedeck-newpipe.jar" \
    "$pkgdir/usr/share/tapedeck/tapedeck-newpipe.jar"
  install -Dm644 tapedeck.desktop "$pkgdir/usr/share/applications/tapedeck.desktop"
  install -Dm644 tapedeck.svg "$pkgdir/usr/share/icons/hicolor/scalable/apps/tapedeck.svg"
}
