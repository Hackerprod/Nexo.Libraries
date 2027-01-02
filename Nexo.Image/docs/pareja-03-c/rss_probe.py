"""Una lectura de ru_maxrss por hijo, sin consultar relojes."""
import json
import resource
import subprocess
import sys

child = subprocess.run(['taskset', '-c', '0,1', sys.argv[1]], text=True, capture_output=True)
print(json.dumps({'returncode': child.returncode, 'stdout': child.stdout,
                  'stderr': child.stderr, 'maximum_rss_kib': resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss}))
raise SystemExit(child.returncode)
