"""Process memory scanner for offline single-player games."""
from __future__ import annotations

import ctypes
import struct
from ctypes import wintypes
from dataclasses import dataclass

import pymem
import pymem.process

FORMATS = {
    "Int8": ("b", 1), "UInt8": ("B", 1),
    "Int16": ("h", 2), "UInt16": ("H", 2),
    "Int32": ("i", 4), "UInt32": ("I", 4),
    "Int64": ("q", 8), "UInt64": ("Q", 8),
    "Float32": ("f", 4), "Float64": ("d", 8),
}

@dataclass
class ScanResult:
    address: int
    value: int | float
    module: str

class MEMORY_BASIC_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("BaseAddress", ctypes.c_void_p),
        ("AllocationBase", ctypes.c_void_p),
        ("AllocationProtect", wintypes.DWORD),
        ("RegionSize", ctypes.c_size_t),
        ("State", wintypes.DWORD),
        ("Protect", wintypes.DWORD),
        ("Type", wintypes.DWORD),
    ]

MEM_COMMIT = 0x1000
PAGE_NOACCESS = 0x01
PAGE_GUARD = 0x100
READABLE_PROTECTIONS = {
    0x02,  # PAGE_READONLY
    0x04,  # PAGE_READWRITE
    0x08,  # PAGE_WRITECOPY
    0x20,  # PAGE_EXECUTE_READ
    0x40,  # PAGE_EXECUTE_READWRITE
    0x80,  # PAGE_EXECUTE_WRITECOPY
}

class MemoryScanner:
    def __init__(self) -> None:
        self.pm = None
        self.pid = None
        self.modules = []
        self.results: list[ScanResult] = []
        self.max_scan_bytes = 1024 * 1024 * 1024
        self.max_results = 50000
        self._kernel32 = ctypes.WinDLL("kernel32", use_last_error=True) if hasattr(ctypes, "WinDLL") else None

    def attach(self, pid: int) -> None:
        self.detach()
        self.pm = pymem.Pymem()
        self.pm.open_process_from_id(pid)
        self.pid = pid
        try:
            self.modules = list(pymem.process.list_process_modules(self.pm.process_handle))
        except Exception:
            self.modules = []
        if not self.modules:
            self.detach()
            raise RuntimeError("Не удалось получить список модулей процесса. Проверьте права доступа.")

    def detach(self) -> None:
        if self.pm is not None:
            try:
                self.pm.close_process()
            except Exception:
                pass
        self.pm = None
        self.pid = None
        self.modules = []
        self.results = []

    @staticmethod
    def pack(value: int | float, kind: str) -> bytes:
        if kind not in FORMATS:
            raise ValueError("Неизвестный тип значения.")
        fmt, _ = FORMATS[kind]
        try:
            return struct.pack("<" + fmt, value)
        except (struct.error, OverflowError, TypeError) as exc:
            raise ValueError(f"Значение не помещается в тип {kind}.") from exc

    def _module_chunks(self, module):
        assert self.pm is not None
        size = int(module.SizeOfImage)
        offset = 0
        while offset < size:
            amount = min(1024 * 1024, size - offset)
            address = int(module.lpBaseOfDll) + offset
            try:
                yield address, self.pm.read_bytes(address, amount)
            except Exception:
                pass
            offset += amount

    def _memory_regions(self):
        """Yield committed readable regions, excluding guarded/no-access pages."""
        if self.pm is None or self._kernel32 is None:
            raise RuntimeError("Полное сканирование памяти доступно только в Windows.")
        query = self._kernel32.VirtualQueryEx
        query.argtypes = [wintypes.HANDLE, ctypes.c_void_p,
                          ctypes.POINTER(MEMORY_BASIC_INFORMATION), ctypes.c_size_t]
        query.restype = ctypes.c_size_t
        address = 0
        max_address = (1 << (ctypes.sizeof(ctypes.c_void_p) * 8)) - 1
        mbi_size = ctypes.sizeof(MEMORY_BASIC_INFORMATION)
        while address < max_address:
            mbi = MEMORY_BASIC_INFORMATION()
            returned = query(self.pm.process_handle, ctypes.c_void_p(address),
                             ctypes.byref(mbi), mbi_size)
            if not returned:
                break
            base = int(mbi.BaseAddress or 0)
            size = int(mbi.RegionSize)
            if size <= 0:
                break
            protection = int(mbi.Protect) & 0xFF
            if (mbi.State == MEM_COMMIT and protection in READABLE_PROTECTIONS
                    and not (int(mbi.Protect) & PAGE_GUARD)
                    and protection != PAGE_NOACCESS):
                yield base, size
            next_address = base + size
            if next_address <= address:
                break
            address = next_address

    def _all_memory_chunks(self):
        budget = self.max_scan_bytes
        for base, region_size in self._memory_regions():
            offset = 0
            while offset < region_size and budget > 0:
                amount = min(1024 * 1024, region_size - offset, budget)
                address = base + offset
                try:
                    data = self.pm.read_bytes(address, amount)
                    if data:
                        yield address, data
                except Exception:
                    # Skip unreadable chunks; never force protection changes.
                    pass
                offset += amount
                budget -= amount
            if budget <= 0:
                break

    def first_scan(self, value: int | float, kind: str,
                   scope: str = "modules") -> list[ScanResult]:
        if self.pm is None:
            raise RuntimeError("Сначала подключитесь к игре.")
        needle = self.pack(value, kind)
        found: list[ScanResult] = []
        chunks = ((base, data, "Process memory") for base, data in self._all_memory_chunks()) if scope == "all" else (
            (base, data, str(module.name))
            for module in self.modules for base, data in self._module_chunks(module)
        )
        for base, data, module_name in chunks:
            start = 0
            while len(found) < self.max_results:
                index = data.find(needle, start)
                if index < 0:
                    break
                found.append(ScanResult(base + index, value, module_name))
                start = index + 1
            if len(found) >= self.max_results:
                break
        self.results = found
        return found

    def refine(self, value: int | float, kind: str) -> list[ScanResult]:
        if self.pm is None:
            raise RuntimeError("Сначала подключитесь к игре.")
        _, width = FORMATS[kind]
        expected = self.pack(value, kind)
        kept = []
        for result in self.results:
            try:
                if self.pm.read_bytes(result.address, width) == expected:
                    kept.append(ScanResult(result.address, value, result.module))
            except Exception:
                continue
        self.results = kept
        return kept

    def write(self, address: int, value: int | float, kind: str) -> None:
        if self.pm is None:
            raise RuntimeError("Нет подключения к процессу.")
        data = self.pack(value, kind)
        self.pm.write_bytes(address, data, len(data))
