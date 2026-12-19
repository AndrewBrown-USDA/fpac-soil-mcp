"""Dry-run tests for eval/databricks/run_mlflow_eval.py that need no MLflow.

These tests deliberately do not ``importorskip("mlflow")``: they must pass both with and
without the ``eval-databricks`` dependency group.
"""

from __future__ import annotations

from agent import DEFAULT_PROMPT_VERSION, available_prompt_versions, load_system_prompt
from common.dataset import load_cases
from run_mlflow_eval import run
from scorers import scorer_names


def test_default_prompt_avoids_redundant_resource_reads_and_keeps_policy() -> None:
    assert DEFAULT_PROMPT_VERSION == "v4"
    assert available_prompt_versions() == ["v1", "v2", "v3", "v4"]
    prompt = load_system_prompt()
    assert "Do not pre-read reference resources for a computation" in prompt
    assert "Use read_resource when the request needs reference data" in prompt
    assert "Use get_prompt when the request needs a guided prompt template" in prompt
    assert "fppa://regulatory-notice" not in prompt
    assert "not an official FPPA determination" in prompt
    assert "canonical lowercase selector" in prompt
    assert "not a substitution" in prompt
    assert "{{FPPA_POLICY_BLOCK}}" not in prompt
    assert "You MUST call" in prompt
    assert "You MUST call" not in load_system_prompt(force_tool_use=False)


def test_dry_run_ground_truth_needs_no_mlflow() -> None:
    result = run(["--dry-run"])

    ids = [record["expectations"]["case_id"] for record in result["records"]]
    assert len(ids) == 5
    assert ids == [case["id"] for case in load_cases(ground_truth_only=True)]
    assert result["scorer_names"] == scorer_names()


def test_dry_run_all_rows_needs_no_mlflow() -> None:
    result = run(["--dry-run", "--all"])

    assert len(result["records"]) == len(load_cases())
    assert result["scorer_names"] == scorer_names()
