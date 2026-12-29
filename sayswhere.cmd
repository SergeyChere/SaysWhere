@echo off
rem SPDX-License-Identifier: AGPL-3.0-only
rem Copyright (C) 2026 The Minga contributors
rem A double click opens SaysWhere in the browser. It needs Python 3.11 or newer, from python.org.
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (python -m sayswhere %*) else (py -3 -m sayswhere %*)
if errorlevel 1 pause
