@echo off
setlocal
cd /d "%~dp0"
echo ===== Low Poly Horror: cek dan pasang alat =====
echo.
python --version >nul 2>nul || (echo [X] Python belum terpasang. Unduh dari https://www.python.org/downloads/ dan centang "Add python.exe to PATH". & goto gagal)
ffmpeg -version >nul 2>nul || (echo [X] ffmpeg belum terpasang. Jalankan: winget install --id Gyan.FFmpeg -e   lalu buka ulang jendela ini. & goto gagal)
for /f "delims=" %%v in ('python --version') do echo [OK] %%v
echo [OK] ffmpeg ada.
set "BL="
where blender >nul 2>nul && set "BL=blender"
if not defined BL for /d %%D in ("%ProgramFiles%\Blender Foundation\Blender*") do if exist "%%D\blender.exe" set "BL=%%D\blender.exe"
if not defined BL if exist "%ProgramFiles(x86)%\Steam\steamapps\common\Blender\blender.exe" set "BL=%ProgramFiles(x86)%\Steam\steamapps\common\Blender\blender.exe"
if defined BL (echo [OK] Blender: %BL%) else (echo [X] Blender tidak ketemu. Pasang Blender 4.2 atau lebih baru dari https://www.blender.org/download/ & goto gagal)
echo.
echo Memasang paket Python: numpy, pillow ...
python -m pip install --upgrade pip
python -m pip install numpy pillow
if errorlevel 1 (echo [X] Pemasangan paket Python gagal. Screenshot pesan di atas lalu kirim ke Claude. & goto gagal)
echo.
echo Selesai. Taruh kunci ElevenLabs di file .env (baris ELEVEN_API_KEY=...) kalau mau suara dibuat di PC ini.
pause
exit /b 0
:gagal
echo.
echo Setup belum selesai. Perbaiki yang bertanda [X], lalu jalankan file ini lagi.
pause
exit /b 1
