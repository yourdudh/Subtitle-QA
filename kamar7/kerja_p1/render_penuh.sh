#!/bin/bash
# Render penuh Part 1: 540x960, config E, potongan 400 frame, bisa dilanjut (frame yang ada dilewati)
cd /home/user/Subtitle-QA/kamar7
export EGL_PLATFORM=surfaceless
mkdir -p frames_p1/penuh
python3 blender/bangun.py -- --timeline kerja_p1/timeline.json --out frames_p1 --kualitas draf --tanpa-render --simpan kerja_p1/adegan.blend > kerja_p1/bangun.log 2>&1 || exit 1
AKHIR=$(python3 -c "import json;t=json.load(open('kerja_p1/timeline.json'));print(round(t['shot'][-1]['akhir']*24))")
for a in $(seq 0 400 $AKHIR); do
  b=$((a+399)); [ $b -gt $AKHIR ] && b=$AKHIR
  find frames_p1/penuh -name 'f_*.png' -size 0 -delete
  python3 blender/pasca_kamar7.py -- --blend kerja_p1/adegan.blend --timeline kerja_p1/timeline.json --aset ../assets \
    --out frames_p1/penuh --persen 50 --sampel 4 --tanpa-rt --tanpa-blur --vol-tile 16 --animasi $a-$b > kerja_p1/render_$a.log 2>&1
  echo "potongan $a-$b selesai $(date +%H:%M) rc=$?"
done
echo SELESAI_SEMUA
