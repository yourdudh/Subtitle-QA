#!/bin/bash
# Tunggu tiap separuh render Part 1 selesai, lalu render separuh Part 2 di slot yang sama (RAM cukup untuk 2 proses saja)
cd /home/user/Subtitle-QA/kamar7
( until grep -q SELESAI_A kerja_p1/render_A.log; do sleep 60; done; kerja_p2/render_penuh.sh 0 1270 A > kerja_p2/render_A.log 2>&1 ) &
( until grep -q SELESAI_B kerja_p1/render_B.log; do sleep 60; done; kerja_p2/render_penuh.sh 1271 2549 B > kerja_p2/render_B.log 2>&1 ) &
wait
