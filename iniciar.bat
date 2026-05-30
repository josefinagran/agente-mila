@echo off
start pythonw C:\asistente\monitor.py
timeout /t 2 /nobreak >nul
start pythonw C:\asistente\asistente.py