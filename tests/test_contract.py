import json
from functools import lru_cache
from pathlib import Path
from urllib.request import urlopen

import pytest
from gltest.direct import VMContext, create_address, deploy_contract


CONTRACT = Path(__file__).resolve().parents[1] / "contracts/upgrade_behavior_review.py"
URL = (
    "https://raw.githubusercontent.com/kubernetes/website/a6b9d383dfe5cba5d846d3f05475c6cc25f3d2d7/"
    "content/en/docs/reference/using-api/deprecation-guide.md"
)
PDB_CITE = (
    "an empty `spec.selector` (`{}`) written to a `policy/v1` PodDisruptionBudget selects all\n"
    "    pods in the namespace (in `policy/v1beta1` an empty `spec.selector` selected no pods)."
)
APF_CITE = (
    "The PriorityLevelConfiguration `spec.limited.nominalConcurrencyShares` field "
    "only defaults to 30 when unspecified, and an explicit value of 0 is not changed to 30."
)
PLAN_CONFLICT = "Move the PodDisruptionBudget to policy/v1 and keep spec.selector: {} to continue selecting no pods."
PLAN_ADDRESSES = "Change the API to v1 and test omitted shares default to 30 while explicit zero stays zero."


@lru_cache
def guide():
    with urlopen(URL, timeout=20) as response:
        return response.read().decode("utf-8")


@pytest.fixture
def env():
    vm = VMContext()
    vm.sender = create_address("upgrade reviewer")
    vm.check_pickling = True
    with vm.activate():
        yield vm, deploy_contract(CONTRACT, vm, sdk_version="v0.2.16")


def sources(vm, text=None):
    vm.mock_web("kubernetes/website/", {"status": 200, "body": guide() if text is None else text})


def model(vm, outcome, guide_quote, plan_quote):
    model_result = json.dumps({"outcome": outcome, "guide_quote": guide_quote, "plan_quote": plan_quote})
    vm.mock_llm("UpgradeBehaviorReview rubric", json.dumps(model_result))


@pytest.mark.parametrize(
    ("profile", "plan", "outcome", "citation", "plan_quote"),
    [
        ("pdb-selector", PLAN_CONFLICT, "CONFLICT", PDB_CITE, PLAN_CONFLICT),
        ("apf-zero-shares", PLAN_ADDRESSES, "ADDRESSES_BEHAVIOR", APF_CITE, PLAN_ADDRESSES),
        ("pdb-selector", "Switch the PodDisruptionBudget to policy/v1 and rerun code lint.", "NEEDS_DETAIL", PDB_CITE, ""),
    ],
)
def test_real_guide_and_citations(env, profile, plan, outcome, citation, plan_quote):
    vm, contract = env
    sources(vm)
    model(vm, outcome, citation, plan_quote)
    key = contract.review_plan(profile, plan)
    assert vm.run_validator()
    report = json.loads(contract.get_report(key))
    assert report["outcome"] == outcome
    assert report["guide_quote"] in report["evidence"]["guide_excerpt"]
    assert report["plan_quote"] == plan_quote
    assert report["evidence"]["guide_url"].startswith("https://github.com/kubernetes/website/blob/")
    assert contract.review_plan(profile, plan) == key


def test_altered_guide_and_invented_quote_are_rejected(env):
    vm, contract = env
    sources(vm, guide().replace("an explicit value of 0", "an explicit value of 1"))
    with vm.expect_revert("pinned Kubernetes guide"):
        contract.review_plan("apf-zero-shares", PLAN_ADDRESSES)
    vm.clear_mocks()
    sources(vm)
    model(vm, "ADDRESSES_BEHAVIOR", "nominalConcurrencyShares defaults to 30 for an explicit value of 0.", PLAN_ADDRESSES)
    with vm.expect_revert("evidence-backed classification"):
        contract.review_plan("apf-zero-shares", PLAN_ADDRESSES)


def test_validator_rejects_different_outcome(env):
    vm, contract = env
    sources(vm)
    model(vm, "CONFLICT", PDB_CITE, PLAN_CONFLICT)
    contract.review_plan("pdb-selector", PLAN_CONFLICT)
    vm.clear_mocks()
    sources(vm)
    model(vm, "NEEDS_DETAIL", PDB_CITE, "")
    assert not vm.run_validator()
