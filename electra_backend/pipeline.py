"""CommandPipeline -- the S3/S4 validation pipeline from the Electra
domain model spec, on top of qet_parser.Project + Store.

    Command created -> schema/type validation -> referential integrity +
    structural invariants (via qet_parser's own mutation methods, run on
    a scratch copy) -> DRC evaluation -> commit policy -> Revision.

Every tool call returns the standard shape (S4.1):
    {ok, data, warnings, errors, command_id, revision_id?, status}

Commit policy:
* a tool flagged major in catalog.py is always held (pending_approval);
* a bulk tool (handlers.BULK_TOOLS) is held when it touches more than
  catalog.BULK_THRESHOLD entities;
* DRC *errors introduced by the change* hold it too (override with
  override_justification). Errors that already existed before the
  change are reported under data-independent `preexisting_errors`
  counts but do not block -- otherwise one legacy problem in an
  imported QET project would freeze every unrelated edit.
"""

from __future__ import annotations

import copy
import re
from typing import Optional

from qet_parser.model import Project, QetParseError

from . import errors as E
from .catalog import BULK_THRESHOLD, TOOLS
from .drc import finding_key, run_drc
from .handlers import BULK_TOOLS, MUTATION_HANDLERS, QUERY_HANDLERS
from .errors import ApiError
from .store import Store

DEFAULT_ACTOR = {"kind": "agent", "session_id": None, "on_behalf_of_user": None}


class CommandPipeline:
    def __init__(self, store: Store):
        self.store = store

    # ---- public entry points -------------------------------------------

    def execute(
        self,
        project_id: str,
        tool_name: str,
        params: dict,
        actor: Optional[dict] = None,
        intent_text: str = "",
        based_on_revision: Optional[str] = None,
        dry_run: bool = False,
        override_justification: Optional[str] = None,
    ) -> dict:
        if tool_name not in TOOLS:
            return _result(ok=False, errors=[{"code": E.VALIDATION_ERROR, "message": f"unknown tool: {tool_name}"}])

        tool = TOOLS[tool_name]
        kind, param_spec, is_major = tool.kind, tool.params, tool.major

        type_error = _validate_envelope(actor, intent_text, based_on_revision, override_justification) \
            or _validate_params(params, param_spec)
        if type_error:
            return _result(ok=False, errors=[{"code": E.VALIDATION_ERROR, "message": type_error}])

        if kind == "query":
            return self._run_query(project_id, tool_name, params)
        intent_text = intent_text or ""

        return self._run_mutation(
            project_id,
            tool_name,
            params,
            actor or DEFAULT_ACTOR,
            intent_text,
            based_on_revision,
            dry_run,
            override_justification,
            is_major,
        )

    def run_drc_tool(self, project_id: str, scope: Optional[dict] = None) -> dict:
        if scope is not None and (not isinstance(scope, dict)
                                  or not isinstance(scope.get("entity_ids") or [], list)
                                  or not all(isinstance(scope.get(k), (str, type(None)))
                                             for k in ("device_id", "diagram_id", "revision_id"))):
            return _result(ok=False, errors=[{"code": E.VALIDATION_ERROR, "message": "scope must be an object "
                                              "{device_id?, diagram_id?, revision_id?: string, entity_ids?: array}"}])
        try:
            revision_id = (scope or {}).get("revision_id")
            project = self.store.load_project(project_id, revision_id=revision_id)
        except ApiError as exc:
            return _result(ok=False, errors=[exc.to_dict()])
        findings = run_drc(project, scope)
        return _result(ok=True, data={"findings": [f.to_dict() for f in findings]})

    def commit_change(self, project_id: str, command_id: str) -> dict:
        try:
            command = self.store.get_command(command_id)
        except ApiError as exc:
            return _result(ok=False, errors=[exc.to_dict()])

        if command["project_id"] != project_id:
            return _result(ok=False, errors=[{"code": E.NOT_FOUND, "message": "command belongs to a different project"}])
        if command["status"] not in ("proposed", "pending_approval"):
            return _result(
                ok=False,
                errors=[{"code": E.VALIDATION_ERROR, "message": f"command is '{command['status']}', not committable"}],
            )

        pending = self.store.get_pending_revision_for_command(command_id)
        if pending is None:
            return _result(ok=False, errors=[{"code": E.NOT_FOUND, "message": "no pending revision for this command"}])

        current_head = self.store.get_head_revision_id(project_id)
        if pending["parent_revision_id"] != current_head:
            self.store.mark_revision_rejected(pending["id"])
            self.store.update_command_status(command_id, "rejected")
            return _result(
                ok=False,
                errors=[{
                    "code": E.CONCURRENT_MODIFICATION,
                    "message": (
                        f"project has moved on to {current_head} since this change was proposed "
                        f"against {pending['parent_revision_id']}; re-propose the command"
                    ),
                }],
            )

        try:
            self.store.mark_revision_committed(pending["id"], project_id)
        except ApiError as exc:  # lost a race with another commit (checked again under the store lock)
            if exc.code == E.CONCURRENT_MODIFICATION:
                self.store.mark_revision_rejected(pending["id"])
                self.store.update_command_status(command_id, "rejected")
            return _result(ok=False, errors=[exc.to_dict()], command_id=command_id)
        self.store.update_command_status(command_id, "committed")
        return _result(ok=True, data={"committed": True}, command_id=command_id, revision_id=pending["id"])

    def reject_change(self, project_id: str, command_id: str) -> dict:
        """Agent 6: a person declines a proposal (pending_approval or
        dry_run). The command and its pending revision are kept, marked
        rejected -- a declined AI proposal stays in the audit trail."""
        try:
            command = self.store.get_command(command_id)
        except ApiError as exc:
            return _result(ok=False, errors=[exc.to_dict()])
        if command["project_id"] != project_id:
            return _result(ok=False, errors=[{"code": E.NOT_FOUND, "message": "command belongs to a different project"}])
        if command["status"] not in ("proposed", "pending_approval"):
            return _result(ok=False, errors=[{"code": E.VALIDATION_ERROR,
                                              "message": f"command is '{command['status']}', not rejectable"}])
        pending = self.store.get_pending_revision_for_command(command_id)
        if pending is not None:
            self.store.mark_revision_rejected(pending["id"])
        self.store.update_command_status(command_id, "rejected")
        return _result(ok=True, data={"rejected": True}, command_id=command_id, status="rejected")

    def rollback_change(self, project_id: str, revision_id: str) -> dict:
        try:
            target = self.store.get_revision(revision_id)
        except ApiError as exc:
            return _result(ok=False, errors=[exc.to_dict()])
        if target["project_id"] != project_id or target["status"] != "committed":
            return _result(ok=False, errors=[{"code": E.NOT_FOUND, "message": "no such committed revision on this project"}])

        from qet_parser.parser import parse_string

        restored_project = parse_string(target["snapshot_qet"])
        findings = run_drc(restored_project, scope=None)
        errors = [f.to_dict() for f in findings if f.severity == "error"]
        warnings = [f.to_dict() for f in findings if f.severity != "error"]

        current_head = self.store.get_head_revision_id(project_id)
        command_id = self.store.insert_command(
            project_id,
            DEFAULT_ACTOR,
            f"rollback to {revision_id}",
            "rollback_change",
            {"revision_id": revision_id},
            current_head,
            status="proposed",
        )

        if errors:
            rev_id = self.store.insert_revision(
                project_id,
                current_head,
                command_id,
                diff=[{"op": "rollback", "to_revision": revision_id}],
                drc_result=[f.to_dict() for f in findings],
                project_after=restored_project,
                status="pending_approval",
                set_as_head=False,
            )
            self.store.update_command_status(command_id, "pending_approval")
            return _result(
                ok=True,
                data={"status": "pending_approval"},
                warnings=warnings,
                errors=errors,
                command_id=command_id,
                status="pending_approval",
            )

        rev_id, failed = self._insert_or_reject(
            command_id,
            project_id,
            current_head,
            command_id,
            diff=[{"op": "rollback", "to_revision": revision_id}],
            drc_result=[f.to_dict() for f in findings],
            project_after=restored_project,
            status="committed",
            set_as_head=True,
        )
        if failed:
            return failed
        self.store.update_command_status(command_id, "committed")
        return _result(ok=True, data={"restored_to": revision_id}, warnings=warnings, command_id=command_id, revision_id=rev_id)

    def undo(self, project_id: str) -> dict:
        return self._navigate(project_id, "undo")

    def redo(self, project_id: str) -> dict:
        return self._navigate(project_id, "redo")

    def _navigate(self, project_id: str, direction: str) -> dict:
        """Ctrl+Z / Ctrl+Y: restore the state before (or after) the last
        change as a NEW committed revision. Not DRC-blocked: it returns to
        a state that was already committed once; findings are reported."""
        from qet_parser.parser import parse_string

        try:
            current_head = self.store.get_head_revision_id(project_id)
        except ApiError as exc:
            return _result(ok=False, errors=[exc.to_dict()])
        target = self.store.undo_target(project_id) if direction == "undo" else self.store.redo_target(project_id)
        if target is None:
            msg = "rien à annuler" if direction == "undo" else "rien à rétablir"
            return _result(ok=False, errors=[{"code": E.NOT_FOUND, "message": msg}], data=self.store.nav_counts(project_id))
        snapshot = self.store.get_revision(target)
        restored = parse_string(snapshot["snapshot_qet"])
        findings = run_drc(restored, scope=None)
        command_id = self.store.insert_command(
            project_id, DEFAULT_ACTOR, direction, direction, {"to_revision": target}, current_head, status="proposed"
        )
        rev_id, failed = self._insert_or_reject(
            command_id, project_id, current_head, command_id,
            diff=[{"op": direction, "to_revision": target, "from_revision": current_head}],
            drc_result=[f.to_dict() for f in findings],
            project_after=restored, status="committed", set_as_head=True, nav=direction,
        )
        if failed:
            return failed
        self.store.update_command_status(command_id, "committed")
        return _result(ok=True, data={"restored": target, **self.store.nav_counts(project_id)},
                       command_id=command_id, revision_id=rev_id, status="committed")

    def get_change_history(self, project_id: str, entity_id: Optional[str] = None) -> dict:
        history = self.store.get_change_history(project_id, entity_id=entity_id)
        return _result(ok=True, data={"history": history})

    # ---- query dispatch --------------------------------------------------

    def _run_query(self, project_id: str, tool_name: str, params: dict) -> dict:
        try:
            project = self.store.load_project(project_id)
        except ApiError as exc:
            return _result(ok=False, errors=[exc.to_dict()])

        handler = QUERY_HANDLERS.get(tool_name)
        if handler is None:
            return _result(ok=False, errors=[{"code": E.VALIDATION_ERROR, "message": f"query tool not wired: {tool_name}"}])
        try:
            data = handler(project, dict(params))
        except QetParseError as exc:
            msg = str(exc)
            code = E.VALIDATION_ERROR if msg.startswith(("unknown", "invalid")) else E.NOT_FOUND
            return _result(ok=False, errors=[{"code": code, "message": msg}])
        except (TypeError, ValueError) as exc:
            return _result(ok=False, errors=[{"code": E.VALIDATION_ERROR, "message": str(exc)}])

        return _result(ok=True, data=data)

    # ---- mutation dispatch -------------------------------------------------

    def _run_mutation(
        self,
        project_id,
        tool_name,
        params,
        actor,
        intent_text,
        based_on_revision,
        dry_run,
        override_justification,
        is_major,
    ) -> dict:
        try:
            current_head = self.store.get_head_revision_id(project_id)
        except ApiError as exc:
            return _result(ok=False, errors=[exc.to_dict()])

        if based_on_revision is not None and based_on_revision != current_head:
            command_id = self.store.insert_command(
                project_id, actor, intent_text, tool_name, params, based_on_revision, status="rejected"
            )
            return _result(
                ok=False,
                errors=[{
                    "code": E.CONCURRENT_MODIFICATION,
                    "message": f"project is at {current_head}, not {based_on_revision}",
                }],
                command_id=command_id,
            )
        based_on_revision = current_head

        project = self.store.load_project(project_id, revision_id=current_head)
        working_copy = copy.deepcopy(project)

        try:
            touched = _apply_mutation(working_copy, tool_name, params)
        except QetParseError as exc:
            msg = str(exc)
            if msg.startswith("STRUCTURAL_CONFLICT"):
                code = E.STRUCTURAL_CONFLICT
            elif msg.startswith("no such"):
                code = E.NOT_FOUND
            else:
                code = E.VALIDATION_ERROR
            # model.py's raised messages are prefixed with their own code (e.g.
            # "STRUCTURAL_CONFLICT: ...") for readability in raw tracebacks/logs.
            # Strip that prefix here so it isn't duplicated by callers (e.g. the
            # frontend) that already render `code` alongside `message`.
            prefix = f"{code}: "
            if msg.startswith(prefix):
                msg = msg[len(prefix):]
            command_id = self.store.insert_command(
                project_id, actor, intent_text, tool_name, params, based_on_revision, status="rejected"
            )
            return _result(ok=False, errors=[{"code": code, "message": msg}], command_id=command_id)
        except (TypeError, KeyError, ValueError) as exc:
            command_id = self.store.insert_command(
                project_id, actor, intent_text, tool_name, params, based_on_revision, status="rejected"
            )
            return _result(ok=False, errors=[{"code": E.VALIDATION_ERROR, "message": str(exc)}], command_id=command_id)
        except Exception as exc:  # a handler bug must not drop the HTTP connection
            command_id = self.store.insert_command(
                project_id, actor, intent_text, tool_name, params, based_on_revision, status="rejected"
            )
            return _result(ok=False, errors=[{"code": E.INTERNAL, "message": f"{exc.__class__.__name__}: {exc}"}],
                           command_id=command_id)

        findings = run_drc(working_copy, scope=touched.get("scope"))
        before_keys = {finding_key(f) for f in run_drc(project, scope=None) if f.severity == "error"}
        error_findings = [f for f in findings if f.severity == "error" and finding_key(f) not in before_keys]
        preexisting = [f for f in findings if f.severity == "error" and finding_key(f) in before_keys]
        warning_findings = [f for f in findings if f.severity != "error"]
        if tool_name in BULK_TOOLS and touched.get("changes", 0) > BULK_THRESHOLD:
            is_major = True
        if isinstance(touched.get("data"), dict) and preexisting:
            touched["data"] = {**touched["data"], "preexisting_errors": len(preexisting)}

        command_id = self.store.insert_command(
            project_id, actor, intent_text, tool_name, params, based_on_revision, status="proposed",
            override_justification=override_justification,
        )

        blocked = bool(error_findings) and not override_justification
        must_hold_for_approval = is_major or blocked

        if must_hold_for_approval:
            status = "pending_approval"
            rev_id, failed = self._insert_or_reject(
                command_id,
                project_id,
                based_on_revision,
                command_id,
                diff=touched["diff"],
                drc_result=[f.to_dict() for f in findings],
                project_after=working_copy,
                status="pending_approval",
                set_as_head=False,
            )
            if failed:
                return failed
            self.store.update_command_status(command_id, "pending_approval")
            held = _result(
                ok=True,
                data=touched["data"],
                warnings=[f.to_dict() for f in warning_findings],
                errors=[f.to_dict() for f in error_findings],
                command_id=command_id,
                status=status,
            )
            # the held state can be previewed (export ?revision_id=) before commit_change
            held["pending_revision_id"] = rev_id
            return held

        if dry_run:
            proposed_rev, failed = self._insert_or_reject(
                command_id,
                project_id,
                based_on_revision,
                command_id,
                diff=touched["diff"],
                drc_result=[f.to_dict() for f in findings],
                project_after=working_copy,
                status="proposed",
                set_as_head=False,
            )
            if failed:
                return failed
            proposed = _result(
                ok=True,
                data=touched["data"],
                warnings=[f.to_dict() for f in warning_findings],
                errors=[],
                command_id=command_id,
                status="proposed",
            )
            proposed["pending_revision_id"] = proposed_rev
            return proposed

        rev_id, failed = self._insert_or_reject(
            command_id,
            project_id,
            based_on_revision,
            command_id,
            diff=touched["diff"],
            drc_result=[f.to_dict() for f in findings],
            project_after=working_copy,
            status="committed",
            set_as_head=True,
        )
        if failed:
            return failed
        self.store.update_command_status(command_id, "committed")
        committed = _result(
            ok=True,
            data=touched["data"],
            warnings=[f.to_dict() for f in warning_findings],
            command_id=command_id,
            revision_id=rev_id,
            status="committed",
        )
        if error_findings:  # committed over DRC errors thanks to override_justification: say which
            committed["overridden_errors"] = [f.to_dict() for f in error_findings]
            committed["override_justification"] = override_justification
        return committed

    def _insert_or_reject(self, command_id, *args, **kwargs):
        """store.insert_revision; if it fails (lost the head compare-and-set
        race, or the snapshot cannot be written) the command is marked
        rejected -- never left 'proposed' without a revision. -> (rev_id, None)
        or (None, error result)."""
        try:
            return self.store.insert_revision(*args, **kwargs), None
        except ApiError as exc:
            self.store.update_command_status(command_id, "rejected")
            return None, _result(ok=False, errors=[exc.to_dict()], command_id=command_id)
        except Exception as exc:
            self.store.update_command_status(command_id, "rejected")
            return None, _result(ok=False, errors=[{"code": E.INTERNAL, "message": f"{exc.__class__.__name__}: {exc}"}],
                                 command_id=command_id)


# ---- helpers -------------------------------------------------------------


def _result(ok, data=None, warnings=None, errors=None, command_id=None, revision_id=None, status=None) -> dict:
    return {
        "ok": ok,
        "data": data,
        "warnings": warnings or [],
        "errors": errors or [],
        "command_id": command_id,
        "revision_id": revision_id,
        "status": status,
    }


# characters XML 1.0 cannot carry (and lone surrogates UTF-8 cannot encode):
# stored in a snapshot they would make every later load of the project fail
_XML_ILLEGAL = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff\ud800-\udfff]")


def _illegal_text(value, path: str = "params", depth: int = 0) -> Optional[str]:
    if depth > 50:
        return f"{path}: nested too deeply"
    if isinstance(value, str):
        return f"{path}: contains a control character not allowed in a project" if _XML_ILLEGAL.search(value) else None
    if isinstance(value, dict):
        for k, v in value.items():
            err = _illegal_text(k, path, depth + 1) or _illegal_text(v, f"{path}.{k}", depth + 1)
            if err:
                return err
    elif isinstance(value, (list, tuple)):
        for i, v in enumerate(value):
            err = _illegal_text(v, f"{path}[{i}]", depth + 1)
            if err:
                return err
    return None


def _validate_envelope(actor, intent_text, based_on_revision, override_justification) -> Optional[str]:
    if actor is not None and not isinstance(actor, dict):
        return "actor must be an object"
    for name, v in (("intent_text", intent_text), ("based_on_revision", based_on_revision),
                    ("override_justification", override_justification)):
        if v is not None and not isinstance(v, str):
            return f"{name} must be a string"
    return None


def _validate_params(params: dict, spec: dict) -> Optional[str]:
    if not isinstance(params, dict):
        return "params must be an object"
    for name, (expected_type, required) in spec.items():
        if name not in params or params[name] is None:
            if required:
                return f"missing required param: {name}"
            continue
        if not isinstance(params[name], expected_type):
            return f"param '{name}' expected {expected_type}, got {type(params[name]).__name__}"
    for name in params:
        if name not in spec:
            return f"unknown param: {name}"
    return _illegal_text(params)


def _apply_mutation(project: Project, tool_name: str, params: dict) -> dict:
    """Runs the mutation on `project` (a scratch copy) via handlers.py,
    which only calls qet_parser's own domain methods -- this IS
    "referential integrity + structural invariants": they raise
    QetParseError with a STRUCTURAL_CONFLICT-prefixed message for the
    hard-tier cases (terminal capacity, cross-diagram connect, delete
    without disconnect, invalid master/slave or report link...) and a
    plain "no such ..." message for missing ids.
    Returns {"data", "diff", "scope", "changes"}."""
    handler = MUTATION_HANDLERS.get(tool_name)
    if handler is None:
        raise QetParseError(f"mutation tool not wired: {tool_name}")
    return handler(project, dict(params))
