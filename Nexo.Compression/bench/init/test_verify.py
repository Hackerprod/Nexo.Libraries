"""Controles negativos del verificador sobre una copia de las muestras."""
from pathlib import Path
import tempfile

from verify import collect, read, HERE


def main():
    if not __debug__:
        raise SystemExit('No se admite -O.')
    dest = HERE / 'results'
    cases = read(dest / 'cases.json')
    src = (dest / 'samples.tsv').read_text().splitlines()
    collect(dest / 'samples.tsv', cases)
    broken = [src[:-1], [src[0], src[2], src[1], *src[3:]]]
    for index, replacement in [(4, 99_999_999), (5, 0), (10, -1), (11, 0), (12, 0)]:
        fields = src[1].split('\t')
        fields[index] = str(replacement)
        broken.append([src[0], '\t'.join(fields), *src[2:]])
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / 'bad.tsv'
        for i, sample in enumerate(broken):
            path.write_text('\n'.join(sample) + '\n')
            try:
                collect(path, cases)
            except AssertionError:
                continue
            raise AssertionError(f'Se aceptó la alteración {i}')
    print(f'{len(broken)} alteraciones detectadas')


if __name__ == '__main__':
    main()
