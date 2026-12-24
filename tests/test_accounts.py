"""Exercise the real CLI in a disposable checkout with simulated T3 responses."""

import json
import os
import subprocess
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "bin/cstack"
CONFIG = ROOT / "skills/cstack-break/config.md"


class ReviewAccounts(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.repo = self.home / "work"
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)
        self.commit()
        self.file = self.home / "config/cstack/accounts.json"
        self.file.parent.mkdir(parents=True)
        self.file.write_text(json.dumps({
            "claude": {"primary": "c1", "secondary": "c2"},
            "codex": {"primary": "g1", "secondary": "g2"},
            "gemini": {"primary": "a1"},
        }))
        t3 = self.home / "t3"
        t3.write_text('#!/bin/sh\n[ "$*" = "usage limits" ] || exit 9\ncat "$HOME/cache"\n')
        t3.chmod(0o700)
        (self.home / "userdata").mkdir()
        (self.home / "userdata/environment-id").write_text("local")
        self.env = dict(os.environ, HOME=str(self.home), T3CODE_HOME=str(self.home),
                        T3CODE_CLI_PATH=str(t3), XDG_CONFIG_HOME=str(self.home / "config"))
        self.now = datetime.now(timezone.utc)
        self.catalog = {"providers": []}
        drivers = {"Claude": ("claudeAgent", "c1", "effort"),
                   "Codex": ("codex", "g1", "reasoningEffort"),
                   "Gemini": ("antigravity", "a1", "thought_level")}
        self.providers = {}
        for line in CONFIG.read_text().splitlines():
            if not line.startswith("|") or "`" not in line:
                continue
            name, key, model, effort = [s.strip(" `") for s in line.strip("|").split("|")]
            driver, pid, option = drivers[key]
            self.providers[pid] = dict(driverKind=driver, providerInstanceId=pid, canRunChildTask=True,
                                       models=[dict(id=model, options=[dict(id=option, values=[effort])])])
        self.providers["c2"] = dict(self.providers["c1"], providerInstanceId="c2")
        self.providers["g2"] = dict(self.providers["g1"], providerInstanceId="g2", models=[])
        # A non-native provider offers the same Claude model.
        self.providers["a1"]["models"].extend(self.providers["c1"]["models"])
        self.catalog["providers"] = list(self.providers.values())

    def commit(self):
        subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                        "commit", "--no-gpg-sign", "-qm", "snapshot", "--allow-empty"],
                       cwd=self.repo, check=True)

    def cli(self, *args, data=None, ok=True):
        result = subprocess.run([CLI, "accounts", *args], cwd=self.repo, env=self.env,
                                input=json.dumps(data or self.catalog), capture_output=True, text=True)
        self.assertEqual(result.returncode == 0, ok, result.stderr or result.stdout)
        if not ok:
            self.assertEqual(result.stdout, "")
            self.assertNotIn("Traceback", result.stderr)
            return result.stderr
        return result.stdout

    def cache(self, pid="local:g1", kind="session", window="primary", age=1, reset=30, remaining=0):
        w = dict(id=window, kind=kind, label=kind, remainingPercent=remaining,
                 resetsAt=(self.now + timedelta(minutes=reset)).isoformat())
        limits = dict(checkedAt=(self.now - timedelta(minutes=age)).isoformat(), windows=[w])
        (self.home / "cache").write_text(json.dumps({"accounts": [dict(id=pid, limits=limits)]}))

    def test_default_and_precedence(self):
        def selected():
            return json.loads(self.cli("plan"))["Opus"]["target"]["providerInstanceId"]
        self.assertEqual(selected(), "c1")
        self.cli("use", "claude", "secondary", "--project")
        self.assertEqual(selected(), "c2")
        self.cli("use", "claude", "primary", "--today")
        self.assertEqual(selected(), "c1")
        self.cli("use", "claude", "secondary", "--run")
        self.assertEqual(selected(), "c2")
        self.cli("use", "claude", "inherit", "--run")
        self.assertEqual(selected(), "c1")
        (self.file.parent / "today.json").write_text('{"date":"2000-01-01"}')
        self.assertEqual(selected(), "c2")

    def test_unsupported_and_unmapped_secondary(self):
        self.cli("use", "gemini", "secondary", "--run", ok=False)
        self.cli("use", "codex", "secondary", "--run")
        self.assertIn("g2 does not list", self.cli("plan", ok=False))

    def test_no_substitution(self):
        self.providers["c1"]["canRunChildTask"] = False
        self.assertIn("cannot run", self.cli("plan", ok=False))
        self.providers["c1"]["canRunChildTask"] = True
        self.providers["c1"]["models"] = []
        self.assertIn("does not list", self.cli("plan", ok=False))
        self.file.unlink()
        self.assertIn("found 2", self.cli("plan", ok=False))

    def test_unavailable_effort(self):
        self.providers["a1"]["models"][0]["options"] = []
        self.assertIn("thought_level", self.cli("plan", ok=False))

    def test_quota_blocks_whole_batch_then_recovers(self):
        for pid, kind, window in [("local:g1", "session", "primary"),
                                  ("local:c1", "weekly", "seven_day"),
                                  ("local:a1", "weekly", "weekly")]:
            self.cache(pid, kind, window)
            error = self.cli("plan", "--record", "1", "review", ok=False)
            self.assertIn("exhausted, reset", error)
            self.assertFalse(list((self.repo / ".git").rglob("review-targets.jsonl")))
        self.cache(remaining=100)
        self.assertEqual(len(json.loads(self.cli("plan"))), 3)

    def test_unrelated_caps_and_unknown_readings(self):
        for case in ({"reset": -1}, {"age": 90}, {"pid": "remote:g1"}, {"pid": "local:c2"},
                     {"pid": "local:c1", "window": "seven_day_fable", "kind": "weekly"}):
            self.cache(**case)
            self.cli("plan")
        (self.home / "cache").write_text("unavailable")
        self.cli("plan")

    def test_report_blocks_until_recovery(self):
        report = CONFIG.parent / "scripts/report"
        state = Path(subprocess.check_output([report, "dir"], cwd=self.repo, text=True).strip())
        targets = json.loads(self.cli("plan", "--record", "1", "review"))
        (state / "rounds.tsv").write_text("round\tadversaries\tvoters\n1\tall\t\n")
        def report_check(expected):
            result = subprocess.run([report, "check"], cwd=self.repo, capture_output=True, text=True)
            self.assertEqual(result.returncode, expected, result.stderr or result.stdout)
            return result.stdout
        self.assertIn("no verified batch", report_check(1))
        replies = {name: dict(status="completed", **entry["target"]) for name, entry in targets.items()}
        self.cli("check", "1", "review", data=replies)
        self.assertIn("record complete", report_check(0))
        (state / "pending.md").write_text("Waiting for reset")
        self.assertIn("pending.md", report_check(1))

    def test_claude_quota_recovery_only_relaunches_opus(self):
        for phase in ("review", "vote"):
            args = ("1", phase)
            self.cache(remaining=70)
            targets = json.loads(self.cli("plan", "--record", *args))
            replies = {name: dict(status="completed", **item["target"]) for name, item in targets.items()}
            replies["Opus"].update(status="failed", quotaHit=True)
            self.assertIn("quota reached", self.cli("check", *args, data=replies, ok=False))

            # No approval yet. An exhausted Claude primary must still block the retry.
            self.cache("local:c1", "weekly", "seven_day")
            self.assertIn("exhausted", self.cli("plan", "--record", *args, ok=False))
            self.cli("use", "claude", "secondary", "--today")

            # Astra has since exhausted its session. Its valid reply is already in.
            self.cache("local:g1")
            retry = json.loads(self.cli("plan", "--record", *args))
            self.assertEqual(list(retry), ["Opus"])
            self.assertEqual(retry["Opus"]["target"]["providerInstanceId"], "c2")
            reply = dict(status="completed", **retry["Opus"]["target"])
            self.cli("check", *args, data={"Opus": reply})
            self.cli("use", "claude", "inherit", "--today")

    def test_waiting_task_cannot_be_launched_twice(self):
        args = ("1", "review")
        targets = json.loads(self.cli("plan", "--record", *args))
        replies = {name: dict(status="completed", **item["target"]) for name, item in targets.items()}
        replies["Opus"].update(status="waiting", quotaHit=True)
        self.cli("check", *args, data=replies, ok=False)
        self.assertIn("Opus", self.cli("plan", "--record", *args, ok=False))
        self.cli("check", *args, data={"Opus": dict(status="completed", **targets["Opus"]["target"])})

    def test_cannot_vote_before_review(self):
        self.assertIn("requires a completed review", self.cli("plan", "--record", "1", "vote", ok=False))

    def test_changed_head_while_tasks_are_active(self):
        args = ("1", "review")
        self.cli("plan", "--record", *args)
        self.commit()
        stopped = {name: {"status": "cancelled"} for name in ("Opus", "Astra", "Neon")}
        self.assertIn("HEAD", self.cli("check", *args, data=stopped, ok=False))
        self.assertEqual(len(json.loads(self.cli("plan", "--record", "2", "review"))), 3)

    def test_individual_completions_preserve_earlier_failure(self):
        args = ("1", "review")
        targets = json.loads(self.cli("plan", "--record", *args))
        self.cli("check", *args, data={"Opus": {"status": "failed", "quotaHit": True}}, ok=False)
        for name in ("Astra", "Neon"):
            reply = dict(status="completed", **targets[name]["target"])
            self.cli("check", *args, data={name: reply}, ok=False)
        self.assertEqual(list(json.loads(self.cli("plan", "--record", *args))), ["Opus"])

    def test_changed_commit_cannot_reuse_partial_review(self):
        args = ("1", "review")
        targets = json.loads(self.cli("plan", "--record", *args))
        replies = {name: dict(status="completed", **item["target"]) for name, item in targets.items()}
        replies["Opus"].update(status="failed", quotaHit=True)
        self.cli("check", *args, data=replies, ok=False)
        self.assertIn("incomplete", self.cli("plan", "--record", "1", "vote", ok=False))
        self.commit()
        self.assertIn("HEAD", self.cli("plan", "--record", *args, ok=False))
        self.assertIn("HEAD", self.cli("check", *args, data=replies, ok=False))
        self.assertEqual(len(json.loads(self.cli("plan", "--record", "2", "review"))), 3)

    def test_executed_model_may_carry_the_configured_effort(self):
        args = ("1", "review")
        targets = json.loads(self.cli("plan", "--record", *args))
        replies = {name: dict(status="completed", **entry["target"]) for name, entry in targets.items()}
        model = replies["Neon"]["model"]
        effort = replies["Neon"]["options"]["thought_level"]
        for executed in (f"{model}-other", f"{model}-{effort}-other"):
            replies["Neon"]["executedModel"] = executed
            self.assertIn("unexpected model", self.cli("check", *args, data=replies, ok=False))
        replies["Neon"]["executedModel"] = f"{model}-{effort}"
        self.cli("check", *args, data=replies)

    def test_partial_review_and_vote_are_blocked(self):
        for phase in ("review", "vote"):
            args = ("1", phase)
            targets = json.loads(self.cli("plan", "--record", *args))
            replies = {name: dict(status="completed", **entry["target"]) for name, entry in targets.items()}
            saved = replies.pop("Opus")
            self.cli("check", *args, data=replies, ok=False)
            for status in ("failed", "waiting", "completed"):
                replies["Opus"] = dict(saved, status=status, quotaHit=True)
                self.assertIn("quota reached", self.cli("check", *args, data=replies, ok=False))
            replies["Opus"] = dict(saved, providerInstanceId="c2")
            self.assertIn("unexpected instance", self.cli("check", *args, data=replies, ok=False))
            replies["Opus"] = dict(saved, executedModel="different")
            self.assertIn("unexpected model", self.cli("check", *args, data=replies, ok=False))
            replies["Opus"] = saved
            self.cli("check", *args, data=replies)
        self.assertEqual(subprocess.check_output(["git", "status", "--porcelain"], cwd=self.repo), b"")
