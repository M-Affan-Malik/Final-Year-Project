# Run once. UAC prompt appears — approve it to start the Docker Windows service and open Docker Desktop.
# When Docker says the engine is running, run from project folder:
#   .\scripts\start-docker-and-stack.ps1

$inner = 'Start-Service -Name com.docker.service -ErrorAction Stop; Set-Service -Name com.docker.service -StartupType Automatic; Start-Process -FilePath "$env:ProgramFiles\Docker\Docker\Docker Desktop.exe"'
Start-Process powershell -Verb RunAs -ArgumentList '-NoProfile', '-ExecutionPolicy', 'Bypass', '-Command', $inner
