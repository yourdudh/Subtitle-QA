set -e
cd /home/user/Subtitle-QA/kamar7
export EGL_PLATFORM=surfaceless
python3 blender/bangun.py -- --timeline kerja_p1/timeline.json --out frames_p1 --kualitas draf --tanpa-render --simpan kerja_p1/adegan.blend > kerja_p1/bangun.log 2>&1
python3 blender/pasca_kamar7.py -- --blend kerja_p1/adegan.blend --timeline kerja_p1/timeline.json --aset ../assets --simpan kerja_p1/pasca.blend --persen 50 --sampel 4 --tanpa-rt --tanpa-blur --vol-tile 16 > kerja_p1/pasca_uji.log 2>&1
python3 alat/still_dari_blend.py kerja_p1/pasca.blend frames_p1/uji3 744,790,2314,2560,2656,2738,3096 25 4
python3 alat/inspeksi_gerak.py kerja_p1/pasca.blend kerja_p1/timeline.json kerja_p1/inspeksi.json 2 > kerja_p1/inspeksi.log 2>&1 || true
echo SELESAI
