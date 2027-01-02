"""Syntax checks for the files that only a real install would load.
Run: python3 -m unittest discover tests"""

import json
import os
import pwd
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

STICK = Path(__file__).resolve().parents[1] / "stick"
ROOT = STICK / "root"

try:
    import yaml
except ImportError:
    yaml = None


class FileTests(unittest.TestCase):
    def test_nightly_does_not_need_the_github_api(self):
        script = (ROOT / "usr/local/sbin/arcaneos-firstboot").read_text()
        step = script[script.index("t3code() {"):].split("\n}\n", 1)[0] + "\n}\n"
        mocks = 'set -euo pipefail\ncurl() { printf "%s" "$answer"; [[ -n $answer ]]; }\nas_user() { [[ $1 != *install.sh* ]] || echo "${1#*| }"; }\n'
        new = "0.1.19-nightly.20270101.7124"
        for channel, answer, version in (("nightly", json.dumps({"latest": "0.1.18", "nightly": new}), new), ("nightly", "", ""),
                                         ("nightly", "<html>", ""), ("nightly", '{"nightly":"1;reboot"}', ""),
                                         ("nightly", "{}", ""), ("stable", json.dumps({"nightly": new}), "")):
            with self.subTest(channel=channel, answer=answer):
                out = subprocess.run(["bash", "-c", mocks + step + "t3code"], check=True, text=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                     env={"PATH": os.environ["PATH"], "T3CODE_CHANNEL": channel, "answer": answer}).stdout
                self.assertEqual(out, f"T3CODE_CHANNEL={channel} T3CODE_VERSION={version} sh\n")

    @unittest.skipUnless(sys.platform == "linux", "reads /proc")
    def test_the_work_folder_of_a_killed_build_goes(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name, age in (("go-build1", 2), ("go-build2", 2), ("go-build3", 0), ("go-buildx", 2), ("other", 2)):
                Path(tmp, name, "b001").mkdir(parents=True)
                os.utime(Path(tmp, name), (time.time() - age * 3600,) * 2)
            used = subprocess.Popen(["sleep", "30"], cwd=Path(tmp, "go-build2/b001"))
            try:
                subprocess.run([ROOT / "usr/local/lib/arcaneos/trim-go-cache"], check=True,
                               env={"PATH": os.environ["PATH"], "HOME": tmp, "TMPDIR": tmp})
            finally:
                used.kill()
                used.wait()
            self.assertEqual({p.name for p in Path(tmp).iterdir()}, {"go-build2", "go-build3", "go-buildx", "other"})

    def test_one_core_stays_free(self):
        script = (ROOT / "usr/local/lib/systemd/system-generators/arcaneos-cores").read_text()
        for online, possible, cores in ((8, "0-11", "1-11"), (4, "0-3", "1-3"), (2, "0-127", None)):
            with self.subTest(online=online), tempfile.TemporaryDirectory() as tmp:
                Path(tmp, "possible").write_text(possible + "\n")
                mock = f"getconf() {{ echo {online}; }}\n"
                subprocess.run(["sh", "-c", mock + script.replace("/sys/devices/system/cpu/", tmp + "/"), "sh", tmp + "/out"], check=True)
                made = {str(p.relative_to(tmp + "/out")): p.read_text() for p in Path(tmp, "out").rglob("*.conf")}
                name = "50-arcaneos-cores.conf"
                self.assertEqual(made, {} if cores is None else {
                    f"{slice}.slice.d/{name}": f"[Slice]\nAllowedCPUs={cores}\n" for slice in ("user", "docker")})

    def test_json_and_xml_parse(self):
        json.loads((ROOT / "etc/claude-code/managed-settings.json").read_text())
        json.loads((ROOT / "etc/docker/daemon.json").read_text())
        ET.parse(ROOT / "etc/xdg/arcaneos/openbox-menu.xml")

    def trim_go_cache(self, hours, *limit, running="", volume=""):
        """What is left of a cache with these entries of 1000 bytes, and their age in hours."""
        with tempfile.TemporaryDirectory() as tmp:
            cache, mocks = Path(tmp, ".cache/go-build"), Path(tmp, "mocks")
            mocks.mkdir()
            for name, script in (("ps", f"printf '{running}'"), ("mountpoint", f"test -n '{volume}'"), ("df", f"echo {volume or '1000000 0'}")):
                (mocks / name).write_text(f"#!/bin/sh\n{script}\n")
                (mocks / name).chmod(0o755)
            for name, age in hours.items():
                entry = cache / name
                entry.parent.mkdir(parents=True, exist_ok=True)
                if name.endswith("-run"):  # a program from `go run`: a folder with one file, and only the folder has the time
                    entry.mkdir()
                    (entry / "sqlc").write_bytes(b"x" * 1000)
                    os.utime(entry / "sqlc", (time.time() - 50 * 3600,) * 2)
                else:
                    entry.write_bytes(b"x" * 1000)
                os.utime(entry, (time.time() - age * 3600,) * 2)
            others = {"trim.txt", "fuzz/example.org/x/FuzzX/0a"}  # also Go's own files
            for name in others:
                (cache / name).parent.mkdir(parents=True, exist_ok=True)
                (cache / name).write_text("0")
                os.utime(cache / name, (0, 0))
            subprocess.run([ROOT / "usr/local/lib/arcaneos/trim-go-cache", *map(str, limit)], check=True,
                           env={"PATH": f"{mocks}:{os.environ['PATH']}", "HOME": tmp, "TMPDIR": tmp})
            left = {str(f.relative_to(cache)) for f in cache.rglob("*") if f.is_file()}
            self.assertLessEqual(others, left)
            self.assertEqual([], [f for f in cache.glob("??/*") if f.is_dir() and not any(f.iterdir())])
            return sorted(name.replace("/sqlc", "") for name in left - others)

    @unittest.skipUnless(sys.platform == "linux", "needs GNU find")
    def test_the_go_cache_loses_what_was_not_used_for_the_longest_time(self):
        hours = {"00/old": 30, "00/older": 40, "0f/b-run": 5, "0f/c": 1, "0f/d": 0}
        for limit, left in ((5000, sorted(hours)), (3000, ["0f/b-run", "0f/c", "0f/d"]), (2000, ["0f/c", "0f/d"]), (0, [])):
            with self.subTest(limit=limit):
                self.assertEqual(self.trim_go_cache(hours, limit), left)

    @unittest.skipUnless(sys.platform == "linux", "needs GNU find")
    def test_a_running_build_keeps_what_it_can_need(self):
        hours = {"00/a": 2, "00/b": 1.4, "00/c": 1.1, "00/d-run": 0.9, "00/e": 0}
        for running, left in (("10 bash", []), ("10 go", ["00/d-run", "00/e"]), ("10 go\\n900 golangci-lint", ["00/c", "00/d-run", "00/e"]),
                              ("999999 go", ["00/b", "00/c", "00/d-run", "00/e"])):
            with self.subTest(running=running):
                self.assertEqual(self.trim_go_cache(hours, 0, running=running), left)

    @unittest.skipUnless(sys.platform == "linux", "needs GNU find")
    def test_the_go_cache_fills_three_quarters_of_its_own_volume(self):
        hours = {"00/a": 1, "00/b": 2, "00/c": 3, "00/d": 4}
        # 4000 bytes take 1000 on this volume.
        for volume, left in (("1400 1000", ["00/a", "00/b", "00/c", "00/d"]), ("1100 1000", ["00/a", "00/b", "00/c"]), ("1000 1000", ["00/a", "00/b", "00/c"]),
                             ("900 1000", ["00/a", "00/b"])):
            with self.subTest(volume=volume):
                self.assertEqual(self.trim_go_cache(hours, volume=volume), left)

    @unittest.skipUnless(yaml, "needs PyYAML")
    def test_yaml_parses_and_every_placeholder_is_filled_in(self):
        text = (STICK / "autoinstall.yaml").read_text()
        filled = set(re.findall(r'"(@[A-Z_]+@)"', (STICK / "build.sh").read_text()))
        filled |= set(re.findall(r"@[A-Z_]+@", (STICK / "early.sh").read_text()))
        self.assertLessEqual(set(re.findall(r"@[A-Z_]+@", text)), filled)
        config = yaml.safe_load(re.sub(r"@[A-Z_]+@", "x", text))
        self.assertEqual(config["version"], 1)
        yaml.safe_load((ROOT / "etc/cloud/cloud.cfg.d/99-arcaneos.cfg").read_text())

    @unittest.skipUnless(shutil.which("systemd-analyze"), "needs systemd")
    def test_systemd_accepts_the_units(self):
        for scope in ("system", "user"):
            with self.subTest(scope=scope), tempfile.TemporaryDirectory() as tmp:
                # /bin/true stands in for programs that only a box has.
                for unit in (ROOT / "etc/systemd" / scope).glob("*.*"):
                    if unit.is_file():
                        Path(tmp, unit.name).write_text(re.sub(
                            r"^(Exec\w+=-?)/usr/(local/s?bin|local/lib/arcaneos|s?bin)/\S+", r"\1/bin/true", unit.read_text(), flags=re.M))
                units = sorted(map(str, Path(tmp).iterdir()))
                result = subprocess.run(["systemd-analyze", f"--{scope}", "verify", "--man=no", *units],
                                        capture_output=True, text=True)
                ours = [line for line in result.stderr.splitlines() if tmp in line or
                        any(line.startswith(Path(u).name + ":") for u in units)]
                self.assertEqual(ours, [])

    @unittest.skipUnless(sys.platform == "linux", "needs GNU sed")
    def test_git_keeps_an_ai_out_of_commits_but_not_people(self):
        script = ROOT / "usr/local/lib/arcaneos/git-author"
        keep = ["fix: a thing", "", "Generated by the build. Claude is in the text.", "Co-authored-by: Claude Dupont <claude@dupont.example>",
                "Co-authored-by: Ann <ann@openai.com>"]
        ai = ["Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>", "co-authored-by: Codex <noreply@openai.com>", "Co-authored-by: Claude",
              "Co-authored-by: Claude Code <1+claude[bot]@users.noreply.github.com>", "Claude-Session: https://claude.ai/code/x",
              "🤖 Generated with [Claude Code](https://claude.com/claude-code)", "Generated with [Codex](https://openai.com/codex/)."]
        with tempfile.TemporaryDirectory() as tmp:
            message = Path(tmp, "message")
            message.write_text("\n".join(keep + ai) + "\n")
            subprocess.run([script, "message", message], check=True)
            self.assertEqual(message.read_text().splitlines(), keep)

            env = {"PATH": os.environ["PATH"], "HOME": tmp, "GIT_CONFIG_NOSYSTEM": "1", "GIT_COMMITTER_NAME": "Ann", "GIT_COMMITTER_EMAIL": "a@b.c"}
            def git(*args):
                return subprocess.run(["git", "-C", tmp, *args], env=env, check=True, capture_output=True, text=True).stdout.strip()
            git("init", "-q")
            tree = git("hash-object", "-t", "tree", "-w", "/dev/null")
            for author, text, good in (("Ann <a@b.c>", "\n".join(keep), True), ("Codex <noreply@openai.com>", "feat: x", False),
                                       ("Ann <a@b.c>", f"feat: x\n\n{ai[0]}", False)):
                name, mail = author[:-1].split(" <")
                env.update(GIT_AUTHOR_NAME=name, GIT_AUTHOR_EMAIL=mail)
                commit = git("commit-tree", tree, "-m", text)
                for refs, passes in ((f"refs/heads/a {commit} refs/heads/a {'0' * 40}\n", good), (f"(delete) {'0' * 40} refs/heads/a {commit}\n", True)):
                    with self.subTest(author=author, refs=refs):
                        push = subprocess.run([script, "push", "origin", "url"], cwd=tmp, env=env, input=refs, capture_output=True, text=True)
                        self.assertEqual(push.returncode == 0, passes, push.stderr)
                        self.assertEqual(commit[:7] in push.stderr, not passes)

    def test_only_a_vm_turns_off_with_the_power_key(self):
        """A host stops a VM with this key (#96). On a PC, a short press must do nothing."""
        name, folder = "arcaneos-vm-power-key.service", "/run/systemd/logind.conf.d"
        unit = (ROOT / "etc/systemd/system" / name).read_text()
        self.assertRegex(unit, r"(?m)^ConditionVirtualization=vm$")
        self.assertRegex(unit, r"(?m)^Before=systemd-logind\.service$")
        self.assertRegex((STICK / "late.sh").read_text(), rf"systemctl enable (?:[^\n]*\\\n)*[^\n]*{re.escape(name)}")
        [script] = re.findall(r"^ExecStart=/bin/sh -c '(.*)'$", unit, flags=re.M)
        self.assertIn(folder, script)
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["sh", "-c", script.replace(folder, f"{tmp}/run")], check=True)
            [vm] = Path(tmp, "run").iterdir()
            self.assertEqual(vm.read_text(), "[Login]\nHandlePowerKey=poweroff\n")
        [base] = (ROOT / "etc/systemd/logind.conf.d").iterdir()
        [condition] = re.findall(r"^ExecCondition=/bin/sh -c '(.*)'$", unit, flags=re.M)
        for more, runs in (("", True), ("HandlePowerKey=reboot\n", False), (" HandlePowerKey\t= reboot\n", False),
                           ("#HandlePowerKey=reboot\n", True)):
            shell = condition.replace("systemd-analyze cat-config systemd/logind.conf", "cat")
            done = subprocess.run(["sh", "-c", shell], input=base.read_text() + more, text=True)
            self.assertEqual(done.returncode == 0, runs, more)  # a changed value stays
        self.assertLess(base.name, vm.name)  # logind sorts by name, in /etc and /run together. The last one wins.

    def test_the_login_screen_leaves_the_file_of_ubuntu_alone(self):
        """/etc/issue is a config file of base-files. When we change it, its next version stops apt with a question."""
        ours = [path for path in [STICK / "late.sh", *ROOT.rglob("*")] if path.is_file() and
                re.search(r"[>|] */etc/issue(?!\.d/)|sed -i.* /etc/issue(?!\.d/)", path.read_text(errors="ignore"))]
        self.assertEqual(ours, [])

    def test_the_screen_services_run_only_in_the_account_of_arcaneos(self):
        me = pwd.getpwuid(os.getuid()).pw_name
        other = next(user.pw_name for user in pwd.getpwall() if user.pw_name != me)
        for unit in ("display", "wm", "panel", "spaced"):
            text = (ROOT / f"etc/systemd/user/arcaneos-{unit}.service").read_text()
            [script] = re.findall(r"^ExecCondition=/bin/sh -c '(.*)'$", text, re.M)
            for owner, runs in ((f"ARCANEOS_USER={me}\n", True), (f"ARCANEOS_USER={other}\n", False),
                                ("ARCANEOS_USER=no-such-user\n", True), (None, True)):  # a renamed account, an old server
                with self.subTest(unit=unit, owner=owner), tempfile.TemporaryDirectory() as tmp:
                    if owner:
                        Path(tmp, "settings").write_text(owner)
                    command = script.replace("$$", "$").replace("%u", me).replace("/etc/arcaneos", tmp)
                    done = subprocess.run(["sh", "-c", command], capture_output=True)
                    self.assertEqual(done.returncode == 0, runs)

    def test_programs_are_executable_in_git(self):
        """late.sh sets the modes at the install, but an update takes them from Git (UPDATING.md)."""
        for folder in ("usr/local/bin", "usr/local/sbin", "etc/update-motd.d"):
            for path in (ROOT / folder).iterdir():
                self.assertTrue(path.stat().st_mode & 0o100, path)

    @unittest.skipUnless(shutil.which("systemd-tmpfiles"), "needs systemd")
    def test_the_folder_of_the_screens_goes_only_at_a_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp, "tmp/arcaneos-spaces")
            Path(folder, "by-key").mkdir(parents=True)
            for boot, stays in (([], True), (["--boot"], False)):
                subprocess.run(["systemd-tmpfiles", f"--root={tmp}", "--create", "--remove", *boot,
                                ROOT / "etc/tmpfiles.d/arcaneos-spaces.conf"], check=True)
                self.assertEqual(folder.exists(), stays)

    @unittest.skipUnless(shutil.which("systemd-tmpfiles"), "needs systemd")
    def test_ssh_from_ghostty_and_kitty_finds_the_terminal(self):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["systemd-tmpfiles", f"--root={tmp}", "--create", ROOT / "etc/tmpfiles.d/arcaneos-terminals.conf"], check=True)
            links = {path.name: str(path.readlink()) for path in Path(tmp, "usr/share/terminfo/x").iterdir()}
        self.assertEqual(links, {"xterm-ghostty": "/usr/share/terminfo/g/ghostty", "xterm-kitty": "/usr/share/terminfo/k/kitty"})

    @unittest.skipUnless(shutil.which("tmux"), "needs tmux")
    def test_a_job_in_tmux_does_not_get_the_agent_that_started_the_server(self):
        with tempfile.TemporaryDirectory() as tmp:
            person = {"PATH": os.environ["PATH"], "HOME": tmp, "TMUX_TMPDIR": tmp, "SHELL": "/bin/sh"}
            agent = dict.fromkeys(("ARCANEOS_AGENT", "ARCANEOS_SCREEN", "ARCANEOS_DISPLAY",
                                   "CLAUDE_CODE_SESSION_ID", "CODEX_THREAD_ID"), "/dev/null")
            agent["BASH_ENV"] = "/usr/local/lib/arcaneos/agent-shell.sh"
            tmux = ["tmux", "-f", str(ROOT / "etc/tmux.conf")]
            # The last one has a server of its own, and a BASH_ENV that is not from arcaneos.
            try:
                for name, server, env, kept in (("agent", "shared", person | agent, {"ARCANEOS_SCREEN"}),
                                                ("person", "shared", person, set()),
                                                ("own", "own", person | {"BASH_ENV": "/dev/null"}, {"BASH_ENV"})):
                    call = [*tmux, "-L", server]
                    subprocess.run([*call, "new-session", "-d", "-s", name, f"env >'{tmp}/{name}'; tmux wait-for -S {name}; sleep 60"],
                                   env=env, check=True, timeout=10)
                    subprocess.run([*call, "wait-for", name], env=person, check=True, timeout=10)
                    found = {line.split("=", 1)[0] for line in Path(tmp, name).read_text().splitlines()}
                    self.assertIn("HOME", found)
                    self.assertEqual(found & set(agent), kept)
            finally:
                for server in ("shared", "own"):
                    subprocess.run([*tmux, "-L", server, "kill-server"], env=person, capture_output=True)

    def test_background_job_command_keeps_shell_variables(self):
        # Without the option, systemd empties ${VAR} before the shell of the job sees it.
        commands = re.findall(r"`(systemd-run [^`]*)`", (ROOT / "etc/arcaneos/AGENTS.md").read_text())
        self.assertTrue(commands)
        for command in commands:
            self.assertIn("--expand-environment=no", command.split())

    @unittest.skipUnless(shutil.which("apt-get"), "needs apt")
    def test_apt_get_waits_for_another_agent_to_finish_installing(self):
        import fcntl
        import os
        import select
        import time

        with tempfile.TemporaryDirectory() as tmp:
            # A private package database with one installed package. Nothing to download or install.
            for folder in ("var/lib/dpkg/updates", "var/lib/apt/lists/partial", "var/cache/apt/archives/partial"):
                Path(tmp, folder).mkdir(parents=True)
            dpkg = Path(tmp, "var/lib/dpkg")
            (dpkg / "status").write_text("Package: arcaneos-test\nStatus: install ok installed\n"
                                         "Architecture: all\nVersion: 1\n\n")
            conf = Path(tmp, "apt.conf")
            conf.write_text(f'Dir "{tmp}";\nDir::Etc::parts "{ROOT}/etc/apt/apt.conf.d";\n'
                            f'Dir::State::status "{dpkg}/status";\nDir::Bin::dpkg "/bin/false";\n')
            with (dpkg / "lock-frontend").open("w") as lock:
                fcntl.lockf(lock, fcntl.LOCK_EX)
                proc = subprocess.Popen(
                    ["apt-get", "install", "-y", "arcaneos-test"], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                    env={"PATH": "/usr/bin:/bin", "LC_ALL": "C", "APT_CONFIG": str(conf)})
                self.addCleanup(proc.communicate)
                self.addCleanup(proc.kill)
                # apt-get prints the lock path on stdout while waiting, without a newline.
                deadline = time.monotonic() + 5
                progress = b""
                while os.fsencode(lock.name) not in progress:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0 or not select.select([proc.stdout], [], [], remaining)[0]:
                        self.fail("apt-get did not report waiting for the lock within 5 seconds")
                    chunk = proc.stdout.read1(4096)
                    self.assertTrue(chunk, "apt-get exited without reporting a lock wait")
                    progress += chunk
                self.assertIn(b"Waiting for cache lock:", progress)
            _, error = proc.communicate(timeout=10)
            self.assertEqual(proc.returncode, 0, error)

    def test_every_link_to_this_repo_is_the_right_one(self):
        """With a wrong address, `arcaneos` and the doctor never see a new release."""
        repo, owners = STICK.parent, {}
        for path in repo.rglob("*"):
            name = path.relative_to(repo)
            if name != Path("bin/sync-upstream") and path.is_file() and not {".git", ".cache", "__pycache__"} & set(name.parts):
                found = re.findall(r"github(?:usercontent)?\.com[/:](?:repos/)?([\w-]+/(?:t3os|arcaneos))\b", path.read_text(errors="ignore"))
                if found:
                    owners[str(name)] = set(found)
        self.assertEqual({name: who for name, who in owners.items() if who != {"kmendell/arcaneos"}}, {})
        for name in ("README.md", "bin/arcaneos-doctor", "stick/root/usr/local/bin/arcaneos"):
            self.assertIn(name, owners)

    def test_every_release_says_what_an_installed_box_needs(self):
        """An agent updates a box from these notes (UPDATING.md)."""
        text = (STICK.parent / "CHANGELOG.md").read_text()
        releases = re.split(r"^## (?=v\d)", text, flags=re.M)[1:]
        self.assertTrue(releases)
        for release in releases:
            version = release.split()[0]
            part = re.search(r"^### On a box you already have\n+(.*?)(?=^#|\Z)", release, flags=re.M | re.S)
            self.assertTrue(part, version)
            if part[1].strip() == "Nothing.":
                continue
            items = re.split(r"^\*\*(?=[a-z0-9-]+: )", part[1], flags=re.M)
            self.assertEqual(items[0].strip(), "", version)
            for item in items[1:]:
                for field in ("Why", "Do", "Restarts", "Check"):
                    self.assertRegex(item, rf"(?m)^- {field}: \S", f"{version} {item.splitlines()[0]}")


if __name__ == "__main__":
    unittest.main()
