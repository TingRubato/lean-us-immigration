"""Translate the Codex GitHub App's current review receipt into a commit status."""
import json
import os
import re
import subprocess


def verdict(comments, sha):
    for comment in reversed(comments):
        if comment["user"]["id"] != 199175422:
            continue
        match = re.search(r'^<!-- codex-review-state:v1 (.*) -->$', comment["body"], re.M)
        if not match:
            continue
        try:
            review = json.loads(match[1])["code_review"]
            if not isinstance(review, dict):
                break
        except (ValueError, KeyError, TypeError):
            break
        if review.get("commit_sha") != sha or review.get("status") != "completed":
            break
        if review.get("has_any_findings") is False and review.get("has_unresolved_findings") is False:
            return "success", "Codex found no issues on this commit"
        return "failure", "Address findings and request a fresh Codex review"
    return "pending", "Waiting for Codex on this commit"


def main():
    root = "repos/" + os.environ["GITHUB_REPOSITORY"]

    def get(path):
        raw = subprocess.check_output(["gh", "api", "--paginate", "--slurp", root + path])
        return [item for page in json.loads(raw) for item in page]

    number = int(os.environ["PR"] or 0)
    for pr in get("/pulls?state=open&base=main&per_page=100"):
        if pr["draft"] or (number and pr["number"] != number):
            continue
        sha = pr["head"]["sha"]
        if os.environ.get("HEAD_SHA") and sha != os.environ["HEAD_SHA"]:
            continue
        state, description = verdict(get(f"/issues/{pr['number']}/comments?per_page=100"), sha)
        print(pr["number"], sha, state)
        subprocess.run(["gh", "api", "--silent", "-X", "POST", root + "/statuses/" + sha,
                        "-f", "context=ai-review", "-f", "state=" + state,
                        "-f", "description=" + description, "-f", "target_url=" + pr["html_url"]], check=True)


if __name__ == "__main__":
    main()
