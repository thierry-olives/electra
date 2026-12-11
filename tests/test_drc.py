from qet_parser.model import Device, Diagram, Project, Terminal

from electra_backend.drc import run_drc


def _project_with_devices(*devices):
    diagram = Diagram(id="d1", title="t")
    diagram.devices = list(devices)
    return Project(title="t", diagrams=[diagram])


def test_duplicate_designation_is_an_error():
    a = Device(id="a", diagram_id="d1", qet_type="x", informations={"label": "K1"})
    b = Device(id="b", diagram_id="d1", qet_type="x", informations={"label": "K1"})
    project = _project_with_devices(a, b)

    findings = run_drc(project)
    dup = [f for f in findings if f.rule_id == "naming.duplicate_designation"]
    assert len(dup) == 1
    assert dup[0].severity == "error"
    assert set(dup[0].entities) == {"a", "b"}


def test_no_duplicate_when_designations_differ():
    a = Device(id="a", diagram_id="d1", qet_type="x", informations={"label": "K1"})
    b = Device(id="b", diagram_id="d1", qet_type="x", informations={"label": "K2"})
    findings = run_drc(_project_with_devices(a, b))
    assert not [f for f in findings if f.rule_id == "naming.duplicate_designation"]


def test_unconnected_terminal_on_validated_device_is_a_warning():
    a = Device(id="a", diagram_id="d1", qet_type="x", status="validated")
    a.terminals = [Terminal(id="0", device_id="a")]
    findings = run_drc(_project_with_devices(a))
    matches = [f for f in findings if f.rule_id == "connectivity.unconnected_terminal_validated"]
    assert len(matches) == 1
    assert matches[0].severity == "warning"


def test_draft_device_with_unconnected_terminal_is_not_flagged():
    a = Device(id="a", diagram_id="d1", qet_type="x", status="draft")
    a.terminals = [Terminal(id="0", device_id="a")]
    findings = run_drc(_project_with_devices(a))
    assert not [f for f in findings if f.rule_id == "connectivity.unconnected_terminal_validated"]


def test_validated_without_part_is_a_warning():
    a = Device(id="a", diagram_id="d1", qet_type="x", status="validated", part_id=None)
    findings = run_drc(_project_with_devices(a))
    assert any(f.rule_id == "documentation.validated_without_part" for f in findings)


def test_scope_restricts_findings_to_one_device():
    a = Device(id="a", diagram_id="d1", qet_type="x", informations={"label": "K1"})
    b = Device(id="b", diagram_id="d1", qet_type="x", informations={"label": "K1"})
    c = Device(id="c", diagram_id="d1", qet_type="x", status="validated", part_id=None)
    project = _project_with_devices(a, b, c)

    findings = run_drc(project, scope={"device_id": "c"})
    assert all("c" in f.entities for f in findings)
    assert any(f.rule_id == "documentation.validated_without_part" for f in findings)
