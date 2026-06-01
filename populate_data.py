import httpx
import os
import subprocess

B = "http://127.0.0.1:8000"

print("Populating webhook data...")

prs = [
    {
        "action": "opened",
        "pull_request": {
            "number": 101,
            "body": "Fixed the race condition in the auth token refresh cycle. Added a mutex lock and bumped the timeout from 2s to 5s. Resolves #88.",
            "diff_url": f"{B}/mock-diff/human",
            "user": {"login": "alice_dev"}
        },
        "repository": {"full_name": "acme/api"}
    },
    {
        "action": "opened",
        "pull_request": {
            "number": 102,
            "body": "Refactored payment gateway module. Replaced callback hell with async/await. Dead code pruned. Tests pass.",
            "diff_url": f"{B}/mock-diff/human",
            "user": {"login": "bob_eng"}
        },
        "repository": {"full_name": "acme/payments"}
    },
    {
        "action": "opened",
        "pull_request": {
            "number": 103,
            "body": "Furthermore it is important to note that we should leverage our synergies. Consequently we need to optimize our holistic approach. Moreover we should align our core competencies. In addition we must ensure a paradigm shift toward optimization.",
            "diff_url": f"{B}/mock-diff/slop",
            "user": {"login": "bot_writer"}
        },
        "repository": {"full_name": "acme/frontend"}
    },
    {
        "action": "opened",
        "pull_request": {
            "number": 104,
            "body": "hotfix: prod crash on null user.nickname — added guard before profile render. Cherry-pick from staging.",
            "diff_url": f"{B}/mock-diff/human",
            "user": {"login": "carol_sre"}
        },
        "repository": {"full_name": "acme/api"}
    }
]

for idx, pr in enumerate(prs):
    resp = httpx.post(f"{B}/webhook", json=pr, headers={"X-GitHub-Event": "pull_request"})
    print(f"PR {idx+1} status: {resp.status_code}")

slack_msgs = [
    {"type": "message", "text": "PR #44 is blocking the deploy — traced it to the async queue flush timing. I will revert the chunk size change tonight.", "user": "U_carol"},
    {"type": "message", "text": "Team please note that we need to leverage our synergies to optimize the holistic paradigm. Consequently we must moreover delve into comprehensive solution sets for our core deliverable outputs going forward.", "user": "U_marketing_bot"},
    {"type": "message", "text": "Merged the DB migration — ran it on staging, 0 errors. Prod deploy window is 10pm UTC.", "user": "U_devops"}
]

for idx, msg in enumerate(slack_msgs):
    resp = httpx.post(f"{B}/slack-webhook", json=msg)
    print(f"Slack message {idx+1} status: {resp.status_code}")

print("Running docs scanner...")
subprocess.run(["python", "docs_scanner.py", "--target", "."], check=True)

print("Running evaluate.py...")
subprocess.run(["python", "evaluate.py"], check=True)

print("Data population complete!")
