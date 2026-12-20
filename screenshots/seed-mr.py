# SPDX-FileCopyrightText: 2026 Erich Seifert <dev@erichseifert.de>
# SPDX-License-Identifier: CC-BY-SA-4.0
"""Lin's merge request !1 with branch protection, reviews, a second
version of its first change, briefs, and checks. Needs SLATH_URL, SECRETS,
and WORK, and runs after seed-repo.sh and seed-stack.sh."""

import json
import os
import subprocess
import sys
import urllib.error
import urllib.request

URL = os.environ["SLATH_URL"]
SECRETS = os.environ["SECRETS"]
LIN = os.path.join(os.environ["WORK"], "lin")
API = f"{URL}/api/v1/repos/acme/storefront"


def call(user, method, path, body=None):
    with open(os.path.join(SECRETS, f"{user}-token")) as f:
        token = f.read().strip()
    req = urllib.request.Request(
        API + path,
        method=method,
        data=None if body is None else json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req) as r:
            raw = r.read()
            return json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        sys.exit(f"{method} {path}: {e.code} {e.read().decode()[:800]}")


def jj(*args):
    subprocess.run(
        ["jj", "--quiet", "--config", "user.name=Lin Okafor",
         "--config", "user.email=lin@sandbox.invalid", *args],
        cwd=LIN, check=True, env={**os.environ, "JJ_CONFIG": "/dev/null"},
    )


call("ada-screenshots", "POST", "/protections", {
    "pattern": "main",
    "require_mr": True,
    "required_approvals": 1,
    "require_owners": True,
    "required_status_contexts": ["ci/test", "ci/web"],
    "status_applies_to": {"ci/web": {"projects": ["web"]}},
    "dismiss_stale_approvals": True,
    "block_force_push": True,
    "fact_rules": ["dependencies"],
})

n = call("lin", "POST", "/merge-requests", {
    "title": "Coupon codes at checkout",
    "source_branch": "coupons",
    "description": "Customers can enter one coupon code per cart. The API checks it when "
                   "it's applied and again at checkout; the cart shows why a code was refused.",
    "reviewers": ["sam", "noor"],
})["number"]
first = call("lin", "GET", f"/merge-requests/{n}/stack")["entries"][0]["change_id"]

# Noor asks about the migration; Lin answers with a second version of the
# first change, which leaves the other two unchanged.
call("noor", "POST", f"/merge-requests/{n}/threads", {
    "path": "services/api/migrations/0003_coupons.sql",
    "line_start": 4, "line_end": 4,
    "body": "Checkout looks coupons up by expiry too. Could this get an index on `expires_at`?",
})
jj("edit", first)
with open(os.path.join(LIN, "services/api/migrations/0003_coupons.sql"), "a") as f:
    f.write("CREATE INDEX coupons_expires_at ON coupons (expires_at);\n")
jj("new", "coupons")
jj("git", "push", "-b", "coupons")

stack = call("lin", "GET", f"/merge-requests/{n}/stack")
if stack["revision"] != 2:
    sys.exit(f"expected revision 2, got {stack['revision']}")
changes = [e["change_id"][:8] for e in stack["entries"]]
# CI passed on the commits it has finished; the first change's new version
# is still being tested.
for i, e in enumerate(stack["entries"]):
    for ctx, desc in [("ci/test", "212 tests passed"), ("ci/web", "48 tests passed")]:
        running = i == 0 and ctx == "ci/test"
        call("sam", "POST", f"/statuses/{e['commit_oid']}", {
            "context": ctx,
            "state": "pending" if running else "success",
            "description": "Running 212 tests" if running else desc,
        })

call("lin", "POST", f"/merge-requests/{n}/changes/{changes[0]}/briefs", {
    "schema": "slath-brief/2",
    "items": [
        {"kind": "motivation", "text": "Marketing wants coupon codes for the spring sale."},
        {"kind": "effect", "text": "A cart can carry one coupon code",
         "before": "Carts have no discounts", "after": "PUT /cart/{id}/coupon applies a code",
         "anchors": [{"path": "services/api/src/coupons.rs"},
                     {"path": "services/api/migrations/0003_coupons.sql"}]},
        {"kind": "risk", "text": "The migration adds a column to carts; old code ignores it.",
         "anchors": [{"path": "services/api/migrations/0004_cart_coupons.sql", "start": 1, "end": 1}]},
        {"kind": "verification", "text": "Added tests for expired and unknown codes; ran the suite."},
    ],
})
call("lin", "POST", f"/merge-requests/{n}/changes/{changes[1]}/briefs", {
    "schema": "slath-brief/2",
    "items": [
        {"kind": "effect", "text": "The cart has a coupon field that shows why a code was refused",
         "anchors": [{"path": "apps/web/src/cart/CouponField.tsx"}]},
        {"kind": "rollout", "text": "Deploy the API first: the field calls its new endpoint."},
        {"kind": "gap", "text": "The field isn't translated yet."},
    ],
})

call("noor", "POST", f"/merge-requests/{n}/reviews",
     {"verdict": "approve", "change": changes[0], "body": "Thanks for the index."})
call("sam", "POST", f"/merge-requests/{n}/reviews", {"verdict": "approve", "change": changes[2]})
