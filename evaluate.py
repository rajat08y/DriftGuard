"""30-sample evaluation harness for the DriftGuard 5-factor slop detection engine."""

import json
import os

from utils import calculate_shannon_entropy, calculate_slop_score

# ── 30-sample evaluation dataset ─────────────────────────────────────────────
# 15 authentic (high entropy, real engineering voice, fragmented structures)
# 15 slop (low entropy, repetitive, AI transition words, filler-heavy)
samples = [
    # ── Authentic Samples ─────────────────────────────────────────────────────
    {"text": "DB connection pool leak fixed by introducing a try-finally block around session creation. Let me know if you hit any issues in staging.", "label": "authentic"},
    {"text": "hotfix: resolve prod crash caused by null pointer reference in user profile service when nickname field is not present in raw payload.", "label": "authentic"},
    {"text": "Refactoring components to use state instead of direct ref references. Cleaned up old console logs and formatted with prettier.", "label": "authentic"},
    {"text": "quick hack to bypass the CORS error on localhost: changed webpack devServer headers to allow all origins temporarily.", "label": "authentic"},
    {"text": "Adding new endpoints to handle batch uploads of user avatars. Resolves ticket #422. Test coverage increased to 85% with pytest.", "label": "authentic"},
    {"text": "bumped redis client from 4.1 to 4.3 to patch CVE-2024-1234. No breaking changes in our usage. CI green.", "label": "authentic"},
    {"text": "migrated the search index from Elasticsearch 7 to OpenSearch 2.11. Had to rewrite the aggregation queries because nested bucket syntax changed.", "label": "authentic"},
    {"text": "Replaced the hand-rolled JWT validation with python-jose. Shaved 40 lines of code and fixed the expiry timezone bug that broke refresh tokens for UTC+13 users.", "label": "authentic"},
    {"text": "pr #88 broke the CSV export when locale uses comma as decimal separator. Fixed by forcing POSIX locale in the pandas to_csv call.", "label": "authentic"},
    {"text": "WIP: experimenting with connection pooling via pgbouncer. Seeing 3x throughput improvement on the read replicas. Will clean up config before merge.", "label": "authentic"},
    {"text": "removed dead feature flag check for dark_mode_v2 — it shipped 6 months ago and the flag was always true in prod.", "label": "authentic"},
    {"text": "Switched CI from GitHub Actions to Buildkite because we kept hitting the 6hr timeout on the integration test suite. Config in .buildkite/", "label": "authentic"},
    {"text": "Added rate limiter middleware (token bucket, 100 req/min per IP). Uses Redis for distributed state. Tests in tests/test_ratelimit.py.", "label": "authentic"},
    {"text": "Caught a subtle race condition in the order processing pipeline — two workers could claim the same job if the Redis SETNX expired between check and process. Added a Lua script for atomic claim.", "label": "authentic"},
    {"text": "perf: lazy-load the analytics SDK so it doesn't block first contentful paint. Moved from <head> to dynamic import after user interaction.", "label": "authentic"},

    # ── Slop Samples ──────────────────────────────────────────────────────────
    {"text": "optimize optimize optimize optimize optimize optimize optimize optimize optimize optimize optimize optimize optimize optimize optimize optimize optimize optimize optimize optimize optimize optimize optimize optimize optimize optimize optimize optimize optimize optimize", "label": "slop"},
    {"text": "Please find the status updates below. We are working to align our core competencies and leverage synergies across departments. We will optimize the pipeline, optimize the database, optimize the front-end, optimize the back-end, optimize the tests, optimize the documentation, optimize the deployment, and optimize all future deliverables.", "label": "slop"},
    {"text": "Furthermore, it is important to note that we should align our strategies. Consequently, we need to leverage our assets. In addition, we must ensure synergy. Moreover, we should optimize our outputs. Therefore, we will implement this change. As a result, we will maximize efficiency. On the other hand, we must proceed cautiously.", "label": "slop"},
    {"text": "Delve deep into the paradigm of development. This is a comprehensive solution. It is vital to understand that we need to execute the process. We will optimize the resources, optimize the workflows, optimize the systems, optimize the structures, optimize the patterns, optimize the practices, and optimize the overall output of our team.", "label": "slop"},
    {"text": "In order to streamline our operations and maximize productivity, we have decided to initiate a series of optimization tasks. These tasks will optimize database queries, optimize api endpoints, optimize frontend styling, optimize test suites, optimize build times, optimize documentation files, and optimize containerized environments.", "label": "slop"},
    {"text": "This pull request introduces a comprehensive solution that leverages cutting-edge technologies to deliver a holistic approach to our development workflow. Furthermore, it streamlines the process going forward and ensures maximum productivity across all teams and stakeholders.", "label": "slop"},
    {"text": "It is important to note that this change represents a paradigm shift in how we approach our core competencies. Consequently, we must delve into the implications and moreover ensure that our comprehensive solution aligns with our strategic objectives going forward.", "label": "slop"},
    {"text": "We are excited to announce that we have implemented a robust and scalable solution. Furthermore, this comprehensive approach leverages synergies across multiple departments. In addition, it streamlines operations. Moreover, it maximizes productivity. Consequently, this will drive significant value going forward.", "label": "slop"},
    {"text": "This update optimizes the codebase. Furthermore, we have streamlined the deployment pipeline. Moreover, we have leveraged our core competencies to ensure maximum efficiency. In addition, our holistic approach will optimize all future deliverables. Consequently, the team will benefit from increased productivity.", "label": "slop"},
    {"text": "The purpose of this change is to delve into the existing architecture and implement a comprehensive solution. It is important to note that we should leverage synergies. Furthermore, our holistic approach will streamline operations and maximize productivity across all teams.", "label": "slop"},
    {"text": "Updated the documentation to reflect our new comprehensive solution. Furthermore, this paradigm shift optimizes how we leverage our core competencies. Moreover, it streamlines operations going forward. Consequently, all stakeholders will benefit.", "label": "slop"},
    {"text": "This is a game-changing update. We have leveraged cutting-edge technology to build a comprehensive solution. Furthermore, our holistic approach ensures we streamline operations. Moreover, we have optimized every aspect of the development pipeline to maximize productivity.", "label": "slop"},
    {"text": "In today's fast-paced environment, it is crucial that we optimize our processes. Furthermore, we need to leverage synergies and align our core competencies. Moreover, our comprehensive solution will streamline operations. Consequently, we will maximize productivity going forward.", "label": "slop"},
    {"text": "This commit delivers a robust, scalable, enterprise-grade solution. It leverages industry best practices and optimizes for maximum throughput. Furthermore, it streamlines the CI/CD pipeline. Moreover, it ensures alignment with our strategic vision going forward.", "label": "slop"},
    {"text": "We have taken a holistic approach to refactoring the codebase. Consequently, the new architecture leverages synergies across modules. Furthermore, it is important to note that we have streamlined the deployment process. In addition, we have optimized all core competencies.", "label": "slop"},
]

def run_evaluation():
    tp = 0  # True Positive: actual slop, predicted slop
    fp = 0  # False Positive: actual authentic, predicted slop
    tn = 0  # True Negative: actual authentic, predicted authentic
    fn = 0  # False Negative: actual slop, predicted authentic

    detailed_results = []

    for sample in samples:
        text = sample["text"]
        actual = sample["label"]

        entropy = calculate_shannon_entropy(text)
        metrics = calculate_slop_score(text)
        prediction = "slop" if metrics["is_slop"] else "authentic"

        if actual == "slop" and prediction == "slop":
            tp += 1
        elif actual == "authentic" and prediction == "slop":
            fp += 1
        elif actual == "authentic" and prediction == "authentic":
            tn += 1
        elif actual == "slop" and prediction == "authentic":
            fn += 1

        detailed_results.append({
            "text": text[:80] + "...",
            "actual": actual,
            "entropy": round(entropy, 4),
            "compression": round(metrics["compression"], 4),
            "ttr": round(metrics["type_token_ratio"], 4),
            "filler_count": metrics["filler_count"],
            "predicted": prediction,
            "correct": actual == prediction,
        })

    total = len(samples)
    accuracy = (tp + tn) / total
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0

    results = {
        "macro_metrics": {
            "true_positives": tp,
            "false_positives": fp,
            "true_negatives": tn,
            "false_negatives": fn,
            "accuracy": accuracy,
            "precision": precision,
            "recall": recall,
            "f1_score": f1,
            "total_samples": total,
        },
        "detailed_results": detailed_results
    }

    # Save to evaluation_results.json
    output_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "evaluation_results.json")
    with open(output_path, "w") as f:
        json.dump(results, f, indent=2)

    from rich.console import Console
    console = Console()
    console.print(f"Evaluation complete. Results saved to {output_path}")
    console.print(f"Total samples: {total}")
    console.print(f"Metrics: TP={tp}, FP={fp}, TN={tn}, FN={fn}")
    console.print(f"Accuracy: {accuracy:.2%}, Precision: {precision:.2%}, Recall: {recall:.2%}, F1: {f1:.2%}")

    # Print misclassifications
    misses = [r for r in detailed_results if not r["correct"]]
    if misses:
        console.print(f"\n[yellow][WARN] Misclassifications ({len(misses)}):[/yellow]")
        for r in misses:
            console.print(f"  [{r['actual']} → {r['predicted']}] {r['text']}")
    else:
        console.print("\n[green][OK] Perfect classification — 0 errors![/green]")

if __name__ == "__main__":
    run_evaluation()
