# Universal Game Trainer

A Windows desktop utility for offline / single-player games. It provides a process picker, conservative module-memory value scanning, exact-value refinement, guarded writes to a selected address, and save-file discovery, text-save editing, and backups.

> Best-effort memory editor, not a universal game-variable recognizer. It does not bypass anti-cheat, inject code, modify online sessions, or promise every value is writable. Many Unity/Unreal values live in managed heaps, encrypted saves, or server-authoritative state and will not be found by this initial scanner.

## Features
- Dark PySide6 interface.
- Detect running processes and attach by PID.
- Scan loaded modules or up to 1 GiB of readable process memory for exact signed/unsigned 8/16/32/64-bit integers and float32/float64 values.
- Refine results after changing a value in-game.
- Edit a selected address; writes require explicit confirmation.
- Discover common save locations and filter discovered files.
- Read and edit JSON, INI, CFG, XML, and TXT saves (up to 2 MB) with a backup before each write.
- Back up binary save files without pretending to decode game-specific formats.
- No automatic mass-editing; back up saves before changing anything.

## Requirements
- Windows 10/11, 64-bit Python 3.10+.
- Run with appropriate permissions for the target process.
- The game must be an offline single-player title that you own/control.

## Run from source
    py -3.11 -m venv .venv
    .\.venv\Scripts\Activate.ps1
    pip install -r requirements.txt
    python main.py

## Build EXE
    pip install -r requirements.txt
    pyinstaller --noconfirm --clean --windowed --name UniversalGameTrainer main.py

The executable will be in dist/UniversalGameTrainer/.

## Scanner limitations
The scanner can inspect loaded EXE/DLL modules or committed readable process-memory regions, including private heaps, with a 1 GiB per-pass cap. It skips guarded and inaccessible regions and never changes page protections. Exact-value scanning can be slow and can return many false candidates; use refine after changing one in-game value at a time. This does not decode Unity/Unreal object layouts or automatically label currency, health, or experience. Addresses may change after restarting a game. Results can be stale or ambiguous. Change one in-game value at a time, refine the scan, and only write values you understand. Restarting a game can invalidate addresses.

## Safety
Use only in offline single-player games. Do not attach to anti-cheat protected or online games. Back up saves before editing. The authors are not responsible for corrupted saves or game instability.
