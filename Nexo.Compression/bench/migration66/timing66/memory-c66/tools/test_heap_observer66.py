#!/usr/bin/env python3
"""Adversarial controls for the C memory observer's path/lifetime guards."""
import copy
import importlib.util
from pathlib import Path
import sys

if not __debug__:
    raise SystemExit('No se admite Python -O/-OO.')

SOURCE = Path(__file__).with_name('heap_observer66.py')
spec = importlib.util.spec_from_file_location('heap_observer66', SOURCE)
observer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(observer)


def passed(label, operation):
    try:
        operation()
    except SystemExit:
        return
    raise SystemExit(f'negative control was not detected: {label}')


def main():
    rows = [
        {'site': 'reader.ring', 'requested_bytes': 32768, 'address': '0x10000',
         'allocator': 'malloc-or-calloc', 'slab_class_bytes': None,
         'acquired': True, 'released': True},
        {'site': 'reader.literal_tree', 'requested_bytes': 8672, 'address': '0x11000',
         'allocator': 'malloc-or-calloc', 'slab_class_bytes': None,
         'acquired': True, 'released': True},
        {'site': 'reader.distance_tree', 'requested_bytes': 1024, 'address': '0x12000',
         'allocator': 'own-64k-taco', 'slab_class_bytes': 1024,
         'acquired': True, 'released': True},
        {'site': 'reader.aux_tree', 'requested_bytes': 1328, 'address': '0x13000',
         'allocator': 'malloc-or-calloc', 'slab_class_bytes': None,
         'acquired': True, 'released': True},
        {'site': 'reader.lengths', 'requested_bytes': 318, 'address': '0x14000',
         'allocator': 'own-64k-taco', 'slab_class_bytes': 320,
         'acquired': True, 'released': True},
    ]
    observer.validate_site_rows('D', True, rows)
    passed('wrong route/site', lambda: observer.validate_site_rows('S', True, rows))
    bad = copy.deepcopy(rows); bad[2]['allocator'] = 'malloc-or-calloc'; bad[2]['slab_class_bytes'] = None
    passed('wrong allocator path', lambda: observer.validate_site_rows('D', True, bad))
    bad = copy.deepcopy(rows); bad[4]['released'] = False
    passed('unobserved release', lambda: observer.validate_site_rows('D', True, bad))
    bad = copy.deepcopy(rows); bad[4]['address'] = bad[3]['address']
    passed('foreign/aliased live address', lambda: observer.validate_site_rows('D', True, bad))
    initial = [('reader.lengths', 318, {'len': '318', 'capacity': '318', 'width': '1'})]
    stable = copy.deepcopy(initial); stable[0][2]['capacity'] = '319'
    passed('capacity growth/change', lambda: observer.validate_stability('D', initial, stable))
    print('observer adversarial controls: positive and 5 negatives passed')


if __name__ == '__main__':
    main()
