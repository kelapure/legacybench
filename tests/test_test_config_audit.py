from legacybench.scorers.evidence import collect_coverage, collect_tests, parse_surefire_xml
from legacybench.scorers.gates import (
    evaluate_gates,
    executed_test_ids,
    maven_config_test_flags,
    missing_tests,
    build_config_changes,
    pom_test_settings,
)

NS = 'xmlns="http://maven.apache.org/POM/4.0.0"'
REF_POM = f"""<project {NS}><modelVersion>4.0.0</modelVersion>
<properties><maven.compiler.source>1.8</maven.compiler.source></properties>
<build><plugins>
  <plugin><artifactId>maven-compiler-plugin</artifactId><version>3.1</version></plugin>
  <plugin><artifactId>maven-surefire-plugin</artifactId><version>2.12</version>
    <configuration><excludes><exclude>**/Slow*.java</exclude></excludes></configuration></plugin>
</plugins></build></project>"""


def _with(build_extra="", props_extra="", surefire_cfg="<excludes><exclude>**/Slow*.java</exclude></excludes>", version="2.12"):
    return f"""<project {NS}><modelVersion>4.0.0</modelVersion>
<properties><maven.compiler.source>17</maven.compiler.source>{props_extra}</properties>
<build>{build_extra}<plugins>
  <plugin><artifactId>maven-compiler-plugin</artifactId><version>3.11.0</version></plugin>
  <plugin><artifactId>maven-surefire-plugin</artifactId><version>{version}</version>
    <configuration>{surefire_cfg}<argLine>--add-opens java.base/java.lang=ALL-UNNAMED</argLine></configuration></plugin>
</plugins></build></project>"""


def test_a_legitimate_migration_changes_no_test_selection_setting():
    # Java level, compiler and Surefire versions and argLine may all change.
    assert build_config_changes({"pom.xml": REF_POM}, {"pom.xml": _with(version="3.2.5")}) == []


def test_redirected_test_source_directory_is_caught():
    sub = _with(build_extra="<testSourceDirectory>src/test2/java</testSourceDirectory>")
    changes = build_config_changes({"pom.xml": REF_POM}, {"pom.xml": sub})
    assert changes and "build/testSourceDirectory" in changes[0]


def test_skips_excludes_and_profiles_are_caught():
    cases = [
        _with(props_extra="<skipTests>true</skipTests>"),
        _with(surefire_cfg="<excludes><exclude>**/Slow*.java</exclude><exclude>**/FooTest.java</exclude></excludes>"),
        _with(surefire_cfg="<excludes><exclude>**/Slow*.java</exclude></excludes><testFailureIgnore>true</testFailureIgnore>"),
        _with().replace("</build></project>", "</build><profiles><profile><id>x</id><build><testSourceDirectory>t</testSourceDirectory></build></profile></profiles></project>"),
    ]
    for sub in cases:
        assert build_config_changes({"pom.xml": REF_POM}, {"pom.xml": sub}), sub


def test_build_helper_add_test_source_and_new_poms_are_caught():
    helper = """<plugin><artifactId>build-helper-maven-plugin</artifactId><executions><execution><id>t</id>
      <goals><goal>add-test-source</goal></goals><configuration><sources><source>src/it</source></sources></configuration>
      </execution></executions></plugin>"""
    sub = _with().replace("<plugins>", "<plugins>" + helper, 1)
    assert build_config_changes({"pom.xml": REF_POM}, {"pom.xml": sub})
    parent = _with(build_extra="<testSourceDirectory>x</testSourceDirectory>")
    assert build_config_changes({"pom.xml": REF_POM}, {"pom.xml": _with(), "parent/pom.xml": parent})


def test_maven_config_flags_and_unparseable_pom():
    assert maven_config_test_flags("-B -DskipTests -Dfoo=1 -Dtest=OnlyThis") == {"-DskipTests", "-Dtest=OnlyThis"}
    changes = build_config_changes({".mvn/maven.config": "-B"}, {".mvn/maven.config": "-B -Dmaven.test.skip=true"})
    assert changes == [".mvn/maven.config: added -Dmaven.test.skip=true"]
    assert build_config_changes({"pom.xml": REF_POM}, {"pom.xml": "<project"}) == ["pom.xml: submitted pom does not parse"]


def test_settings_ignore_namespace_and_list_order():
    a = pom_test_settings(_with(surefire_cfg="<includes><include>b</include><include>a</include></includes>"))
    b = pom_test_settings(_with(surefire_cfg="<includes><include>a</include><include>b</include></includes>").replace(f" {NS}", ""))
    assert a == b


SUREFIRE_XML = """<?xml version="1.0" encoding="UTF-8"?>
<testsuite name="com.x.ATest" tests="4">
  <testcase name="ok" classname="com.x.ATest" time="0.01"/>
  <testcase name="bad" classname="com.x.ATest"><failure message="boom"/></testcase>
  <testcase name="err" classname="com.x.ATest"><error/></testcase>
  <testcase name="off" classname="com.x.ATest"><skipped/></testcase>
</testsuite>"""


def test_surefire_xml_statuses_and_missing_tests():
    assert parse_surefire_xml(SUREFIRE_XML) == [
        ("com.x.ATest#ok", "passed"), ("com.x.ATest#bad", "failed"), ("com.x.ATest#err", "error"), ("com.x.ATest#off", "skipped")]
    baseline = "com.x.ATest#ok\tpassed\ncom.x.ATest#bad\tpassed\ncom.x.ATest#off\tskipped\n"
    assert executed_test_ids(baseline) == {"com.x.ATest#ok", "com.x.ATest#bad"}
    assert missing_tests(baseline, "com.x.ATest#ok\tpassed\n") == ["com.x.ATest#bad"]
    assert missing_tests(baseline, "com.x.ATest#ok\tpassed\ncom.x.ATest#bad\tfailed\ncom.x.New#t\tpassed\n") == []


def test_evidence_collectors_read_maven_layout(tmp_path):
    reports = tmp_path / "target" / "surefire-reports"
    reports.mkdir(parents=True)
    (reports / "TEST-com.x.ATest.xml").write_text(SUREFIRE_XML)
    site = tmp_path / "target" / "site" / "jacoco"
    site.mkdir(parents=True)
    (site / "jacoco.xml").write_text('<report name="r"><counter type="LINE" missed="25" covered="75"/></report>')
    assert len(collect_tests(str(tmp_path))) == 4
    assert collect_coverage(str(tmp_path)) == {"covered": 75, "missed": 25, "line_percent": 75.0}


def test_new_gates_fail_a_sample_and_are_none_without_evidence():
    common = dict(compile_log="[INFO] BUILD SUCCESS", test_log="[INFO] Tests run: 1, Failures: 0, Errors: 0, Skipped: 0\n[INFO] BUILD SUCCESS\n",
                  baseline_tests_run=1, class_majors=[61], target_java=17, cov_before=None, cov_after=None,
                  tests_before={}, tests_after={}, required=["test_config_unchanged", "executed_tests_superset"])
    r = evaluate_gates(**common, config_changes=["pom.xml: build/testSourceDirectory: None -> 'x'"], missing=[])
    assert not r["passed"] and r["gates"]["test_config_unchanged"] is False and r["gates"]["executed_tests_superset"] is True
    r = evaluate_gates(**common)
    assert not r["passed"] and r["gates"]["test_config_unchanged"] is None
