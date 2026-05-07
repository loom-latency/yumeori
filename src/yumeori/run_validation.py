from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from yumeori.log_summary import LogSummary, summarize_log

TEXT_ARTIFACT_ENCODINGS = ("utf-8", "utf-8-sig", "utf-16")


@dataclass(frozen=True, slots=True)
class RequiredKindValidation:
    kind: str
    count: int
    ok: bool


@dataclass(frozen=True, slots=True)
class ForbiddenKindValidation:
    kind: str
    count: int
    ok: bool


@dataclass(frozen=True, slots=True)
class MinKindCountValidation:
    kind: str
    min_count: int
    count: int
    ok: bool


@dataclass(frozen=True, slots=True)
class StdoutValidation:
    checked: bool
    exists: bool
    byte_count: int
    missing_substrings: tuple[str, ...] = ()

    @property
    def ok(self) -> bool:
        if not self.checked:
            return True
        return self.exists and not self.missing_substrings


UNCHECKED_STDOUT = StdoutValidation(checked=False, exists=False, byte_count=0)


@dataclass(frozen=True, slots=True)
class ElapsedValidation:
    min_seconds: float | None
    elapsed_seconds: float | None

    @property
    def checked(self) -> bool:
        return self.min_seconds is not None

    @property
    def ok(self) -> bool:
        if self.min_seconds is None:
            return True
        if self.elapsed_seconds is None:
            return False
        return self.elapsed_seconds >= self.min_seconds


UNCHECKED_ELAPSED = ElapsedValidation(min_seconds=None, elapsed_seconds=None)


@dataclass(frozen=True, slots=True)
class PreflightValidation:
    checked: bool
    exists: bool
    ok_value: bool
    server_ok: bool
    model_found: bool
    expected_model: str | None
    model: str | None

    @property
    def ok(self) -> bool:
        if not self.checked:
            return True
        return (
            self.exists and self.ok_value and self.server_ok and self.model_found and self.model_ok
        )

    @property
    def model_ok(self) -> bool:
        if self.expected_model is None:
            return True
        return self.model == self.expected_model


UNCHECKED_PREFLIGHT = PreflightValidation(
    checked=False,
    exists=False,
    ok_value=True,
    server_ok=True,
    model_found=True,
    expected_model=None,
    model=None,
)


@dataclass(frozen=True, slots=True)
class RunValidationProfile:
    name: str
    expected_ticks: int
    min_elapsed_seconds: float | None = None
    require_exit_code: bool = False
    require_spontaneous_recall: bool = True
    required_kinds: tuple[str, ...] = ()
    forbidden_kinds: tuple[str, ...] = ()
    min_kind_counts: tuple[tuple[str, int], ...] = ()
    required_stdout_substrings: tuple[str, ...] = ()
    allowed_stderr_substrings: tuple[str, ...] = ()
    require_preflight: bool = False
    expected_preflight_model: str | None = None


UV_INSTALL_STDERR_SUBSTRINGS = (
    "Building yumeori @ file:///app",
    "Built yumeori @ file:///app",
    "Uninstalled 1 package",
    "Installed 1 package",
)
HF_UNAUTHENTICATED_WARNING_SUBSTRING = (
    "Warning: You are sending unauthenticated requests to the HF Hub."
)


@dataclass(frozen=True, slots=True)
class RunValidationResult:
    summary: LogSummary
    expected_ticks: int
    require_spontaneous_recall: bool
    ticks_ok: bool
    spontaneous_recall_ok: bool
    required_kinds: tuple[RequiredKindValidation, ...] = ()
    required_kinds_ok: bool = True
    forbidden_kinds: tuple[ForbiddenKindValidation, ...] = ()
    forbidden_kinds_ok: bool = True
    min_kind_counts: tuple[MinKindCountValidation, ...] = ()
    min_kind_counts_ok: bool = True
    stdout: StdoutValidation = UNCHECKED_STDOUT
    stderr_checked: bool = False
    stderr_exists: bool = False
    stderr_bytes: int = 0
    stderr_unexpected_lines: int = 0
    stderr_ok: bool = True
    exit_code_checked: bool = False
    exit_code_exists: bool = False
    exit_code: int | None = None
    exit_code_ok: bool = True
    elapsed: ElapsedValidation = UNCHECKED_ELAPSED
    preflight: PreflightValidation = UNCHECKED_PREFLIGHT

    @property
    def ok(self) -> bool:
        return (
            self.ticks_ok
            and self.spontaneous_recall_ok
            and self.required_kinds_ok
            and self.forbidden_kinds_ok
            and self.min_kind_counts_ok
            and self.stdout.ok
            and self.stderr_ok
            and self.exit_code_ok
            and self.elapsed.ok
            and self.preflight.ok
        )


@dataclass(frozen=True, slots=True)
class RunProfileSuiteItem:
    phase: str
    profile_name: str
    log_dir: Path
    result: RunValidationResult


@dataclass(frozen=True, slots=True)
class RunProfileSuiteResult:
    items: tuple[RunProfileSuiteItem, ...]

    @property
    def ok(self) -> bool:
        return all(item.result.ok for item in self.items)


REAL_TIME_24H_MIN_ELAPSED_SECONDS = 86_300.0
REAL_TIME_24H_STDOUT_SUBSTRINGS = (
    "8640 ticks completed",
    "review_state=active",
)


RUN_VALIDATION_PROFILES: dict[str, RunValidationProfile] = {
    "phase1a-24h": RunValidationProfile(
        name="phase1a-24h",
        expected_ticks=8640,
        min_elapsed_seconds=REAL_TIME_24H_MIN_ELAPSED_SECONDS,
        require_exit_code=True,
        forbidden_kinds=("review_state_change",),
        required_stdout_substrings=REAL_TIME_24H_STDOUT_SUBSTRINGS,
    ),
    "phase1b-24h": RunValidationProfile(
        name="phase1b-24h",
        expected_ticks=8640,
        min_elapsed_seconds=REAL_TIME_24H_MIN_ELAPSED_SECONDS,
        require_exit_code=True,
        forbidden_kinds=("review_state_change",),
        required_stdout_substrings=REAL_TIME_24H_STDOUT_SUBSTRINGS,
        min_kind_counts=(
            ("recursion_step", 8640),
            ("structure_observation", 86),
        ),
        allowed_stderr_substrings=(
            *UV_INSTALL_STDERR_SUBSTRINGS,
            HF_UNAUTHENTICATED_WARNING_SUBSTRING,
        ),
    ),
    "phase1c-24h": RunValidationProfile(
        name="phase1c-24h",
        expected_ticks=8640,
        min_elapsed_seconds=REAL_TIME_24H_MIN_ELAPSED_SECONDS,
        require_exit_code=True,
        forbidden_kinds=("report_error", "review_state_change"),
        required_stdout_substrings=REAL_TIME_24H_STDOUT_SUBSTRINGS,
        min_kind_counts=(
            ("recursion_step", 8640),
            ("structure_observation", 86),
            ("report_event", 9),
        ),
        allowed_stderr_substrings=(HF_UNAUTHENTICATED_WARNING_SUBSTRING,),
        require_preflight=True,
        expected_preflight_model="phi3:mini",
    ),
}


def get_run_validation_profile(name: str) -> RunValidationProfile:
    try:
        return RUN_VALIDATION_PROFILES[name]
    except KeyError as exc:
        supported = ", ".join(sorted(RUN_VALIDATION_PROFILES))
        msg = f"profile must be one of: {supported}"
        raise ValueError(msg) from exc


def validate_profile(
    log_dir: Path | str,
    profile_name: str,
    stdout_path: Path | str | None = None,
    required_stdout_substrings: tuple[str, ...] = (),
    stderr_path: Path | str | None = None,
    allowed_stderr_substrings: tuple[str, ...] = (),
    exit_code_path: Path | str | None = None,
    require_exit_code: bool = False,
    preflight_path: Path | str | None = None,
    require_preflight: bool | None = None,
) -> RunValidationResult:
    profile = get_run_validation_profile(profile_name)
    resolved_require_preflight = (
        profile.require_preflight if require_preflight is None else require_preflight
    )
    resolved_require_exit_code = profile.require_exit_code or require_exit_code
    return validate_run(
        log_dir=log_dir,
        expected_ticks=profile.expected_ticks,
        min_elapsed_seconds=profile.min_elapsed_seconds,
        require_spontaneous_recall=profile.require_spontaneous_recall,
        required_kinds=profile.required_kinds,
        forbidden_kinds=profile.forbidden_kinds,
        min_kind_counts=profile.min_kind_counts,
        stdout_path=stdout_path,
        required_stdout_substrings=(
            *profile.required_stdout_substrings,
            *required_stdout_substrings,
        ),
        stderr_path=stderr_path,
        allowed_stderr_substrings=(
            *profile.allowed_stderr_substrings,
            *allowed_stderr_substrings,
        ),
        exit_code_path=exit_code_path,
        require_exit_code=resolved_require_exit_code,
        preflight_path=preflight_path,
        require_preflight=resolved_require_preflight,
        expected_preflight_model=profile.expected_preflight_model,
    )


def validate_phase1_24h_suite(
    *,
    phase1a_log_dir: Path | str,
    phase1b_log_dir: Path | str,
    phase1c_log_dir: Path | str,
) -> RunProfileSuiteResult:
    suite_specs = (
        ("1a", "phase1a-24h", Path(phase1a_log_dir)),
        ("1b", "phase1b-24h", Path(phase1b_log_dir)),
        ("1c", "phase1c-24h", Path(phase1c_log_dir)),
    )
    items = tuple(
        RunProfileSuiteItem(
            phase=phase,
            profile_name=profile_name,
            log_dir=log_dir,
            result=validate_profile(log_dir=log_dir, profile_name=profile_name),
        )
        for phase, profile_name, log_dir in suite_specs
    )
    return RunProfileSuiteResult(items=items)


def validate_run(
    log_dir: Path | str,
    expected_ticks: int,
    min_elapsed_seconds: float | None = None,
    require_spontaneous_recall: bool = True,
    required_kinds: tuple[str, ...] = (),
    forbidden_kinds: tuple[str, ...] = (),
    min_kind_counts: tuple[tuple[str, int], ...] = (),
    stdout_path: Path | str | None = None,
    required_stdout_substrings: tuple[str, ...] = (),
    stderr_path: Path | str | None = None,
    allowed_stderr_substrings: tuple[str, ...] = (),
    exit_code_path: Path | str | None = None,
    require_exit_code: bool = False,
    preflight_path: Path | str | None = None,
    require_preflight: bool = False,
    expected_preflight_model: str | None = None,
) -> RunValidationResult:
    summary = summarize_log(log_dir)
    resolved_stderr_path = _resolve_stderr_path(log_dir, stderr_path)
    resolved_exit_code_path = _resolve_exit_code_path(
        log_dir=log_dir,
        exit_code_path=exit_code_path,
        require_exit_code=require_exit_code,
    )
    resolved_preflight_path = _resolve_preflight_path(
        log_dir=log_dir,
        preflight_path=preflight_path,
        require_preflight=require_preflight,
    )
    resolved_stdout_path = _resolve_stdout_path(
        log_dir=log_dir,
        stdout_path=stdout_path,
        required_substrings=required_stdout_substrings,
    )
    return validate_summary(
        summary=summary,
        expected_ticks=expected_ticks,
        min_elapsed_seconds=min_elapsed_seconds,
        require_spontaneous_recall=require_spontaneous_recall,
        required_kinds=required_kinds,
        forbidden_kinds=forbidden_kinds,
        min_kind_counts=min_kind_counts,
        stdout_path=resolved_stdout_path,
        required_stdout_substrings=required_stdout_substrings,
        stderr_path=resolved_stderr_path,
        allowed_stderr_substrings=allowed_stderr_substrings,
        exit_code_path=resolved_exit_code_path,
        require_exit_code=require_exit_code,
        preflight_path=resolved_preflight_path,
        require_preflight=require_preflight,
        expected_preflight_model=expected_preflight_model,
    )


def validate_summary(
    *,
    summary: LogSummary,
    expected_ticks: int,
    min_elapsed_seconds: float | None = None,
    require_spontaneous_recall: bool = True,
    required_kinds: tuple[str, ...] = (),
    forbidden_kinds: tuple[str, ...] = (),
    min_kind_counts: tuple[tuple[str, int], ...] = (),
    stdout_path: Path | str | None = None,
    required_stdout_substrings: tuple[str, ...] = (),
    stderr_path: Path | str | None = None,
    allowed_stderr_substrings: tuple[str, ...] = (),
    exit_code_path: Path | str | None = None,
    require_exit_code: bool = False,
    preflight_path: Path | str | None = None,
    require_preflight: bool = False,
    expected_preflight_model: str | None = None,
) -> RunValidationResult:
    spontaneous_recall_ok = (
        summary.spontaneous_recall_events > 0 if require_spontaneous_recall else True
    )
    kind_results = _validate_required_kinds(summary, required_kinds)
    forbidden_kind_results = _validate_forbidden_kinds(summary, forbidden_kinds)
    min_kind_count_results = _validate_min_kind_counts(summary, min_kind_counts)
    stdout_result = _validate_stdout(stdout_path, required_stdout_substrings)
    stderr_result = _validate_stderr(stderr_path, allowed_stderr_substrings)
    exit_code_result = _validate_exit_code(exit_code_path, require_exit_code)
    elapsed_result = _validate_elapsed(summary, min_elapsed_seconds)
    preflight_result = _validate_preflight(
        preflight_path=preflight_path,
        require_preflight=require_preflight,
        expected_model=expected_preflight_model,
    )
    return RunValidationResult(
        summary=summary,
        expected_ticks=expected_ticks,
        require_spontaneous_recall=require_spontaneous_recall,
        ticks_ok=summary.tick_events >= expected_ticks,
        spontaneous_recall_ok=spontaneous_recall_ok,
        required_kinds=kind_results,
        required_kinds_ok=all(result.ok for result in kind_results),
        forbidden_kinds=forbidden_kind_results,
        forbidden_kinds_ok=all(result.ok for result in forbidden_kind_results),
        min_kind_counts=min_kind_count_results,
        min_kind_counts_ok=all(result.ok for result in min_kind_count_results),
        stdout=stdout_result,
        stderr_checked=stderr_result.checked,
        stderr_exists=stderr_result.exists,
        stderr_bytes=stderr_result.byte_count,
        stderr_unexpected_lines=stderr_result.unexpected_lines,
        stderr_ok=stderr_result.ok,
        exit_code_checked=exit_code_result.checked,
        exit_code_exists=exit_code_result.exists,
        exit_code=exit_code_result.exit_code,
        exit_code_ok=exit_code_result.ok,
        elapsed=elapsed_result,
        preflight=preflight_result,
    )


@dataclass(frozen=True, slots=True)
class _StderrValidation:
    checked: bool
    exists: bool
    byte_count: int
    unexpected_lines: int
    ok: bool


@dataclass(frozen=True, slots=True)
class _ExitCodeValidation:
    checked: bool
    exists: bool
    exit_code: int | None
    ok: bool


def _resolve_stderr_path(
    log_dir: Path | str,
    stderr_path: Path | str | None,
) -> Path | str | None:
    if stderr_path is not None:
        return stderr_path
    candidate = Path(log_dir) / "stderr.log"
    if candidate.exists():
        return candidate
    return None


def _resolve_stdout_path(
    *,
    log_dir: Path | str,
    stdout_path: Path | str | None,
    required_substrings: tuple[str, ...],
) -> Path | str | None:
    if stdout_path is not None:
        return stdout_path
    candidate = Path(log_dir) / "stdout.log"
    if required_substrings or candidate.exists():
        return candidate
    return None


def _resolve_exit_code_path(
    *,
    log_dir: Path | str,
    exit_code_path: Path | str | None,
    require_exit_code: bool,
) -> Path | str | None:
    if exit_code_path is not None:
        return exit_code_path
    candidate = Path(log_dir) / "exit-code.txt"
    if require_exit_code or candidate.exists():
        return candidate
    return None


def _resolve_preflight_path(
    *,
    log_dir: Path | str,
    preflight_path: Path | str | None,
    require_preflight: bool,
) -> Path | str | None:
    if preflight_path is not None:
        return preflight_path
    candidate = Path(log_dir) / "preflight.log"
    if require_preflight or candidate.exists():
        return candidate
    return None


def _validate_required_kinds(
    summary: LogSummary,
    required_kinds: tuple[str, ...],
) -> tuple[RequiredKindValidation, ...]:
    results: list[RequiredKindValidation] = []
    for kind in required_kinds:
        count = summary.kind_counts.get(kind, 0)
        results.append(RequiredKindValidation(kind=kind, count=count, ok=count > 0))
    return tuple(results)


def _validate_elapsed(
    summary: LogSummary,
    min_seconds: float | None,
) -> ElapsedValidation:
    if min_seconds is None:
        return UNCHECKED_ELAPSED
    if summary.first_timestamp is None or summary.last_timestamp is None:
        return ElapsedValidation(min_seconds=min_seconds, elapsed_seconds=None)
    elapsed_seconds = (summary.last_timestamp - summary.first_timestamp).total_seconds()
    return ElapsedValidation(min_seconds=min_seconds, elapsed_seconds=elapsed_seconds)


def _validate_stdout(
    stdout_path: Path | str | None,
    required_substrings: tuple[str, ...],
) -> StdoutValidation:
    if stdout_path is None:
        if required_substrings:
            return StdoutValidation(
                checked=True,
                exists=False,
                byte_count=0,
                missing_substrings=required_substrings,
            )
        return UNCHECKED_STDOUT

    path = Path(stdout_path)
    if not path.exists():
        return StdoutValidation(
            checked=True,
            exists=False,
            byte_count=0,
            missing_substrings=required_substrings,
        )

    text = _read_text_artifact(path)
    missing_substrings = tuple(required for required in required_substrings if required not in text)
    return StdoutValidation(
        checked=True,
        exists=True,
        byte_count=path.stat().st_size,
        missing_substrings=missing_substrings,
    )


def _validate_preflight(
    *,
    preflight_path: Path | str | None,
    require_preflight: bool,
    expected_model: str | None,
) -> PreflightValidation:
    if preflight_path is None:
        if require_preflight:
            return PreflightValidation(
                checked=True,
                exists=False,
                ok_value=False,
                server_ok=False,
                model_found=False,
                expected_model=expected_model,
                model=None,
            )
        return UNCHECKED_PREFLIGHT

    path = Path(preflight_path)
    if not path.exists():
        return PreflightValidation(
            checked=True,
            exists=False,
            ok_value=False,
            server_ok=False,
            model_found=False,
            expected_model=expected_model,
            model=None,
        )

    values = _read_key_value_file(path)
    return PreflightValidation(
        checked=True,
        exists=True,
        ok_value=_read_bool_value(values, "ok"),
        server_ok=_read_bool_value(values, "server_ok"),
        model_found=_read_bool_value(values, "model_found"),
        expected_model=expected_model,
        model=values.get("model"),
    )


def _read_key_value_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in _read_text_artifact(path).splitlines():
        key, separator, value = line.partition("=")
        if separator:
            values[key.strip()] = value.strip()
    return values


def _read_bool_value(values: dict[str, str], key: str) -> bool:
    return values.get(key, "").lower() == "true"


def _validate_forbidden_kinds(
    summary: LogSummary,
    forbidden_kinds: tuple[str, ...],
) -> tuple[ForbiddenKindValidation, ...]:
    results: list[ForbiddenKindValidation] = []
    for kind in forbidden_kinds:
        count = summary.kind_counts.get(kind, 0)
        results.append(ForbiddenKindValidation(kind=kind, count=count, ok=count == 0))
    return tuple(results)


def _validate_min_kind_counts(
    summary: LogSummary,
    min_kind_counts: tuple[tuple[str, int], ...],
) -> tuple[MinKindCountValidation, ...]:
    results: list[MinKindCountValidation] = []
    for kind, min_count in min_kind_counts:
        count = summary.kind_counts.get(kind, 0)
        results.append(
            MinKindCountValidation(
                kind=kind,
                min_count=min_count,
                count=count,
                ok=count >= min_count,
            )
        )
    return tuple(results)


def _validate_stderr(
    stderr_path: Path | str | None,
    allowed_substrings: tuple[str, ...],
) -> _StderrValidation:
    if stderr_path is None:
        return _StderrValidation(
            checked=False,
            exists=False,
            byte_count=0,
            unexpected_lines=0,
            ok=True,
        )
    path = Path(stderr_path)
    if not path.exists():
        return _StderrValidation(
            checked=True,
            exists=False,
            byte_count=0,
            unexpected_lines=0,
            ok=False,
        )
    byte_count = path.stat().st_size
    unexpected_lines = _count_unexpected_stderr_lines(path, allowed_substrings)
    return _StderrValidation(
        checked=True,
        exists=True,
        byte_count=byte_count,
        unexpected_lines=unexpected_lines,
        ok=byte_count == 0 or unexpected_lines == 0,
    )


def _count_unexpected_stderr_lines(
    path: Path,
    allowed_substrings: tuple[str, ...],
) -> int:
    if not allowed_substrings:
        return 1 if path.stat().st_size > 0 else 0
    unexpected = 0
    for line in _read_text_artifact(path).splitlines():
        stripped = line.strip()
        if stripped and not any(allowed in stripped for allowed in allowed_substrings):
            unexpected += 1
    return unexpected


def _validate_exit_code(
    exit_code_path: Path | str | None,
    require_exit_code: bool,
) -> _ExitCodeValidation:
    if exit_code_path is None:
        return _ExitCodeValidation(checked=False, exists=False, exit_code=None, ok=True)
    path = Path(exit_code_path)
    if not path.exists():
        return _ExitCodeValidation(
            checked=True,
            exists=False,
            exit_code=None,
            ok=not require_exit_code,
        )
    exit_code = _read_exit_code(path)
    return _ExitCodeValidation(
        checked=True,
        exists=True,
        exit_code=exit_code,
        ok=exit_code == 0,
    )


def _read_exit_code(path: Path) -> int | None:
    raw = _read_text_artifact(path).strip()
    try:
        return int(raw)
    except ValueError:
        return None


def _read_text_artifact(path: Path) -> str:
    raw = path.read_bytes()
    for encoding in TEXT_ARTIFACT_ENCODINGS:
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")
