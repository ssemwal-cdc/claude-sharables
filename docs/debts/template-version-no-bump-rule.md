# The version bump check ignores the dashboard template

**What.** A change to a dashboard asset can pass the version bump check with `TEMPLATE_VERSION` unchanged. The check only requires the skill version to move. Today `TEMPLATE_VERSION` is v24 for NetSuite and v26 for Procore.

**Where.** `scripts/check_version_bump.py`, `run()`. It has no rule for the template. `TEMPLATE_VERSION` lives in each `plugins/*/skills/*/assets/publish_dashboard.py`, read by `SCRIPT_TPL_VER` in `scripts/shared_blocks.py`.

**Decision.** D88, the version bump is a check, not a habit.

**Retire.** A change to `dashboard.css`, `dashboard.js` or `dashboard_template.html` with `TEMPLATE_VERSION` unchanged fails the check. Its case is in `scripts/test_check_version_bump.py`.
