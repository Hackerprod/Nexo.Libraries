"""Regresión de rutas y del histórico local, sin compilar ni medir."""
from io import BytesIO
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest
from unittest.mock import patch

from text_measure import BASE_TREE, REV, ROOT, prepare_base
import ui_paths
from ui_paths import LocalHistory

# Solo subcomandos y programas, nunca el nombre de la opción --no-lazy-fetch.
FETCH = r"(?:^|\s)fetch(?:\s|$)"
TRANSPORT = r"\b(?:upload-pack|receive-pack|remote-\w+|ssh|curl)\b|(?:^|\s)push(?:\s|$)"


def original_files(source):
    """El oráculo depende del árbol Git, sin leer el tar que se pone a prueba."""
    history = LocalHistory(source, REV, BASE_TREE)
    entries = {}
    for item in history.read("ls-tree", "-rz", "--full-tree", REV).split(b"\0"):
        if item:
            header, name = item.split(b"\t", 1)
            mode, kind, oid = header.split()
            if kind != b"blob" or mode not in (b"100644", b"100755"):
                raise ValueError(f"Entrada imprevista en {REV} ({name!r})")
            entries[os.fsdecode(name)] = (history.read("cat-file", "blob", oid), mode == b"100755")
    return entries


class Paths(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="prueba de rutas ")
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name).resolve()
        self.dest = self.work / "base-ui"
        self.dest.mkdir()

    def test_contents(self):
        prepare_base(self.dest)
        expected = original_files(ROOT)
        self.assertEqual(len(expected), 117)
        self.assertTrue({".gitignore", "LICENSE", "ui.n", "nexo.toml", "tests/nexo.lock"} <= expected.keys())
        self.assertEqual({name for name, (_, executable) in expected.items() if executable},
                         {"scripts/check.sh", "scripts/check-variable-runtime.sh", "scripts/upstream.sh"})
        actual = {}
        for path in self.dest.rglob("*"):
            self.assertFalse(path.is_symlink())
            name = path.relative_to(self.dest).as_posix()
            if path.is_dir():
                self.assertTrue(any(key.startswith(name + "/") for key in expected), name)
            else:
                actual[name] = (path.read_bytes(), bool(path.stat().st_mode & 0o100))
        self.assertEqual(actual.keys(), expected.keys())
        for name, pair in expected.items():
            self.assertEqual(actual[name], pair, name)

    def test_old_archive_and_missing_lock(self):
        history = LocalHistory(ROOT, REV, BASE_TREE)
        empty = history.read("archive", "--format=tar", REV, cwd=ROOT)
        # Git puede dejar solo una cabecera PAX global y el terminador.
        # tarfile.open rechaza este caso aunque Git haya devuelto cero.
        if empty[:512].strip(b"\0"):
            header = tarfile.TarInfo.frombuf(empty[:512], "utf-8", "strict")
            self.assertEqual(header.type, tarfile.XGLTYPE)
            body = empty[512 + ((header.size + 511) // 512) * 512:]
        else:
            body = empty
        self.assertGreaterEqual(len(body), 1024)
        self.assertFalse(body.strip(b"\0"))
        incomplete = history.read("archive", "--format=tar", REV, "--", ".", ":(exclude)tests/nexo.lock")
        with tarfile.open(fileobj=BytesIO(incomplete)) as tar:
            self.assertNotIn("tests/nexo.lock", tar.getnames())
            self.assertIn("ui.n", tar.getnames())
        read = LocalHistory.read
        for archive in (empty, incomplete):
            def altered(instance, *args):
                return archive if args[0] == "archive" else read(instance, *args)
            with patch.object(LocalHistory, "read", altered):
                with self.assertRaisesRegex(ValueError, f"{REV}.*clon completo.*Tar"):
                    prepare_base(self.dest)
            self.assertEqual(list(self.dest.iterdir()), [])

    def test_git_without_local_mode(self):
        log = self.work / "invocations"
        git = self.work / "git"
        git.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$INVOCATIONS"\nexit 129\n')
        git.chmod(0o700)
        with patch.dict(os.environ, PATH=str(self.work), INVOCATIONS=str(log)):
            for operation in (lambda: prepare_base(self.dest), lambda: original_files(ROOT)):
                with self.assertRaisesRegex(ValueError, f"{REV}.*--no-lazy-fetch"):
                    operation()
        self.assertEqual(len(log.read_text().splitlines()), 2)
        for line in log.read_text().splitlines():
            self.assertTrue(line.startswith("--no-lazy-fetch ") and line.endswith(" --version"), line)

    def test_local_only(self):
        traces = Path(tempfile.mkdtemp(prefix="ui-git-")).resolve()
        print(f"Trazas de Git en {traces}", flush=True)
        repo = self.work / "partial"
        remote = self.work / "remote"
        # El único remoto del ensayo es un repositorio local vacío.
        clean = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        clean.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull)
        with patch.dict(os.environ, clean, clear=True):
            def git(*args):
                subprocess.run(["git", *args], check=True)
            git("init", "-q", "--bare", remote)
            git("init", "-q", repo)

            def rejected(label, reason):
                for name, run in (("base", lambda: prepare_base(self.dest, repo)),
                                  ("oracle", lambda: original_files(repo))):
                    path = traces / f"{label}-{name}"
                    with patch.dict(os.environ, GIT_TRACE=str(path)):
                        with self.assertRaisesRegex(ValueError, f"{REV}.*clon completo.*{reason}"):
                            run()
                    log = path.read_text()
                    self.assertIn("rev-parse --show-toplevel", log)
                    self.assertNotRegex(log, FETCH)
                    self.assertNotRegex(log, TRANSPORT)
                    self.assertNotIn("git archive", log)
                    self.assertEqual(list(self.dest.iterdir()), [])
                    if label != "absent":
                        self.assertNotIn("git cat-file", log)

            rejected("absent", "")
            git("-C", repo, "remote", "add", "origin", remote)
            git("-C", repo, "config", "remote.origin.promisor", "true")
            git("-C", repo, "config", "remote.origin.partialclonefilter", "blob:none")
            trace = traces / "control"
            with patch.dict(os.environ, GIT_TRACE=str(trace), GIT_ALLOW_PROTOCOL="file"):
                result = subprocess.run(["git", "-C", repo, "cat-file", "-e", REV], capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            log = trace.read_text()
            self.assertRegex(log, FETCH)
            self.assertIn("upload-pack", log)
            self.assertIn(str(remote), log)
            rejected("partial", "promisor")
            (repo / ".git/shallow").write_text(REV + "\n")
            rejected("shallow", "superficial")
            self.assertFalse(any(p.is_file() for p in (repo / ".git/objects").rglob("*")))

    def test_status(self):
        repo = self.work / "AetherUI"
        subprocess.run(["git", "init", "-q", repo], check=True)
        subprocess.run(["git", "-C", repo, "-c", "user.name=test", "-c", "user.email=test@example.org",
                        "-c", "commit.gpgSign=false", "commit", "-qm", "vacío", "--allow-empty"], check=True)
        rev = subprocess.check_output(["git", "-C", repo, "rev-parse", "--verify", "HEAD"], text=True).strip()
        with patch.object(ui_paths, "AETHER_REV", rev):
            self.assertEqual(ui_paths.verify_aether(repo), rev)
            dirty = repo / "pendiente"
            dirty.touch()
            with self.assertRaisesRegex(SystemExit, "cambios"):
                ui_paths.verify_aether(repo)
            dirty.unlink()
            bad = self.work / "índice"
            bad.write_bytes(b"bad")
            with patch.dict(os.environ, GIT_INDEX_FILE=str(bad)):
                # Comprobar el índice roto sin confundirlo con un HEAD incorrecto.
                with self.assertRaises(subprocess.CalledProcessError) as failure:
                    ui_paths.verify_aether(repo)
                self.assertIn("status", failure.exception.cmd)
                self.assertEqual(failure.exception.output, "")
                self.assertTrue(failure.exception.stderr)

    def test_tracking(self):
        top = self.work / "Libraries"
        clone = self.work / "Nexo-seguimiento"
        original = self.work / "Nexo"
        for repo in (top, clone, original):
            subprocess.run(["git", "init", "-q", repo], check=True)
            subprocess.run(["git", "-C", repo, "remote", "add", "origin",
                            "https://github.com/Hackerprod/Nexo.git"], check=True)
        ui = top / "UI"
        ui.mkdir()
        link = self.work / "alias"
        link.symlink_to(original)
        with patch.object(ui_paths, "ROOT", ui), patch.dict(os.environ):
            os.environ.pop("NEXO_REPO", None)
            self.assertEqual(ui_paths.tracking_path(), clone)
            for bad in (ui, top, original, link, self.work / "ausente"):
                os.environ["NEXO_REPO"] = str(bad)
                with self.assertRaisesRegex(SystemExit, "NEXO_REPO"):
                    ui_paths.tracking_path()
            subprocess.run(["git", "-C", clone, "remote", "set-url", "origin", str(original)], check=True)
            os.environ["NEXO_REPO"] = str(clone)
            with self.assertRaisesRegex(SystemExit, "NEXO_REPO"):
                ui_paths.tracking_path()

    def test_default_and_explicit(self):
        top = self.work / "checkout"
        ui = top / "paquete"
        ui.mkdir(parents=True)
        (self.work / "AetherUI/native").mkdir(parents=True)
        other = self.work / "otras fuentes"
        (other / "native").mkdir(parents=True)
        with patch.object(ui_paths, "ROOT", ui), patch.dict(os.environ):
            os.environ.pop("AETHER", None)
            self.assertEqual(ui_paths.repository_root(), ui)
            subprocess.run(["git", "init", "-q", top], check=True)
            self.assertEqual(ui_paths.aether_path(), self.work / "AetherUI")
            os.environ["AETHER"] = os.path.relpath(other)
            self.assertEqual(ui_paths.aether_path(), other)
            self.assertEqual(ui_paths.aether_path(self.work / "AetherUI"), self.work / "AetherUI")
            with self.assertRaisesRegex(SystemExit, "AETHER"):
                ui_paths.aether_path(self.work / "ausente")
            os.environ["AETHER"] = str(self.work / "ausente")
            with self.assertRaisesRegex(SystemExit, "AETHER"):
                ui_paths.aether_path()
            self.assertEqual(ui_paths.aether_path(other), other)


if __name__ == "__main__":
    unittest.main(verbosity=2)
