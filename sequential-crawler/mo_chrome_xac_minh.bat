@echo off
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
cd /d "%~dp0"
rem Mo Chrome thuong (khong tu dong hoa) voi ho so cua chuong trinh de tu xac minh Cloudflare.
rem Xac minh xong, DONG HAN cua so Chrome roi chay chay_v2.bat.
python crawler_v2.py open-browser %*
pause
