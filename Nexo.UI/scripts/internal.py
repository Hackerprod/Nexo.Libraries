"""Verificar por nombre la selección de pruebas, las promesas y la confianza."""
from collections import Counter
import json
from pathlib import Path
import sys

# El lector anterior residía bajo declaration. La correspondencia es
# declaration.textual -> textual y declaration.lexer -> lexer.
NAMES = """
css.tokens.TestBoundedNumber
dom.TestOwnerAndBounds
dom.TestNonreciprocalRemove
dom.html.TestKeyCollision
dom.html.TestOpenIndex
dom.html.entities.TestReferenceBounds
dom.html.tokens.TestTokenLimits
selector.tokens.TestSelectorTokens
selector.parser.TestSelectorRollback
selector.parser.TestSelectorRecovery
selector.conditions.TestMatchOrdinals
selector.evaluation.TestMatchColumns
selector.evaluation.TestMatchHasBoundary
textual.TestUnicodeEscapes
lexer.TestLexicalTails
declaration.components.TestOuterComponents
declaration.pending.TestPendingPhases
declaration.block.TestEffectiveBytes
declaration.block.TestMasking
declaration.block.TestAtomicPublication
lexer.TestCountedIntervals
variable.TestChannels
variable.TestPrivateTerminal
variable.TestLevels
variable.TestKeyIndexes
variable.engine.TestLevelCharges
variable.engine.TestLevelExtremes
variable.engine.TestAcquisition
variable.engine.TestRepeatedActive
variable.engine.TestSerialActive
media.TestMediaDiagnostics
media.TestMediaProfile
media.TestMediaLogic
media.TestMediaEnvironment
media.TestMediaFolding
media.scan.TestMediaRecovery
media.feature.TestMediaThresholds
cascade.TestPriorityExtremes
cascade.TestReducedGroups
cascade.TestAtomicRules
cascade.TestTargetSpecificity
cascade.TestStableNames
cascade.TestNameCollisions
cascade.TestWinningViews
cascade.TestEmptyScope
""".split()
SYMBOLS = """
text_byte_at text_room text_slice f64_bits f64_of_bits u64_high u64_leading
u64_trailing text_word_at text_byte_len text_find_byte text_append text_to_bytes
text_add_bytes list_room list_append arena_tag
""".split()


def load(name):
    info = json.loads((Path(sys.argv[1]) / (name + ".json")).read_text())
    if info["errors"] != []:
        raise SystemExit(f"{name}, errores {info['errors']}")
    return info


tests = load("tests")
actual = Counter(t["name"] for t in tests["tests"])
if len(set(NAMES)) != 45 or actual != Counter(NAMES):
    raise SystemExit(f"Pruebas ausentes {Counter(NAMES) - actual}, inesperadas {actual - Counter(NAMES)}")
for test in tests["tests"]:
    if test["passed"] is not True:
        raise SystemExit(f"Prueba interna fallida {test}")
    print("bien", test["name"])
if tests["passed"] != len(NAMES) or tests["failed"] != 0:
    raise SystemExit(f"Totales de pruebas incorrectos {tests['passed']} / {tests['failed']}")
print(f"{len(NAMES)} pruebas internas correctas")

costs = load("costs")
queries = [f["name"] for f in costs["functions"]
           if f["name"].startswith(("dom.", "selector.")) and "no_alloc" in f["promises"]]
if len(queries) != 95 or len(set(queries)) != 95:
    raise SystemExit("Revisar las 95 promesas no_alloc de DOM y selectores")
for name in ("media.Compile", "media.Profile", "cascade.Prepare", "cascade.Select", "cascade.Compute"):
    fn, = [f for f in costs["functions"] if f["name"] == name]
    if "no_io" not in fn["promises"]:
        raise SystemExit(f"Falta no_io en {name}")
    print(f"{name}, no_io, {len(fn['allocations'])} sitios estáticos")
media = ["media." + name for name in ("DefaultEnvironment", "Evaluate", "Matches", "And", "Or", "Not")]
cascade = ["cascade." + name for name in ("Compare", "WinnerIndex", "CustomCount", "CustomAt", "Custom", "Content")]
for name in queries + media + cascade + ["declaration.TokenAt", "declaration.HasVariable", "variable.Defaults", "variable.LocalCount"]:
    fn, = [f for f in costs["functions"] if f["name"] == name]
    if (fn["allocates"] != "never" or fn["certainty"] != "verified" or fn["max_allocations"] != 0
            or fn["allocations"] != [] or not {"no_alloc", "no_io"}.issubset(fn["promises"])):
        raise SystemExit(f"Revisar las reservas o promesas de {fn}")
    if name not in queries:
        print(f"{name}, no_alloc y no_io verificados, cero sitios")
print("DOM y selectores, 95 funciones no_alloc y no_io verificadas, cero sitios")

trust = load("trust")
if (Counter(m["name"] for m in trust["modules"]) != Counter(["std.prelude", "std.arena"])
        or any(m["links"] for m in trust["modules"])
        or Counter(f["symbol"] for f in trust["functions"]) != Counter(SYMBOLS)):
    raise SystemExit("Revisar las dependencias en nexo check --trust --json")
print(f"{len(SYMBOLS)} símbolos de std.prelude y std.arena, sin enlaces de producción")
