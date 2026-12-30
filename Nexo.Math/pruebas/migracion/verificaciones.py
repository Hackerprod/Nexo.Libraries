"""Reproducción histórica y la misma cobertura funcional en el otro extremo."""
import os
import sys
from comun import (COMPILADOR, PAQUETE, exige, guardar, inventario, leer,
                   nuevo, sha, total)


def rutas(root):
    sys.path[:0] = [str(root / sub) for sub in ("pruebas", "benchmarks", "benchmarks/qr")]


def reproducir(env):
    root, out = env.proyecto, env.trabajo
    exige(env.rol in ("base", "destino"), "solo extremos")
    rutas(root)
    python = [sys.executable, "-B"]
    if env.rol == "base":
        old = env.destino / "historico/fuentes/Nexo.Math"
        antes = inventario(old)
        exige(antes == leer(env.destino / "historico/fuentes.json")["archivos"], "histórico modificado")
        env.orden(*python, "benchmarks/confirmar.py", "--auditar", cwd=old)
        exige(antes == inventario(old), "histórico modificado")
        env.orden(*python, "pruebas/reproducir.py", out, "--binarios", "--qr")
        exige(inventario(out / "fuentes/Nexo.Math") == env.fuentes, "reproducción no aislada")
        info = leer(out / "reproducción.json")
        exige(sum(len(v) for k, v in info.items() if k != "paquete") == 60, "huellas históricas")
    else:
        nuevo(out)
        for modulo, carpeta, flags in (
            ("pruebas/comprobar", "distribución", ()),
            ("pruebas/destinos", "destinos", ()),
            ("pruebas/verificar", "principal", ()),
            ("pruebas/verificar", "ampliado", ("--ampliado",)),
            ("benchmarks/medir", "banco", ("--solo-validar",)),
            ("benchmarks/qr/comparar", "qr", ("--solo-validar",)),
        ):
            env.orden(*python, modulo + ".py", out / carpeta, *flags)
        import bloques
        from informe import layout
        from diagnostico import compile_variants
        from auditar import lu_pivots
        from datos import cases
        bloques.run(out / "qr", out / "principal/debug")
        layout(out / "banco", leer(out / "banco/entorno.json")["núcleo"])
        compile_variants(out / "banco")
        estudio = lu_pivots(out / "banco", out / "banco", {c.name:c for c in cases()})
        esperado = leer(root / "benchmarks/resultados/contraste.json")["exponentes_LU"]
        exige(estudio == esperado, estudio)
        guardar(env.etapa / "pivotes.json", estudio)
    verificar(env)


def verificar(env):
    root, out = env.proyecto, env.trabajo
    rutas(root)
    from auditar import check_inputs, variants, tools
    from datos import cases
    from reproducir import qr_identity
    ref = leer(root / "pruebas/resultados/reproducción.json")
    informes = {}
    for banco in ("banco", "qr"):
        folder = out / banco
        info = leer(folder / "entorno.json")
        exige(info["nexo_sha256"] == env.id["sha256"] and info["revisión_Nexo_requerida"] ==
              COMPILADOR["base"][0], "identidad histórica o compilador inesperado")
        check_inputs(info)
        compiladores = tools(info)
        for programa, checksum in info["ejecutables"].items():
            exige(sha(folder / programa) == checksum, programa)
        informes[banco] = dict(SHA256=sha(folder / "entorno.json"), revisión_real=env.id["revisión"],
                               cli=env.id["sha256"], herramientas=compiladores)
    qr = out / "qr"
    if not (qr / "identidad-qr.json").exists():
        qr_identity(qr)
    antes = inventario(qr / "control/Nexo.Math")
    permitidos = {"dense/factor.n", *[d + "/nexo.lock" for d in
                  ("ejemplos", "pruebas/contratos", "pruebas/corpus", "benchmarks/nexo")]}
    exige(set(antes) == set(env.fuentes) and
          {k for k in antes if antes[k] != env.fuentes[k]} == permitidos, "otra variante de QR")
    guard = "    if Direct(a, head, k, edit y) {\n        return;\n    }\n"
    exige((root/"dense/factor.n").read_text().replace(guard, "") ==
          (qr / "control/Nexo.Math/dense/factor.n").read_text(), "selector de QR")
    guardar(env.etapa / "selector.json", dict(sha256=total(antes), parche=guard,
                                           cambios={k:antes[k] for k in sorted(permitidos)}))
    # Los tres programas sin vectorizar se comprueban en los veinte casos.
    catalog = {c.name:c for c in cases()}
    resultados = variants(out / "banco", out / "banco", catalog, catalog)
    control = leer(root / "benchmarks/resultados/contraste.json")["variantes"]
    exige(all(resultados[n] == old for n, old in control.items()), "variantes de control")
    guardar(env.etapa / "variantes.json", resultados)
    archivos = {}
    for conjunto, carpetas in {
        "principal": ("huellas_iguales_en_copia_limpia", "compilaciones_iguales_en_copia_limpia"),
        "ampliado": ("ampliado_igual_en_copia_limpia",),
        "distribución": ("distribución",),
        "destinos": ("destinos",),
        "banco": ("variantes",),
        "qr": ("datos_qr", "compilaciones_qr", "bloques", "identidad_qr"),
    }.items():
        for grupo in carpetas:
            for nombre, esperado in ref[grupo].items():
                sub = conjunto
                if sub == "principal" and (nombre.startswith("entrada") or nombre == "validación.json"
                                          or grupo.startswith("compilaciones")):
                    sub = "banco"
                key = sub + "/" + nombre
                actual = sha(out / key)
                archivos[key] = actual
                cambiable = nombre in {"Nexo", "nexo.c", "diagnóstico/Nexo", "diagnóstico/sin-vectorizar.c",
                                       "Ampliada", "SinVectorizar", "oráculo-Nexo", "oráculo-Ampliada",
                                       "ampliada.c", "control.c", "identidad-qr.json"}
                exige(actual == esperado or (env.rol == "destino" and cambiable), ("huella", key))
    for grupo in ("principal", "ampliado"):
        for nombre in ("intérprete.txt", "normal.txt", "debug.txt", "normal", "debug"):
            archivos[f"{grupo}/{nombre}"] = sha(out / grupo / nombre)
    for nombre in ("banco/rss", "qr/rss", "banco/diagnóstico/compilación.json",
                   "banco/diagnóstico/recompilado", "qr/Nexo.txt", "qr/Ampliada.txt",
                   "qr/regresiones.bin"):
        archivos[nombre] = sha(out / nombre)
    for carpeta, n, tres in (("principal",1887,774), ("ampliado",21361,1942)):
        exact = leer(out / carpeta / "exactitud.json")
        exige(exact["nexomath_lock"] == PAQUETE and (exact["casos"], exact["casos_pequeños"]) == (n,tres)
              and len(set(exact["salidas_pequeñas"].values())) == 1, carpeta)
    exige(leer(qr / "regresiones.json")["casos"] == 18471 and leer(qr / "bloques.json")["casos"] == 126,
          "cobertura de QR")
    guardar(env.etapa / "verificación.json", dict(compilador=env.id, informes=informes, archivos=archivos))
