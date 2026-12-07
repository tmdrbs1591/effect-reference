@echo off
title EffectReference Setup
powershell -NoProfile -ExecutionPolicy Bypass -Command "[Net.ServicePointManager]::SecurityProtocol='Tls12'; irm https://raw.githubusercontent.com/tmdrbs1591/effect-reference/main/install.ps1 | iex"
if errorlevel 1 pause
