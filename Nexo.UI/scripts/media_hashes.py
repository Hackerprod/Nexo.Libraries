"""Conservar los flujos de la etapa 10 y fijar los flujos de la 11 por separado."""
from hashlib import sha256
from pathlib import Path
import sys

# En cada grupo, entrada, referencia y ambos consumidores (run y build).
PREFIX = {
    "habitual": (
        "618e503d7e4a3cf6f430f4a3def3e809b4a00cb56db67c089d318977a8466d16",
        "9ac8f5d04987f126dfd93c7406c83351084df923c6bf23814f75a0215f92ef51",
        "4a80c2e940e901dbde86f6376882645630d926c2b1df2592572311ddccf897a6"),
    "ampliada": (
        "4c0c74235b6eda306b7934b804d25948dd5c4192ec3ea375320d73e502df59e6",
        "f4e821b03a81fd9951ac8a7b3404917f13237efe1ce51453d03fc33bb90c19eb",
        "9cb245d8be2fa624e38ec3a2d73e5af446207d01caaed8dd4d4e247d84f70a04"),
}
FULL = {
    "habitual": (
        "f690a29b5ebc7d94a709b3942f1ad0d403b0e7c90710d71304d2249a2ed1db75",
        "703c72ba6274b8dc3cd9badf6dbb7c73f028549025142dfcbc2988977e7b83da",
        "a8c86c5d3bd8ca0f8dcdc0b02d9c9b8bc8d2cb7dfeffad8ea20295d0951c05db"),
    "ampliada": (
        "32f393a91f5c7a01d6bdac019f25506068c81d264518441187363d33ba87e591",
        "c5cc0f9c1c9a88c525122bea3e08f42fd6583e998a4364d87030e842d9be88ea",
        "5b95b3e4e860d5f3bd60d8dbf47e7de3ae389b6b9e3b48c223f98ccbff0c3dbc"),
}
# Solo los bytes tras la cabecera. La nueva sección exige igualdad binaria.
MEDIA = {
    "habitual": ("1ba90fd682a86e06e08bf605eb483d08520657a9d97613cdc83d5c0df596b7f1",
                 "7848a9f809798583cbc3ec07320fba44d77664246500b271123d649a4136130d"),
    "ampliada": ("24de10fb382d66210e11ba86e41358d4ae6dea189e11dc9d03feb9641e0b7ef1",
                 "8a1a1a6ea8c13eea517b2d0836d59072d0bf091516adff1a5b1996d6dd3022b0"),
}


def verify(root):
    name = root.name
    for index, part in enumerate(("input", "expected", "run", "build")):
        prefix, full, media = sha256(), sha256(), sha256()
        found = False
        with (root / part).open("rb") as stream:
            for line in stream:
                full.update(line)
                if line == b"@media\n":
                    if found:
                        raise SystemExit(f"Cabecera @media duplicada en {name}/{part}")
                    found = True
                else:
                    (media if found else prefix).update(line)
        if not found:
            raise SystemExit(f"Falta @media en {name}/{part}")
        for section, digest, wanted in (("prefijo", prefix, PREFIX[name][min(index, 2)]),
                                        ("medios", media, MEDIA[name][min(index, 1)]),
                                        ("completo", full, FULL[name][min(index, 2)])):
            print(f"SHA-256 {name} {part} {section} {digest.hexdigest()}")
            if digest.hexdigest() != wanted:
                raise SystemExit(f"Ha cambiado {name}/{part}, {section}, esperaba {wanted}")


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
