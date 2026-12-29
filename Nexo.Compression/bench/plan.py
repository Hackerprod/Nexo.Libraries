"""Plan completo del banco. El orden y las agrupaciones son reproducibles."""

from dataclasses import dataclass
import random

from corpus import LENGTHS

SEED = 0x1951C3
TARGET = 100_000_000
ROUNDS = 9
WARM = 2
PHASES = ('memoria', 'conocido', 'flujo64', 'flujo4', 'archivos', 'mensajes', 'ram')
FORMATS = ('raw', 'zlib', 'gzip')
LEVELS = {
    'nexo': (1, 0),                     # Fast, Store
    'zlib': (11, 1, 6, 9),              # 11 identifica nivel 1 con Z_FIXED
    'libdeflate': (1, 6, 12),
    'go': (1, -1, 9),
    'rust': (1, 6, 9),
}
PAYLOADS = ('stored', 'fixed', 'dynamic', 'fast', 'store')
REFERENCE = {
    'Z': [10166, 1033, 1220, 1070],
    'R': [1048896, 1048896, 1048661, 1048666],
    'L': [351452, 221896, 234494, 174489],
    'P': [19302, 7033, 7237, 7067],
}


@dataclass(frozen=True)
class Case:
    phase: str
    mode: str
    fmt: int
    data: str
    operation: str
    variant: str
    engine: str
    level: int
    chunk: int = 65536
    repeat: int = 1

    @property
    def key(self):
        level = str(self.level) if self.operation == 'c' else '-'
        return '.'.join((self.phase, self.operation, FORMATS[self.fmt], self.data,
                         self.variant, self.engine, level))

    @property
    def source(self):
        if self.operation == 'c':
            return self.data
        return f'{self.data}.{FORMATS[self.fmt]}.{self.variant}'

    @property
    def label(self):
        if self.operation == 'd':
            return self.engine
        if self.engine == 'nexo':
            return 'Fast' if self.level else 'Store'
        if self.engine == 'zlib' and self.level == 11:
            return 'zlib-1-fijo'
        if self.engine == 'go' and self.level == -1:
            return 'go-default'
        return f'{self.engine}-{self.level}'


def plan():
    for phase, mode, chunk in (
            ('memoria', 'own', 65536), ('conocido', 'pre', 65536),
            ('flujo64', 'flow', 65536), ('flujo4', 'flow', 4096), ('archivos', 'file', 65536)):
        for fmt in range(3):
            for data in 'ZRLP':
                for engine, levels in LEVELS.items():
                    if mode in ('flow', 'file') and engine == 'libdeflate':
                        continue
                    for level in levels if mode != 'file' else levels[:1]:
                        yield Case(phase, mode, fmt, data, 'c', '-', engine, level, chunk)
                    variants = ('dynamic',) if mode == 'file' else PAYLOADS
                    if fmt == 2:
                        variants += ('multi',)
                    for variant in variants:
                        yield Case(phase, mode, fmt, data, 'd', variant, engine, 0, chunk)
                if fmt == 2 and mode == 'file':
                    yield Case(phase, mode, fmt, data, 'c', '-', 'gnu', 6)
                    for variant in ('dynamic', 'multi'):
                        yield Case(phase, mode, fmt, data, 'd', variant, 'gnu', 0)
    for data in [f'm{n}' for n in LENGTHS] + ['C']:
        for engine, levels in LEVELS.items():
            for level in levels:
                yield Case('mensajes', 'own', 0, data, 'c', '-', engine, level)
            yield Case('mensajes', 'own', 0, data, 'd', 'z6', engine, 0)
    for repeat in (8, 128):
        for data in 'ZR':
            for engine in ('nexo', 'zlib', 'go', 'rust'):
                for level in (LEVELS[engine] if engine == 'nexo' else LEVELS[engine][:1]):
                    yield Case('ram', 'flow', 2, data + str(repeat), 'c', '-', engine, level, 65536, repeat)
                yield Case('ram', 'flow', 2, data + str(repeat), 'd', 'member', engine, 0, 65536, repeat)


def source_name(row):
    if row.phase == 'ram':
        return row.data[0] + ('.gzip.member' if row.operation == 'd' else '')
    return row.source


def order(rows, phase, round_id):
    keys = sorted(k for k, row in rows.items() if row['phase'] == phase)
    random.Random(SEED + 100 * (PHASES + ('sumidero',)).index(phase) + round_id).shuffle(keys)
    return keys
