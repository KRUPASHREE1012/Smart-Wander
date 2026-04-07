"""State persistence via GitHub PR labels."""

from github_client import get_repo

LABEL_PREFIX = "pr-review:"

LABEL_COLORS = {
    "running": "0075ca",
    "qa": "e4e669",
    "rejected": "d93f0b",
}


def _ensure_label_exists(repo, name, color="ededed"):
    try:
        repo.get_label(name)
    except Exception:
        repo.create_label(name, color)


def _get_review_labels(pr):
    return [label.name for label in pr.get_labels() if label.name.startswith(LABEL_PREFIX)]


def _remove_labels_with_prefix(pr, prefix):
    for name in _get_review_labels(pr):
        if name.startswith(prefix):
            try:
                pr.remove_from_labels(name)
            except Exception:
                pass


def init_db():
    """Compatibility no-op; labels are created on demand."""


def get_state(pr):
    labels = _get_review_labels(pr)

    last_step = 0
    status = "running"

    for name in labels:
        key = name[len(LABEL_PREFIX) :]
        if key.startswith("step="):
            try:
                last_step = int(key.split("=", 1)[1])
            except ValueError:
                pass
        elif key.startswith("status="):
            status = key.split("=", 1)[1]

    return last_step, status


def update_state(pr, step, status="running"):
    repo = get_repo()

    _remove_labels_with_prefix(pr, LABEL_PREFIX + "step=")
    _remove_labels_with_prefix(pr, LABEL_PREFIX + "status=")

    step_label = f"{LABEL_PREFIX}step={step}"
    status_label = f"{LABEL_PREFIX}status={status}"
    color = LABEL_COLORS.get(status, "ededed")

    _ensure_label_exists(repo, step_label, "0075ca")
    _ensure_label_exists(repo, status_label, color)

    pr.add_to_labels(step_label, status_label)
