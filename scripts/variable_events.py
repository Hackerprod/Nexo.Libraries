"""Casos comunes al catálogo y al observador del motor de estilos real."""

# Cada nodo declara nombres explícitos, el texto de cada consumidor y su
# canal. La última marca permite identificar el ámbito sin conocer el orden
# de las llamadas. D es hoja de estilos e I es atributo inline.
def events():
    base = "--base:20px;--alias:var(--base)"
    blur = "--a:calc(1px/**/+/**/2px);--b:var(--a)"
    width = ("N", "var(--alias,7px)")
    cases = [
        ("DD", base + ";width:var(--alias)", "--base:90px;width:var(--alias,7px)",
         ["--base", "--alias"], ["--base"], [("N", "var(--alias)")], [width]),
        ("II", base, "--base:90px;--alias:var(--base);width:var(--alias,7px)",
         ["--base", "--alias"], ["--base", "--alias"], [], [width]),
        ("DI", base, "--base:90px;--alias:inherit;width:var(--alias,7px)",
         ["--base", "--alias"], ["--base"], [], [width]),
        ("ID", base, "--base:90px;--alias:unset;width:var(--alias,7px)",
         ["--base", "--alias"], ["--base"], [], [width]),
        ("DD", base, "--alias:initial;width:var(--alias,7px)",
         ["--base", "--alias"], ["--alias"], [], [width]),
        ("II", base, "--alias:revert;width:var(--alias,7px)",
         ["--base", "--alias"], ["--alias"], [], [width]),
        ("DD", "--alias:var(--missing,)", "width:var(--alias,7px)",
         ["--alias"], [], [], [width]),
        ("DI", "--a:var(--b);--b:var(--a)", "--alias:var(--b,13px);width:var(--alias,7px)",
         ["--a", "--b"], ["--alias"], [], [width]),
        ("II", "--a:var(--a,5px)", "width:var(--a);margin:var(--a,3px) 5px",
         ["--a"], [], [], [("N", "var(--a)"), ("N", "var(--a,3px) 5px")]),
        ("ID", base, "margin:var(--alias) 1px;content:'x' var(--alias)",
         ["--base", "--alias"], [], [], [("N", "var(--alias) 1px")]),
        ("DD", blur, "--a:9px;width:var(--b);backdrop-filter:blur(var(--b))",
         ["--a", "--b"], ["--a"], [], [("N", "var(--b)"), ("B", "blur(var(--b))")]),
        ("II", blur, "--a:9px;width:var(--b);-webkit-backdrop-filter:blur(var(--b))",
         ["--a", "--b"], ["--a"], [], [("N", "var(--b)"), ("B", "blur(var(--b))")]),
        ("DI", blur.replace("/**/", "/*\n*/"), "--c:var(--b);margin:var(--c);backdrop-filter:blur(var(--c))",
         ["--a", "--b"], ["--c"], [], [("N", "var(--c)"), ("B", "blur(var(--c))")]),
        ("ID", blur + ";-webkit-backdrop-filter:blur(var(--a))",
         "--a:4px;--b:var(--a);width:var(--b);backdrop-filter:blur(var(--b))",
         ["--a", "--b"], ["--a", "--b"], [("B", "blur(var(--a))")],
         [("N", "var(--b)"), ("B", "blur(var(--b))")]),
    ]
    for i, (mode, p, c, pn, cn, pq, cq) in enumerate(cases):
        marker = f"--audit{i}"
        parent = (mode[0], f"{marker}p:1;{p}", [marker + "p", *pn], pq)
        child = (mode[1], f"{marker}c:1;{c}", [marker + "c", *cn], cq)
        yield f"audit-{i}", parent, child


if __name__ == "__main__":
    for name, *nodes in events():
        print(name, *(f"{mode} {body.encode().hex()} {keys[0]} {len(queries)}"
                      for mode, body, keys, queries in nodes))
