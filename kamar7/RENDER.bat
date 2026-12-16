@echo off
setlocal
cd /d "%~dp0"
echo ===== Low Poly Horror: render di PC (Blender Cycles, GPU) =====
python --version >nul 2>nul || (echo Python belum terpasang. Jalankan SETUP.bat dulu. & pause & exit /b 1)
where ffmpeg >nul 2>nul || (echo ffmpeg belum terpasang. Jalankan SETUP.bat dulu. & pause & exit /b 1)

rem cari Blender: PATH, folder instal standar, lalu Steam. Kalau dipasang di tempat lain, isi manual:
rem set "BL=D:\Blender\blender.exe"
set "BL="
where blender >nul 2>nul && set "BL=blender"
if not defined BL for /d %%D in ("%ProgramFiles%\Blender Foundation\Blender*") do if exist "%%D\blender.exe" set "BL=%%D\blender.exe"
if not defined BL if exist "%ProgramFiles(x86)%\Steam\steamapps\common\Blender\blender.exe" set "BL=%ProgramFiles(x86)%\Steam\steamapps\common\Blender\blender.exe"
if not defined BL (echo blender.exe tidak ketemu. Buka file ini dengan Notepad dan isi baris set "BL=..." di atas. & pause & exit /b 1)
echo Blender: %BL%
if not exist kerja mkdir kerja
if not exist hasil mkdir hasil

if exist frames\f0000.jpg (
  choice /c LB /m "Ada render sebelumnya. L = lanjutkan render itu, B = mulai dari awal"
  if errorlevel 2 goto bangun
  goto render
)

:bangun
echo.
echo [1/7] Susun waktu dari adegan.json (pakai panjang suara di kerja\dialog kalau sudah ada) ...
python alat\susun_waktu.py adegan.json
if errorlevel 1 goto gagal
choice /c 123 /n /m "Kualitas? 1 = sedang (540x960, cepat), 2 = final (1080x1920, 64 sampel, kabut sesuai adegan), 3 = final + paksa kabut volumetrik: "
if errorlevel 3 (set "KUAL=final" & set "KABUT=--kabut-volume") else if errorlevel 2 (set "KUAL=final" & set "KABUT=") else (set "KUAL=sedang" & set "KABUT=")
if exist frames del /q frames\f*.jpg >nul 2>nul
if exist frames\uji del /q frames\uji\*.jpg >nul 2>nul
echo.
echo [2/7] Bangun adegan + 1 still per shot untuk dicek ...
"%BL%" -b --python-exit-code 1 -P blender\bangun.py -- --timeline kerja\timeline.json --out frames --still auto --gpu --kualitas %KUAL% %KABUT% --simpan kerja\adegan.blend
if errorlevel 1 goto gagal
start "" "frames\uji"
echo.
echo [3/7] Inspeksi gerak (tembus kasur/plafon/dinding/meja, kaki meluncur, kaki menyilang, pintu tertutup) ...
"%BL%" -b --python-exit-code 1 -P alat\inspeksi_gerak.py -- kerja\adegan.blend kerja\timeline.json kerja\inspeksi.json 2
if errorlevel 1 goto gagal
echo Laporan lengkap: kerja\inspeksi.json (kirim ke Claude kalau ada TEMUAN).
choice /c YN /m "Still sudah dibuka dan inspeksi selesai. Sudah oke? Lanjut render semua frame"
if errorlevel 2 (echo Berhenti. Perbaiki adegan.json lalu jalankan file ini lagi. & pause & exit /b 0)
echo %KUAL% %KABUT%> kerja\kualitas.txt

:render
if exist kerja\kualitas.txt for /f "tokens=1,2" %%a in (kerja\kualitas.txt) do (set "KUAL=%%a" & set "KABUT=%%b")
if not defined KUAL set "KUAL=final"
echo.
echo [4/7] Render semua frame (aman dihentikan lalu dilanjutkan) ...
"%BL%" -b --python-exit-code 1 -P blender\bangun.py -- --timeline kerja\timeline.json --out frames --gpu --kualitas %KUAL% %KABUT% --lanjut
if errorlevel 1 goto gagal
echo.
echo [5/7] Audio realistis: langkah asli per injakan, bed ambien, mix ...
python alat\audio_kode.py sfx --dir kerja\sfx
python alat\siapkan_audio.py isyarat --timeline kerja\timeline.json --out kerja\isyarat_audio.json --jauh MIST
if exist kerja\ambien.txt (
  for /f "usebackq delims=" %%b in ("kerja\ambien.txt") do python alat\siapkan_audio.py ambien --timeline kerja\timeline.json --bagian %%b --out kerja\ambien_bed.wav
) else (
  python alat\siapkan_audio.py ambien --timeline kerja\timeline.json --bagian aset\sfx\ambien_kamar.mp3@0 --out kerja\ambien_bed.wav
)
python alat\mix_audio.py --timeline kerja\timeline.json --out kerja\mix.wav --isyarat kerja\isyarat_audio.json --ambien kerja\ambien_bed.wav --sfx-db 2
if errorlevel 1 goto gagal
echo.
echo [6/7] Subtitle + rakit video dengan pasca sinematik ...
python alat\subtitle.py --timeline kerja\timeline.json --out kerja\sub.ass
python alat\rakit_video.py --frames frames --timeline kerja\timeline.json --audio kerja\mix.wav --subtitle kerja\sub.ass --out hasil\video.mp4 --kilat
if errorlevel 1 goto gagal
echo.
echo [7/7] QA gerak ...
python alat\qa_gerak.py hasil\video.mp4 --timeline kerja\timeline.json
start "" "hasil"
echo Selesai. Video ada di folder hasil.
pause
exit /b 0
:gagal
echo.
echo Ada yang gagal. Screenshot pesan di atas lalu kirim ke Claude.
pause
exit /b 1
