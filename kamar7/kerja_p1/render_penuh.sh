#!/bin/bash
# Render penuh Part 1: 540x960, 2 sampel, tanpa RT/blur. Potongan 100 frame (proses baru tiap potongan supaya RAM tidak menumpuk).
# Dua putaran: putaran 2 mengisi frame yang bolong kalau ada proses yang mati. Frame yang sudah ada dilewati.
# pakai: render_penuh.sh <mulai> <akhir> <nama>
cd /home/user/Subtitle-QA/kamar7
export EGL_PLATFORM=surfaceless
mkdir -p frames_p1/penuh
for putaran in 1 2; do
for a in $(seq $1 100 $2); do
  b=$((a+99)); [ $b -gt $2 ] && b=$2
  ada=$(for f in $(seq $a $b); do [ -s frames_p1/penuh/f_$(printf %04d $f).png ] && echo 1; done | wc -l)
  [ $ada -ge $((b-a+1)) ] && continue
  find frames_p1/penuh -name 'f_*.png' -size 0 -mmin +2 -delete
  python3 blender/pasca_kamar7.py -- --blend kerja_p1/adegan.blend --timeline kerja_p1/timeline.json --aset ../assets \
    --out frames_p1/penuh --persen 50 --sampel 2 --tanpa-rt --tanpa-blur --vol-tile 16 --animasi $a-$b > kerja_p1/render_$3_$a.log 2>&1
  echo "putaran $putaran potongan $a-$b rc=$? $(date +%H:%M)"
done
done
echo SELESAI_$3
