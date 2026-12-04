# Personal package. Build and install with: makepkg -si
pkgname=bpb
pkgver=1.2.4
pkgrel=1
pkgdesc="Personal YouTube playlist builder: categories, drag-to-reorder, audio playback via mpv"
arch=('any')
license=('MIT')
depends=('python' 'pyside6' 'yt-dlp' 'yt-dlp-ejs' 'mpv')
conflicts=('tapedeck')  # BPB's earlier name
replaces=('tapedeck')
makedepends=('gradle' 'java-environment>=17')
optdepends=('ttf-ibm-plex: the typeface the interface is designed around'
            'mpv-mpris: media keys and desktop now-playing controls'
            'java-runtime>=17: NewPipe as the downloader (Settings)'
            'ffmpeg: HD videos and MP3 conversion')
source=('bpb.py' 'bpb.desktop' 'bpb.svg')
sha256sums=('SKIP' 'SKIP' 'SKIP')

build() {
  # BPB's NewPipe helper: NewPipeExtractor in one jar (Gradle fetches the libraries)
  cd "$startdir/desktop/newpipe"
  gradle --no-daemon --quiet jar
}

package() {
  install -Dm755 bpb.py "$pkgdir/usr/bin/bpb"
  install -Dm644 "$startdir/desktop/newpipe/build/libs/bpb-newpipe.jar" \
    "$pkgdir/usr/share/bpb/bpb-newpipe.jar"
  install -Dm644 bpb.desktop "$pkgdir/usr/share/applications/bpb.desktop"
  install -Dm644 bpb.svg "$pkgdir/usr/share/icons/hicolor/scalable/apps/bpb.svg"
}
