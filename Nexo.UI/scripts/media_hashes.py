"""Huellas de las primeras diez etapas, de medios y de cascada, por separado y en conjunto."""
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


CASCADE = {
    "habitual": ("203d70fa065897af5d6630724b4e385b4972202222c129ac060498bd777b4544",
                 "8dcbdf847af1735dd90dc009f25ba877c70da268b184a45b38468d191d167d07"),
    "ampliada": ("88937864395a34572a2dac7373c8c4a60acdb8383b9472e594f444a9f8b922fd",
                 "26a5769679cd065fb1e1a86b996362320cc2d891898529a3dee516ff0eb8c897"),
}
COMBINED = {
    "habitual": (
        "da4e973a4f8d4a440f14436bf796587b13c521cf3180c38397f1e667caf81c89",
        "78a34d22b290eb68ccaff15733163d247de6b3389a6e7888463c474d4ff28a94",
        "2c2cd4b71d726220a589b9acd9c232a98dee1f0c89bdff353601597299014fa7"),
    "ampliada": (
        "bc490dbd99e19e657d0c0f122ec5a7c32496487c2e18f5f7b217ea062fd49199",
        "466e75f93c2c4384b7a8083ebec7ba74e62e160a02faac43974a2805198dc1bd",
        "1dbfc7c545277c01464df32664c6a596245d498b4f258d461ccff2c5780cfb56"),
}


def verify(root):
    name = root.name
    for index, part in enumerate(("input", "expected", "run", "build")):
        prefix, full, media, cascade, combined = (sha256() for _ in range(5))
        active = prefix
        with (root / part).open("rb") as stream:
            for line in stream:
                combined.update(line)
                if line == b"@cascade\n":
                    if active is not media:
                        raise SystemExit(f"Cabecera @cascade inesperada en {name}/{part}")
                    active = cascade
                    continue
                if active is not cascade:
                    full.update(line)
                if line == b"@media\n":
                    if active is not prefix:
                        raise SystemExit(f"Cabecera @media inesperada en {name}/{part}")
                    active = media
                else:
                    active.update(line)
        if active is not cascade:
            raise SystemExit(f"Falta @cascade en {name}/{part}")
        for section, digest, wanted in (("prefijo", prefix, PREFIX[name][min(index, 2)]),
                                        ("medios", media, MEDIA[name][min(index, 1)]),
                                        ("hasta-medios", full, FULL[name][min(index, 2)]),
                                        ("cascada", cascade, CASCADE[name][min(index, 1)]),
                                        ("completo", combined, COMBINED[name][min(index, 2)])):
            print(f"SHA-256 {name} {part} {section} {digest.hexdigest()}")
            if digest.hexdigest() != wanted:
                raise SystemExit(f"Ha cambiado {name}/{part}, {section}, esperaba {wanted}")


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
