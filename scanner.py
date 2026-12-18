"""Conservative scanner for readable loaded-module memory in offline games."""
from __future__ import annotations
import struct
from dataclasses import dataclass
import pymem
import pymem.process

FORMATS = {
    "Int32": ("i", 4),
    "Int64": ("q", 8),
    "Float32": ("f", 4),
    "Float64": ("d", 8),
}

@dataclass
class ScanResult:
    address: int
    value: int | float
    module: str

class MemoryScanner:
    def __init__(self) -> None:
        self.pm = None
        self.pid = None
        self.modules = []
        self.results: list[ScanResult] = []

    def attach(self, pid: int) -> None:
        self.detach()
        self.pm = pymem.Pymem()
        self.pm.open_process_from_id(pid)
        self.pid = pid
        self.modules = list(pymem.process.list_process_modules(self.pm.process_handle))
        if not self.modules:
            self.detach()
            raise RuntimeError("У процесса не удалось обнаружить загруженные модули.")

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
        fmt, _ = FORMATS[kind]
        return struct.pack("<" + fmt, value)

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

    def first_scan(self, value: int | float, kind: str, limit: int = 20000) -> list[ScanResult]:
        if self.pm is None:
            raise RuntimeError("Сначала подключитесь к игре.")
        needle = self.pack(value, kind)
        found: list[ScanResult] = []
        for module in self.modules:
            for base, data in self._module_chunks(module):
                start = 0
                while len(found) < limit:
                    index = data.find(needle, start)
                    if index < 0:
                        break
                    found.append(ScanResult(base + index, value, str(module.name)))
                    start = index + 1
                if len(found) >= limit:
                    break
            if len(found) >= limit:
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
