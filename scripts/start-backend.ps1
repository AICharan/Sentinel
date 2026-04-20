Set-Location "$PSScriptRoot\.."

& "c:\VsCode\Sentinel\venv\Scripts\python.exe" -m uvicorn run_api:app --reload --host 127.0.0.1 --port 8000

