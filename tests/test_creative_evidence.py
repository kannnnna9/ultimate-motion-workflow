from __future__ import annotations

import unittest

from ump_core.quality import build_review
from ump_core.repair import blocking_issue_count, repair_decision


class CreativeEvidenceRegressionTests(unittest.TestCase):
    def setUp(self):
        self.binding = {"job_id": "job-1", "rev": 3, "run_id": "run-9",
                        "artifact_sha256": "a" * 64}
        self.checks = [{"category": category, "status": "pass"}
                       for category in ("technical", "motion", "visual", "editorial")]

    def test_observed_failure_vetoes_positive_checklist(self):
        for actual in ("subject moves opposite its intended direction",
                       "object component appears detached",
                       "primary action is unreadable"):
            with self.subTest(actual=actual):
                review = build_review(self.binding, self.checks, [{
                    "shot": "S1", "time_ms": 1000, "status": "fail",
                    "severity": "major", "actual": actual,
                    "reviewer": "operator", "evidence_ref": "playback:S1",
                }])
                self.assertEqual(review["overall_status"], "fail")
                self.assertEqual(blocking_issue_count(review), 1)
                self.assertEqual(repair_decision(review, 0, True, False), "repair")

    def test_observed_uncertainty_cannot_certify_quality(self):
        review = build_review(self.binding, self.checks, [{
            "status": "pending_review", "actual": "motion direction unverified",
        }])
        self.assertEqual(review["overall_status"], "pending_review")
        self.assertEqual(repair_decision(review, 0, True, False), "pending_review")

    def test_advisory_only_category_does_not_establish_review(self):
        checks = [check for check in self.checks if check["category"] != "visual"]
        checks.append({"category": "visual", "status": "pass", "advisory": True})
        review = build_review(self.binding, checks, [])
        self.assertEqual(review["visual"]["status"], "pending_review")
        self.assertEqual(review["overall_status"], "pending_review")
        self.assertEqual(blocking_issue_count(review), 1)

    def test_intentional_stillness_with_advisory_notes_can_pass(self):
        checks = self.checks + [{"category": "motion", "status": "fail",
                                "criterion": "suggested movement", "advisory": True}]
        review = build_review(self.binding, checks, [{"status": "pass", "actual": "intentional hold"}])
        self.assertEqual(review["overall_status"], "pass")
        self.assertEqual(blocking_issue_count(review), 0)

    def test_check_and_observation_are_both_retained_without_shared_identity(self):
        checks = self.checks + [{"category": "motion", "status": "fail", "criterion": "direction"}]
        for actual in ("wrong direction", "detached component"):
            with self.subTest(actual=actual):
                review = build_review(self.binding, checks, [{"status": "fail", "actual": actual}])
                self.assertEqual(blocking_issue_count(review), 2)


if __name__ == "__main__":
    unittest.main()
