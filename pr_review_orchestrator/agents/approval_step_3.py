from approval import check_approval
from db import get_state, update_state

STEP = 3


def run(pr):
    last_step, status = get_state(pr)
    decision, user = check_approval(pr.number, STEP)

    if decision == "approved":
        update_state(pr, STEP, "running")
        return True, f"Approved by {user}"

    if decision == "rejected":
        update_state(pr, STEP, "rejected")
        return False, f"Rejected by {user}"

    if status == "rejected":
        return False, "PR already rejected"

    if last_step >= STEP:
        return True, "Already approved"

    return False, (
        "Waiting for approval\n\n"
        "Comment `/approve-step 3` to continue\n"
        "Comment `/reject-step 3` to halt"
    )
