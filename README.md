# Upgrade Behavior Review

An evidence-backed review for Kubernetes migration plans. It focuses on two documented cases where changing the API version can change the meaning of an existing configuration.

| Profile | Upgrade change reviewed |
| --- | --- |
| `pdb-selector` | In `policy/v1`, an explicit empty PodDisruptionBudget selector selects all pods in the namespace. In `policy/v1beta1`, an empty selector selected none. An unset selector selects none in either version. |
| `apf-zero-shares` | In the stable API, an omitted `nominalConcurrencyShares` field defaults to 30. An explicit zero remains zero. Kubernetes v1.32 stopped serving the v1beta3 flow-control API. |

## How it works

Each GenLayer validator independently downloads the pinned Kubernetes migration guide, verifies the full SHA-256 and extracts the profile's section. For the interpretation step, each validator evaluates the plan and supplies a constrained outcome. A report requires a literal quote from the upstream guide covering the documented behavior. Positive and conflicting findings also require a literal quote from the plan. Validators check the leader's citations and independently compare the outcome. Their literal citations can differ.

Outcomes are `ADDRESSES_BEHAVIOR`, `CONFLICT` or `NEEDS_DETAIL`. The report includes the plan, both quotes when applicable, the guide revision, direct line link and fingerprints. It is useful as a review record for the specific behavior under discussion. Teams should check their actual rendered manifests and cluster behavior as part of upgrade validation. Submitted plan text is public on-chain. Use a short generic plan excerpt without internal details.

## Deploy and try in GenLayer Studio

1. Upload `contracts/upgrade_behavior_review.py` in [GenLayer Studio](https://studio.genlayer.com/) and deploy with an empty constructor.
2. Call `get_profiles()` to see the two review profiles.
3. To review the PodDisruptionBudget behavior, call `review_plan` with profile `pdb-selector` and a plan statement. A focused test input is `Move the PodDisruptionBudget to policy/v1 and keep spec.selector: {} to continue selecting no pods.` The expected outcome is `CONFLICT`.
4. For the flow-control profile, pass `apf-zero-shares` and `Change the API to v1 and test omitted shares default to 30 while explicit zero stays zero.` The expected outcome is `ADDRESSES_BEHAVIOR`.
5. Read `get_report(report_id)` and follow the upstream line link. Missing or malformed report IDs return an empty string. Plans must be 30–2,400 UTF-8 bytes.

The plan samples demonstrate the official migration rules. They are test inputs and do not describe a real team's deployment.

## Reproduce the checks

Use Python 3.12 in a virtual environment.

```sh
python -m pip install -r requirements.txt
genvm-lint check contracts/upgrade_behavior_review.py
python -m pytest tests -q
```

The tests fetch the pinned upstream guide, run real guide-byte verification and use simulated model outputs to exercise all three classifications. They also check rejection of altered evidence, invented citations and validator disagreement.

## Sources

- [Official Kubernetes deprecated API migration guide](https://kubernetes.io/docs/reference/using-api/deprecation-guide/)
- [Pinned guide at the reviewed upstream commit](https://github.com/kubernetes/website/blob/a6b9d383dfe5cba5d846d3f05475c6cc25f3d2d7/content/en/docs/reference/using-api/deprecation-guide.md)
- [Kubernetes v1.32 release notes](https://kubernetes.io/blog/2024/12/11/kubernetes-v1-32-release/)
- [GenLayer Equivalence Principle](https://docs.genlayer.com/developers/intelligent-contracts/equivalence-principle)
