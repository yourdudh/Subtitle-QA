#!/bin/bash
# Render penuh Part 1: 540x960, 2 sampel, tanpa RT/blur; potongan 300 frame, bisa dilanjut (frame yang ada dilewati)
# pakai: render_penuh.sh <mulai> <akhir> <nama>
cd /home/user/Subtitle-QA/kamar7
export EGL_PLATFORM=surfaceless
mkdir -p frames_p1/penuh
for a in $(seq $1 300 $2); do
  b=$((a+299)); [ $b -gt $2 ] && b=$2
  find frames_p1/penuh -name 'f_*.png' -size 0 -mmin +3 -delete
  python3 blender/pasca_kamar7.py -- --blend kerja_p1/adegan.blend --timeline kerja_p1/timeline.json --aset ../assets \
    --out frames_p1/penuh --persen 50 --sampel 2 --tanpa-rt --tanpa-blur --vol-tile 16 --animasi $a-$b > kerja_p1/render_$3_$a.log 2>&1
  echo "potongan $a-$b selesai $(date +%H:%M) rc=$?"
done
echo SELESAI_$3
