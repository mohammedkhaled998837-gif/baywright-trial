"""Setting limits, terms and policies from a file: judged first, written only when asked."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def a_file(tmp_path: Path, name: str, header: str, *lines: str) -> Path:
    """A CSV settings file with the header the command expects."""
    path = tmp_path / name
    path.write_text(header + "\n" + "\n".join(lines) + "\n", encoding="utf-8")
    return path


def test_limits_are_judged_before_they_are_written(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    path = a_file(tmp_path, "limits.csv", "code,limit", "CUS-1,5000.00")
    shown = json.loads(invoke("--json", "partner", "import-limits", "--file", str(path)).stdout)
    assert shown["applied"] == 0
    assert shown["problems"] == 0
    shown_partner = json.loads(invoke("--json", "partner", "credit-limit", "CUS-1").stdout)
    assert shown_partner["credit_limit"] is None


def test_recording_the_limits_sets_them(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    path = a_file(tmp_path, "limits.csv", "code,limit", "CUS-1,5000.00")
    written = json.loads(
        invoke("--json", "partner", "import-limits", "--file", str(path), "--record").stdout
    )
    assert written["applied"] == 1
    shown = json.loads(invoke("--json", "partner", "credit-limit", "CUS-1").stdout)
    assert shown["credit_limit"] == "5000.00"


def test_a_blank_limit_clears_it_and_an_unknown_code_is_a_problem(
    invoke: Invoke, tmp_path: Path
) -> None:
    seed_open_order(invoke)
    invoke("partner", "credit-limit", "CUS-1", "--amount", "900.00")
    path = a_file(tmp_path, "limits.csv", "code,limit", "CUS-1,", "NOPE-1,100.00")
    printed = invoke("partner", "import-limits", "--file", str(path), "--record")
    assert printed.exit_code == 1
    assert "no partner has that code" in printed.stdout
    cleared = json.loads(invoke("--json", "partner", "credit-limit", "CUS-1").stdout)
    assert cleared["credit_limit"] is None


def test_a_limit_that_is_not_an_amount_is_a_problem(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    path = a_file(tmp_path, "limits.csv", "code,limit", "CUS-1,plenty")
    shown = json.loads(invoke("--json", "partner", "import-limits", "--file", str(path)).stdout)
    assert shown["problems"] == 1
    assert shown["rows"][0]["problem"] == "the limit is not an amount"


def test_terms_are_written_from_a_file(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    path = a_file(tmp_path, "terms.csv", "code,days", "CUS-1,30")
    written = json.loads(
        invoke("--json", "partner", "import-terms", "--file", str(path), "--record").stdout
    )
    assert written["applied"] == 1
    shown = json.loads(invoke("--json", "partner", "show", "CUS-1").stdout)
    assert shown["payment_terms_days"] == 30


def test_blank_terms_are_refused_rather_than_written_as_zero(
    invoke: Invoke, tmp_path: Path
) -> None:
    seed_open_order(invoke)
    path = a_file(tmp_path, "terms.csv", "code,days", "CUS-1,")
    shown = json.loads(invoke("--json", "partner", "import-terms", "--file", str(path)).stdout)
    assert shown["rows"][0]["problem"] == "no day count given"


def test_policies_are_written_from_a_file(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    path = a_file(tmp_path, "policies.csv", "code,rate,grace", "CUS-1,1.50,7")
    written = json.loads(
        invoke("--json", "partner", "import-policies", "--file", str(path), "--record").stdout
    )
    assert written["applied"] == 1
    shown = json.loads(invoke("--json", "partner", "late-fee", "CUS-1").stdout)
    assert shown["late_fee_rate"] == "1.50"
    assert shown["late_fee_grace_days"] == 7


def test_a_rate_of_nothing_in_the_file_is_a_problem(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    path = a_file(tmp_path, "policies.csv", "code,rate,grace", "CUS-1,0.00,0")
    shown = json.loads(invoke("--json", "partner", "import-policies", "--file", str(path)).stdout)
    assert shown["rows"][0]["problem"] == "the rate is not a percentage"


def test_a_wrong_header_is_refused(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    path = a_file(tmp_path, "limits.csv", "who,how_much", "CUS-1,10.00")
    refused = invoke("partner", "import-limits", "--file", str(path))
    assert refused.exit_code != 0
    assert "header does not match" in refused.stderr


def test_the_terms_file_reports_a_day_count_that_is_not_a_number(
    invoke: Invoke, tmp_path: Path
) -> None:
    seed_open_order(invoke)
    path = a_file(tmp_path, "terms.csv", "code,days", "CUS-1,thirty")
    shown = json.loads(invoke("--json", "partner", "import-terms", "--file", str(path)).stdout)
    assert shown["rows"][0]["problem"] == "the days are not a number"


def test_the_terms_file_reports_an_unknown_code(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    path = a_file(tmp_path, "terms.csv", "code,days", "NOPE-1,30")
    shown = json.loads(invoke("--json", "partner", "import-terms", "--file", str(path)).stdout)
    assert shown["rows"][0]["problem"] == "no partner has that code"


def test_a_policy_cleared_in_the_file_is_cleared_on_the_partner(
    invoke: Invoke, tmp_path: Path
) -> None:
    seed_open_order(invoke)
    invoke("partner", "late-fee", "CUS-1", "--rate", "2.00", "--grace", "5")
    path = a_file(tmp_path, "policies.csv", "code,rate,grace", "CUS-1,,")
    invoke("partner", "import-policies", "--file", str(path), "--record")
    shown = json.loads(invoke("--json", "partner", "late-fee", "CUS-1").stdout)
    assert shown["late_fee_rate"] is None


def test_a_grace_that_is_not_a_number_is_a_problem(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    path = a_file(tmp_path, "policies.csv", "code,rate,grace", "CUS-1,1.50,soon")
    shown = json.loads(invoke("--json", "partner", "import-policies", "--file", str(path)).stdout)
    assert shown["rows"][0]["problem"] == "the grace is not a number of days"


def test_an_unknown_code_in_a_policy_file_is_a_problem(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    path = a_file(tmp_path, "policies.csv", "code,rate,grace", "NOPE-1,1.50,0")
    shown = json.loads(invoke("--json", "partner", "import-policies", "--file", str(path)).stdout)
    assert shown["rows"][0]["problem"] == "no partner has that code"


def test_the_settings_are_printed_line_by_line(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    limits = a_file(tmp_path, "limits.csv", "code,limit", "CUS-1,500.00")
    printed = invoke("partner", "import-limits", "--file", str(limits))
    assert printed.exit_code == 0
    assert "1 of 1 lines of credit limits" in printed.stdout
    assert "500.00" in printed.stdout
    assert "run again with --record" in printed.stdout
    terms = a_file(tmp_path, "terms.csv", "code,days", "CUS-1,30")
    assert "30 days" in invoke("partner", "import-terms", "--file", str(terms)).stdout
    policies = a_file(tmp_path, "policies.csv", "code,rate,grace", "CUS-1,1.50,7")
    assert "1.50%" in invoke("partner", "import-policies", "--file", str(policies)).stdout
