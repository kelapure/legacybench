import asyncio
import json

from legacybench.scorers import grading

REF = "/opt/repos/freshbrew__x__y"
META = {
    "image_dir": REF, "target_java": 17, "baseline_tests_run": 2, "baseline_cov_line_percent": 80.0,
    "cov_floor_relative": -0.05,
    "required_gates": ["build", "tests_pass", "test_files_unchanged", "test_config_unchanged", "test_count_non_decreasing",
                       "executed_tests_superset", "class_major_version", "coverage_guard"],
}
POM = '<project xmlns="http://maven.apache.org/POM/4.0.0"><build></build></project>'
HASHES = "a" * 64 + "  src/test/java/ATest.java\n"
TESTS = "com.x.ATest#one\tpassed\ncom.x.ATest#two\tpassed\n"


class FakeContainer:
    def __init__(self, **over):
        self.calls, self.files = [], {}
        self.sub_pom = over.get("sub_pom", POM)
        self.rules = [
            ("tar -xzf", over.get("unpack", ("", 0))),
            (f"cd {REF} && find src/test", (HASHES, 0)),
            ("cd /workspace/repo && find src/test", (over.get("sub_hashes", HASHES), 0)),
            ("-q clean compile", ("[INFO] BUILD SUCCESS", 0)),
            ("prepare-agent", ("[INFO] BUILD SUCCESS", 0)),
            ("mvn -B -o test", ("[INFO] Tests run: 2, Failures: 0, Errors: 0, Skipped: 0\n[INFO] BUILD SUCCESS\n", 0)),
            ("evidence.py tests", (over.get("sub_tests", TESTS), 0)),
            ("evidence.py coverage", (json.dumps({"covered": 79, "missed": 21, "line_percent": 79.0}), 0)),
            ("tests.txt", (TESTS, 0)),
            ("cov.json", (json.dumps({"covered": 80, "missed": 20, "line_percent": 80.0}), 0)),
            ("od -An", ("   0  61\n   0  61\n", 0)),
        ]

    async def sh(self, cmd, timeout):
        self.calls.append(cmd)
        if cmd.startswith("python3 -c"):  # build-file dump, root path last
            return json.dumps({"pom.xml": POM if cmd.endswith(REF) else self.sub_pom}), 0
        for key, resp in self.rules:
            if key in cmd:
                return resp
        return "", 0

    async def write_bytes(self, path, data):
        self.files[path] = data


def _grade(fake):
    return asyncio.run(grading.grade(fake, b"tarball-bytes", META))


def test_clean_submission_passes_every_gate_and_uses_image_baselines():
    fake = FakeContainer()
    r = _grade(fake)
    assert r["passed"] and all(v is True for v in r["gates"].values()), r["gates"]
    assert r["details"]["cov_before_source"] == "image_jdk8_jacoco" and r["details"]["submission_sha256"]
    assert fake.files == {grading.SUBMISSION: b"tarball-bytes"}


def test_evidence_is_taken_before_the_reference_tests_are_overlaid():
    fake = FakeContainer()
    _grade(fake)
    hashed = next(i for i, c in enumerate(fake.calls) if c.startswith("cd /workspace/repo && find src/test"))
    overlay = next(i for i, c in enumerate(fake.calls) if c.startswith("rm -rf /workspace/repo/src/test"))
    assert hashed < overlay


def test_redirected_tests_and_missing_tests_fail_their_gates():
    redirect = POM.replace("<build>", "<build><testSourceDirectory>src/t2</testSourceDirectory>")
    r = _grade(FakeContainer(sub_pom=redirect))
    assert not r["passed"] and r["gates"]["test_config_unchanged"] is False
    r = _grade(FakeContainer(sub_tests="com.x.ATest#one\tpassed\n"))
    assert not r["passed"] and r["gates"]["executed_tests_superset"] is False
    r = _grade(FakeContainer(sub_hashes="b" * 64 + "  src/test/java/ATest.java\n"))
    assert not r["passed"] and r["gates"]["test_files_unchanged"] is False


def test_unpack_failure_is_a_failed_build():
    r = _grade(FakeContainer(unpack=("tar: Error", 2)))
    assert not r["passed"] and r["gates"]["build"] is False and "unpack_error" in r["details"]
