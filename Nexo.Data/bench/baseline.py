"""Verifica los dos pilotos de 6.400 filas contra las huellas previas a la implementación."""
import json
from fixtures import HERE, generate, require
from oracle import reference


def baseline():
    result = {}
    for profile in ("csv", "mixed"):
        data = generate(profile, 6400)
        expected = reference(profile, 6400)
        result[profile] = dict(first=data["first"], inputs=data["inputs"],
                               counts=expected["counts"], outputs=expected["outputs"])
    return json.loads(json.dumps(result))


if __name__ == "__main__":
    require(baseline() == json.loads((HERE / "baseline.json").read_text()), "Piloto modificado")
    print("Pilotos C y M de 6.400 filas verificados.")
