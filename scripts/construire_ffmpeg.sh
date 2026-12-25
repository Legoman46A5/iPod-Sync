#!/bin/sh
# Compile un ffmpeg et un ffprobe réduits à l'audio et aux pochettes, dans vendor/.
# Sert sur macOS et, sous MSYS2, sur Windows. Quelques minutes ; à faire une seule fois.
set -e
cd "$(dirname "$0")/.."
VERSION=9.1
SOMME=1a4d394ae63d190a526cd052eb4415c156b5c5e2df37efab41a7de0b8fde2433
SORTIE="$(pwd)/vendor"
TRAVAIL="$(mktemp -d)"
trap 'rm -rf "$TRAVAIL"' EXIT

curl -fsSL -o "$TRAVAIL/ffmpeg.tar.xz" "https://ffmpeg.org/releases/ffmpeg-$VERSION.tar.xz"
echo "$SOMME  $TRAVAIL/ffmpeg.tar.xz" | shasum -a 256 -c - >/dev/null 2>&1 ||
    echo "$SOMME *$TRAVAIL/ffmpeg.tar.xz" | sha256sum -c - >/dev/null
tar -xf "$TRAVAIL/ffmpeg.tar.xz" -C "$TRAVAIL"
cd "$TRAVAIL/ffmpeg-$VERSION"

case "$(uname -s)" in
    MINGW*|MSYS*) EXTRA="--extra-ldflags=-static --pkg-config-flags=--static" ; EXE=.exe ;;
    *) EXTRA="" ; EXE="" ;;
esac
PCM=pcm_s16le,pcm_s16be,pcm_s24le,pcm_s24be,pcm_s32le,pcm_s32be,pcm_f32le,pcm_f32be,pcm_u8,pcm_alaw,pcm_mulaw
./configure $EXTRA --disable-autodetect --enable-zlib --disable-debug --disable-doc --disable-network \
    --disable-everything --disable-ffplay --enable-small \
    --enable-protocol=file,pipe \
    --enable-demuxer=mp3,mov,aac,flac,ogg,wav,aiff,caf,ape,wv,tta,matroska,image2,image_jpeg_pipe,image_png_pipe \
    --enable-decoder=mp3,mp3float,aac,alac,flac,vorbis,opus,ape,wavpack,tta,mjpeg,png,wrapped_avframe,$PCM \
    --enable-encoder=aac,alac,mjpeg,png,pcm_s16le,rawvideo,wrapped_avframe \
    --enable-muxer=ipod,mp4,mov,wav,rawvideo,image2,mjpeg \
    --enable-parser=aac,mpegaudio,flac,vorbis,opus,mjpeg,png \
    --enable-bsf=aac_adtstoasc \
    --enable-filter=scale,crop,format,aformat,aresample,anull,null,sine,color \
    --enable-indev=lavfi >/dev/null
make -j4 >/dev/null
mkdir -p "$SORTIE"
cp "ffmpeg$EXE" "ffprobe$EXE" "$SORTIE/"
strip "$SORTIE/ffmpeg$EXE" "$SORTIE/ffprobe$EXE"
echo "ffmpeg réduit : $SORTIE"
