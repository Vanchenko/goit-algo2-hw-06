import ipaddress
import math
import re
import sys
import time
from typing import Iterable, List

import mmh3
from rich.console import Console
from rich.table import Table


class HyperLogLog:
    """Реалізація алгоритму HyperLogLog для наближеного підрахунку унікальних елементів."""

    def __init__(self, b: int = 10):
        if not isinstance(b, int) or not 4 <= b <= 16:
            raise ValueError("b must be an integer in range [4, 16]")

        self.b = b
        self.m = 1 << b
        self.registers = [0] * self.m

    def add(self, item: str):
        if not isinstance(item, str) or not item:
            raise ValueError("item must be a non-empty string")

        hash_value = mmh3.hash(item, signed=False)
        index = hash_value & (self.m - 1)
        w = hash_value >> self.b
        rank = self._rank(w, 32 - self.b)
        self.registers[index] = max(self.registers[index], rank)

    def count(self) -> int:
        """Оцінка кількості унікальних елементів."""
        indicator = sum(2.0 ** (-register) for register in self.registers)
        estimate = self._alpha_m() * (self.m**2) / indicator

        zero_registers = self.registers.count(0)
        if estimate <= 2.5 * self.m and zero_registers > 0:
            estimate = self.m * math.log(self.m / zero_registers)

        return int(round(estimate))

    def _alpha_m(self) -> float:
        if self.m == 16:
            return 0.673
        if self.m == 32:
            return 0.697
        if self.m == 64:
            return 0.709
        return 0.7213 / (1 + 1.079 / self.m)

    @staticmethod
    def _rank(value: int, max_bits: int) -> int:
        if value == 0:
            return max_bits + 1
        return max_bits - value.bit_length() + 1


def load_ip_addresses(filename: str) -> List[str]:
    """Завантаження IP-адрес з лог-файлу з ігноруванням некоректних рядків."""
    ip_addresses: List[str] = []
    ip_pattern = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")

    with open(filename, "r", encoding="utf-8", errors="ignore") as file:
        for line in file:
            match = ip_pattern.search(line)
            if not match:
                continue

            candidate = match.group()
            try:
                ipaddress.IPv4Address(candidate)
            except ipaddress.AddressValueError:
                continue

            ip_addresses.append(candidate)

    return ip_addresses


def exact_count_unique(ip_addresses: Iterable[str]) -> int:
    """Точний підрахунок унікальних IP-адрес за допомогою set."""
    return len(set(ip_addresses))


def approximate_count_unique(ip_addresses: Iterable[str], b: int = 10) -> int:
    """Наближений підрахунок унікальних IP-адрес за допомогою HyperLogLog."""
    hll = HyperLogLog(b=b)
    for ip in ip_addresses:
        hll.add(ip)
    return hll.count()


def benchmark(filename: str):
    """Порівняння точного підрахунку та HyperLogLog."""
    console = Console()
    ip_addresses = load_ip_addresses(filename)

    start_time = time.perf_counter()
    exact_count = exact_count_unique(ip_addresses)
    exact_time = time.perf_counter() - start_time

    start_time = time.perf_counter()
    hll_count = approximate_count_unique(ip_addresses)
    hll_time = time.perf_counter() - start_time

    table = Table(title="Результати порівняння", show_header=True, header_style="bold magenta")
    table.add_column("", justify="left")
    table.add_column("Точний підрахунок", justify="right")
    table.add_column("HyperLogLog", justify="right")

    table.add_row("Унікальні елементи", f"{exact_count:,}", f"{hll_count:,}")
    table.add_row("Час виконання (сек.)", f"{exact_time:.5f}", f"{hll_time:.5f}")

    console.print(table)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Вкажіть шлях до файлу логів.")
        sys.exit(1)

    benchmark(sys.argv[1])
