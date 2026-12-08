"""The automated half of the security review.

```
python -m scripts.security_check
```

The security review has a rule that the frontend's permission matrix is
never the enforcement point — the **server** is. That rule is easy to
state and easy to break, because a route that forgets its permission
dependency looks exactly like a route that has one, and nothing fails.
The only thing that catches it is an automated check.

So this script is the check. It walks the application's own route table
— the same one the server serves — and asks four questions of every
route:

1. **Is the route protected?** A route that reaches the database must
   depend on `get_current_user`, or it is open to anybody.
2. **Does the route declare a permission?** A route may be protected
   *and* unauthorised: authenticated is not the same as permitted. A
   cashier is authenticated and is still not the owner.
3. **Is the state-changing route CSRF-protected?** A cookie-authenticated
   `POST` without the double-submit token can be made by another site
   using the user's cookie.
4. **Is the permission key a real one?** A typo creates a permission
   nobody holds, and the route becomes unreachable for everyone except
   the owner — or, worse, a permission somebody *does* hold.

It also scans the tree for **secrets** and for the **dangerous**
patterns the review's rules forbid: SQL built by string interpolation,
`dangerouslySetInnerHTML`, and money held in a float.

The script exits non-zero when it finds a Critical or High finding, so
it can be wired into CI and cannot be ignored.

**What this script cannot do.** It reads the code; it does not run the
system. A route can pass every check here and still be wrong — a
permission that is checked but checked against the wrong thing, an
object-level authorisation that is missing. Those are found by the test
suite and by reading, not by a script. The script catches the class of
mistake that is easy to make and hard to see: **the route that forgot
its guard entirely.**
"""

from __future__ import annotations

import ast
import re
import sys
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

#: The repository's backend root.
BACKEND_ROOT = Path(__file__).resolve().parent.parent

#: The repository's root, for the frontend scan.
REPO_ROOT = BACKEND_ROOT.parent

#: The HTTP methods that change state and therefore need CSRF.
STATE_CHANGING_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})

#: The routes that are deliberately open to the world.
#:
#: Each of these is a **reason**, not a convenience. A route that is
#: not listed here has to be protected, and the list is short enough to
#: read in one go.
PUBLIC_ROUTE_ALLOWLIST: dict[str, str] = {
    "GET /": "a static pointer to the API; it reaches no data",
    "GET /api/v1/health": "the health check answers 'is the API up', and leaks nothing",
    "GET /api/v1/readiness": "the readiness probe must answer without a session",
    "POST /api/v1/auth/login": "the login route is how a session starts",
    "POST /api/v1/auth/bootstrap": "the owner bootstrap is the first-run flow",
    "POST /api/v1/auth/password/forgot": (
        "a password reset is requested before anybody can sign in; the answer "
        "never says whether the account exists"
    ),
    "POST /api/v1/auth/password/reset": (
        "the reset token is the credential; the route is authenticated by the "
        "token, not by a session"
    ),
    "GET /api/v1/auth/config": "the client needs the password policy before it can log in",
}

#: The path prefixes that are open to the world.
#:
#: These are FastAPI's own documentation routes. They are served only
#: when the docs are enabled, which is off in production, and they
#: describe the API rather than the pharmacy's data.
PUBLIC_PATH_PREFIXES: tuple[str, ...] = (
    "/docs",
    "/redoc",
    "/openapi.json",
)

#: The routes that act on the **caller's own** account.
#:
#: These need a session but no permission, because there is nothing to
#: authorise: the route reads or changes the caller's own session, the
#: caller's own password or the caller's own two-factor enrolment. A
#: permission would be theatre — it would check that the caller holds a
#: right they always have over themselves.
#:
#: Each entry says **why**, because "it looked fine to me" is not a
#: reason that survives a code review six months later.
SELF_SERVICE_ROUTES: dict[str, str] = {
    "GET /api/v1/auth/session": "the caller reads their own session and rights",
    "POST /api/v1/auth/logout": "the caller ends their own session",
    "POST /api/v1/auth/password/change": "the caller changes their own password",
    "POST /api/v1/auth/2fa/enrol": "the caller starts their own two-factor enrolment",
    "POST /api/v1/auth/2fa/verify": "the caller activates their own two-factor",
    "POST /api/v1/auth/2fa/disable": "the caller turns off their own two-factor",
    "GET /api/v1/staff/me": "the caller reads their own profile",
    "PATCH /api/v1/staff/me": "the caller edits their own profile",
    "POST /api/v1/staff/me/password": "the caller changes their own password",
    "GET /api/v1/notifications/preferences": (
        "the caller reads their own notification preferences; every member "
        "has preferences, so this is not an administrative act"
    ),
    "PATCH /api/v1/notifications/preferences": (
        "the caller changes their own notification preferences; the route "
        "takes no member id, so the row written is the caller's own"
    ),
}

#: The routes whose permission is resolved **at request time**.
#:
#: A route may not name a single permission when the permission depends
#: on what is being asked for. The reports route is the case in point:
#: the permission a report needs is a function of the report's `kind`,
#: resolved per request so that a kind added later cannot inherit
#: another kind's permission.
#:
#: A static check cannot see that, so these are listed here with the
#: reason. Each one is checked by hand and by its own tests.
DYNAMICALLY_GUARDED_ROUTES: dict[str, str] = {
    "GET /api/v1/reports/{kind}": (
        "the permission is resolved from the report's kind at request time, "
        "from the module's own table (api-contracts §13)"
    ),
}

#: The severity levels that fail the run.
BLOCKING_SEVERITIES = frozenset({"critical", "high"})


@dataclass
class Finding:
    """One thing the check found."""

    #: How bad it is.
    severity: str

    #: The rule it breaks.
    rule: str

    #: Where it is.
    location: str

    #: What is wrong.
    message: str

    #: How to fix it.
    fix: str = ""

    def as_dict(self) -> dict[str, str]:
        """The finding, as the report carries it."""
        return {
            "severity": self.severity,
            "rule": self.rule,
            "location": self.location,
            "message": self.message,
            "fix": self.fix,
        }


@dataclass
class Report:
    """Everything the check found."""

    findings: list[Finding] = field(default_factory=list)

    def add(
        self,
        severity: str,
        rule: str,
        location: str,
        message: str,
        fix: str = "",
    ) -> None:
        """Record one finding."""
        self.findings.append(
            Finding(
                severity=severity,
                rule=rule,
                location=location,
                message=message,
                fix=fix,
            )
        )

    @property
    def blocking(self) -> list[Finding]:
        """The findings that fail the run."""
        return [f for f in self.findings if f.severity in BLOCKING_SEVERITIES]

    def as_dict(self) -> dict[str, Any]:
        """The report, as the JSON output carries it."""
        return {
            "passed": not self.blocking,
            "counts": {
                severity: sum(1 for f in self.findings if f.severity == severity)
                for severity in ("critical", "high", "medium", "low")
            },
            "findings": [f.as_dict() for f in self.findings],
        }


# --- The route audit -------------------------------------------------------


def _iter_routes(
    router: Any, prefix: str = "", inherited: list[Any] | None = None
) -> Iterator[_RouteView]:
    """Every API route reachable from a router, however it is nested.

    FastAPI 0.165 keeps an included router as an `_IncludedRouter`
    rather than flattening its routes into the parent's list, so the
    tree has to be walked rather than read off one attribute.

    Two things are carried down the walk: the **prefix** and the
    **dependencies**.

    The prefix needs care. An include context's prefix is the **fully
    accumulated** prefix — it already contains every prefix above it.
    The child's own prefix is **not** added here, because FastAPI has
    already baked it into the child's route paths.

    Nothing on the application's own route objects is changed: the full
    path and the inherited dependencies are carried on a view, because
    mutating the routes would corrupt the application's OpenAPI schema.
    """
    inherited = inherited or []

    for route in getattr(router, "routes", []) or []:
        route_type = type(route).__name__

        if route_type == "_IncludedRouter":
            context = getattr(route, "include_context", None)
            child_dependencies = list(getattr(context, "dependencies", []) or [])
            child = getattr(route, "original_router", None)
            if child is None:
                continue

            child_prefix = getattr(context, "prefix", "") or ""

            # The included router's own dependencies apply to every route
            # inside it, so they are carried down the walk.
            yield from _iter_routes(
                child, prefix + child_prefix, inherited + child_dependencies
            )
            continue

        yield _RouteView(
            route,
            prefix + getattr(route, "path", ""),
            list(inherited),
        )


@dataclass
class _RouteView:
    """A route, with its full path and its inherited dependencies.

    FastAPI 0.165 leaves an included router's routes without the
    prefixes of the routers above them, so the full path has to be
    rebuilt by walking the tree. The route object itself is left
    untouched — mutating it would change the application's OpenAPI
    schema.
    """

    #: The route.
    route: Any

    #: The route's full path, with every prefix.
    path: str

    #: The dependencies the router above the route declared.
    inherited: list[Any]

    @property
    def methods(self) -> set[str] | None:
        """The route's HTTP methods."""
        return getattr(self.route, "methods", None)

    @property
    def dependencies(self) -> list[Any]:
        """The route's own dependencies, plus the inherited ones."""
        return list(getattr(self.route, "dependencies", []) or []) + self.inherited

    @property
    def dependant(self) -> Any:
        """The route's resolved dependency graph."""
        return getattr(self.route, "dependant", None)


def _route_guards(route: Any) -> tuple[set[str], bool, bool]:
    """The guards on a route.

    Returns `(permissions, is_authenticated, needs_csrf)`.

    The walk is over the route's `dependant`, which FastAPI builds by
    flattening the route's own dependencies, its parameters' dependencies
    and the router's dependencies into one graph. Reading that graph is
    what makes the check see a guard declared three different ways.
    """
    permissions: set[str] = set()
    authenticated = False
    csrf = False

    seen: set[int] = set()

    def walk(dependant: Any) -> None:
        nonlocal authenticated, csrf

        if dependant is None or id(dependant) in seen:
            return
        seen.add(id(dependant))

        call = getattr(dependant, "call", None)

        # A `RequirePermission` instance is a callable that carries the
        # permission key on itself.
        key = getattr(call, "permission_key", None)
        if key is not None:
            permissions.add(str(key))

        name = getattr(call, "__name__", "") or ""
        qualname = getattr(call, "__qualname__", "") or ""

        if "get_current_user" in qualname or name == "get_current_user":
            authenticated = True

        if "require_csrf" in qualname or name == "require_csrf":
            csrf = True

        for sub in getattr(dependant, "dependencies", []) or []:
            walk(sub)

    walk(getattr(route, "dependant", None))

    # The route's own `dependencies=` list is not always flattened into
    # the dependant, so it is walked separately.
    for dependency in getattr(route, "dependencies", []) or []:
        call = getattr(dependency, "call", None)
        key = getattr(call, "permission_key", None)
        if key is not None:
            permissions.add(str(key))
        qualname = getattr(call, "__qualname__", "") or ""
        if "get_current_user" in qualname:
            authenticated = True
        if "require_csrf" in qualname:
            csrf = True

    return permissions, authenticated, csrf


def audit_routes(report: Report) -> None:
    """Walk the application's routes and check their guards."""
    from app.main import create_app

    application = create_app()

    for route in _iter_routes(application.router):
        path = getattr(route, "path", None)
        methods = getattr(route, "methods", None)
        if not path or not methods:
            # A `Mount` or a `WebSocketRoute`; not an HTTP API route.
            continue

        for method in sorted(methods):
            if method in {"HEAD", "OPTIONS"}:
                continue

            location = f"{method} {path}"
            permissions, authenticated, csrf = _route_guards(route)

            is_public = location in PUBLIC_ROUTE_ALLOWLIST or path.startswith(
                PUBLIC_PATH_PREFIXES
            )
            changes_state = method in STATE_CHANGING_METHODS

            # Rule 1 — the route must be protected at all.
            if not authenticated and not is_public:
                report.add(
                    "critical",
                    "auth.route_unprotected",
                    location,
                    "the route is not in the public allowlist and does not "
                    "depend on `get_current_user`, so anybody may call it",
                    "add `user: CurrentUser` to the route's parameters, or "
                    "`Depends(get_current_user)` to its dependencies — or "
                    "add it to PUBLIC_ROUTE_ALLOWLIST with a reason",
                )
                continue

            # Rule 2 — a protected route must declare a permission.
            #
            # The owner bypass is not a permission: an owner may do
            # anything, but a route with no permission at all is open to
            # *everybody*, owner included, and that is what a cashier
            # would use.
            #
            # A route that acts on the caller's own account is exempt:
            # there is nothing there to authorise.
            is_self_service = location in SELF_SERVICE_ROUTES
            is_dynamic = location in DYNAMICALLY_GUARDED_ROUTES

            if (
                not is_public
                and not is_self_service
                and not is_dynamic
                and not permissions
            ):
                report.add(
                    "high",
                    "rbac.no_permission",
                    location,
                    "the route is authenticated but declares no permission, so "
                    "any signed-in staff member may call it",
                    'add `dependencies=[Depends(RequirePermission("..."))]` '
                    "to the route",
                )

            # Rule 3 — a state-changing route must be CSRF-protected.
            #
            # The route's own `dependencies=` list is checked here, and so
            # is the dependant graph, because either place is enough to
            # satisfy the rule.
            if changes_state and not is_public and not csrf:
                report.add(
                    "high",
                    "csrf.missing",
                    location,
                    "the route changes state on a cookie-authenticated "
                    "session without the double-submit CSRF token",
                    "add `dependencies=[Depends(require_csrf)]` to the route",
                )

            # Rule 4 — the permission key must be a real one.
            for key in sorted(permissions):
                if not _is_real_permission(key):
                    report.add(
                        "critical",
                        "rbac.unknown_permission",
                        location,
                        f"the route requires the permission {key!r}, which is "
                        "not in the catalogue, so it can never be granted",
                        f"add {key!r} to PERMISSION_SPECS in "
                        "app/core/permissions.py, or use a key that exists",
                    )


def _is_real_permission(key: str) -> bool:
    """Whether a permission key names a real permission."""
    from app.core.permissions import PERMISSION_KEYS

    return key in PERMISSION_KEYS


# --- The secret scan -------------------------------------------------------

#: Patterns that look like a committed secret.
SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "a private key",
        re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |PGP )?PRIVATE KEY-----"),
    ),
    (
        "an AWS access key",
        re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    ),
    (
        "a GitHub token",
        re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b"),
    ),
    (
        "a Slack token",
        re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}\b"),
    ),
    (
        "a Fernet key",
        re.compile(r"\b[A-Za-z0-9_-]{43}=\b"),
    ),
    (
        "a live-looking database URL with a password",
        re.compile(
            r"postgresql(?:\+\w+)?://[^\s\"'`:]+:[^\s\"'`:@]+@[^\s\"'`:]+",
            re.IGNORECASE,
        ),
    ),
)

#: The files the secret scan skips.
SCAN_SKIP_DIRECTORIES = frozenset(
    {
        ".git",
        ".venv",
        "venv",
        "node_modules",
        "__pycache__",
        ".next",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        "dist",
        "build",
        "coverage",
    }
)

#: The file suffixes the secret scan reads.
SCAN_SUFFIXES = frozenset(
    {
        ".py",
        ".ts",
        ".tsx",
        ".js",
        ".jsx",
        ".mjs",
        ".cjs",
        ".env",
        ".yml",
        ".yaml",
        ".toml",
        ".sh",
        ".json",
    }
)


def _scan_files(roots: Iterable[Path]) -> Iterator[Path]:
    """Every file the scan should read."""
    for root in roots:
        if not root.exists():
            continue
        for path in root.rglob("*"):
            if not path.is_file():
                continue
            if any(part in SCAN_SKIP_DIRECTORIES for part in path.parts):
                continue
            if path.suffix not in SCAN_SUFFIXES and path.name != ".env":
                continue
            yield path


def scan_for_secrets(report: Report) -> None:
    """Look for committed secrets."""
    roots = [
        BACKEND_ROOT / "app",
        BACKEND_ROOT / "tests",
        BACKEND_ROOT / "scripts",
        BACKEND_ROOT / "alembic",
        REPO_ROOT / "frontend" / "src",
        REPO_ROOT / "docker",
        REPO_ROOT / "docs",
    ]

    # The example environment file is a template; a placeholder in it is
    # the point of the file.
    allowed = {
        REPO_ROOT / "backend" / ".env.example",
        REPO_ROOT / ".env.example",
    }

    for path in _scan_files(roots):
        if path in allowed:
            continue
        try:
            content = path.read_text(encoding="utf-8")
        except OSError, UnicodeDecodeError:
            continue

        for line_number, line in enumerate(content.splitlines(), start=1):
            for name, pattern in SECRET_PATTERNS:
                if pattern.search(line):
                    report.add(
                        "critical",
                        "secrets.committed",
                        f"{path.relative_to(REPO_ROOT)}:{line_number}",
                        f"the line looks like {name}",
                        "remove the value and put it in the environment; if the "
                        "secret was ever committed, rotate it",
                    )


# --- The dangerous-pattern scan -------------------------------------------

#: The Python modules that may legitimately build SQL.
#
#: `text()` with a bound parameter is fine. `text()` with an
#: interpolated value is not — and neither is a `.where()` built with an
#: f-string. The allowlist names the modules where a string-built query
#: is *deliberate* and is checked by hand: the scratch database's
#: `DROP DATABASE`/`CREATE DATABASE`, where PostgreSQL cannot bind an
#: identifier.
SQL_STRING_ALLOWLIST = frozenset(
    {
        "app/services/restore_drill.py",
        "scripts/check_migration_roundtrip.py",
    }
)

#: The pattern for a query built with an f-string or `%`.
SQL_INTERPOLATION = re.compile(
    r"(?:text|execute)\(\s*(?:f[\"']|[\"'][^\"']*\{|[\"'][^\"']*%\s)",
    re.IGNORECASE,
)

#: The pattern for a `.where()` built with an f-string.
WHERE_INTERPOLATION = re.compile(r"\.where\(\s*f[\"']")


def scan_for_dangerous_patterns(report: Report) -> None:
    """Look for the patterns the review forbids."""
    for path in _scan_files([BACKEND_ROOT / "app", BACKEND_ROOT / "scripts"]):
        if path.suffix != ".py":
            continue

        relative = path.relative_to(BACKEND_ROOT).as_posix()
        if relative in SQL_STRING_ALLOWLIST:
            continue

        try:
            content = path.read_text(encoding="utf-8")
        except OSError, UnicodeDecodeError:
            continue

        for line_number, line in enumerate(content.splitlines(), start=1):
            stripped = line.strip()
            if (
                stripped.startswith("#")
                or stripped.startswith('"')
                or stripped.startswith("'")
            ):
                continue
            if SQL_INTERPOLATION.search(line) or WHERE_INTERPOLATION.search(line):
                report.add(
                    "critical",
                    "sql.string_interpolation",
                    f"backend/{relative}:{line_number}",
                    "the SQL is built by string interpolation, which is injectable",
                    "use a bound parameter (`:name` with a dict) or a "
                    "SQLAlchemy expression",
                )

    # `dangerouslySetInnerHTML` in the frontend.
    frontend_src = REPO_ROOT / "frontend" / "src"
    for path in _scan_files([frontend_src]):
        try:
            content = path.read_text(encoding="utf-8")
        except OSError, UnicodeDecodeError:
            continue
        for line_number, line in enumerate(content.splitlines(), start=1):
            if "dangerouslySetInnerHTML" in line:
                report.add(
                    "critical",
                    "xss.dangerous_html",
                    f"frontend/src/{path.relative_to(frontend_src).as_posix()}"
                    f":{line_number}",
                    "the component writes user-controlled HTML straight into the page",
                    "render the value as text, or sanitise it before it is written",
                )

    # Money in a float. `Decimal` is the money type; a `float` on a money
    # path is a rounding error waiting for a customer to find it.
    for path in _scan_files([BACKEND_ROOT / "app"]):
        if path.suffix != ".py":
            continue
        relative = path.relative_to(BACKEND_ROOT).as_posix()
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except OSError, UnicodeDecodeError, SyntaxError:
            continue

        for node in ast.walk(tree):
            if not isinstance(node, ast.AnnAssign):
                continue
            annotation = node.annotation
            if not isinstance(annotation, ast.Name):
                continue
            if annotation.id != "float":
                continue
            report.add(
                "high",
                "money.float",
                f"backend/{relative}:{node.lineno}",
                "a value is annotated as a float, and floats cannot hold money exactly",
                "use `Decimal` and a `NUMERIC` column",
            )


# --- The report ------------------------------------------------------------


def run() -> Report:
    """Run every check and return the report."""
    report = Report()

    audit_routes(report)
    scan_for_secrets(report)
    scan_for_dangerous_patterns(report)

    return report


def _print_report(report: Report) -> None:
    """Print the report for a person to read."""
    if not report.findings:
        print("Security check: no findings.")
        return

    order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    for finding in sorted(
        report.findings, key=lambda f: (order.get(f.severity, 9), f.location)
    ):
        print(f"[{finding.severity.upper()}] {finding.rule} — {finding.location}")
        print(f"    {finding.message}")
        if finding.fix:
            print(f"    fix: {finding.fix}")

    counts = report.as_dict()["counts"]
    print(
        f"\nSecurity check: {counts['critical']} critical, {counts['high']} high, "
        f"{counts['medium']} medium, {counts['low']} low."
    )


def main(argv: list[str] | None = None) -> int:
    """The script's entry point."""
    arguments = list(sys.argv[1:] if argv is None else argv)

    report = run()

    if "--json" in arguments:
        import json

        print(json.dumps(report.as_dict(), indent=2))
    else:
        _print_report(report)

    if report.blocking:
        print(
            f"\nFAILED: {len(report.blocking)} blocking finding(s). "
            "The security review is not complete until these are fixed."
        )
        return 1

    print("\nPASSED: no critical or high findings.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
