from llm_client import call_llm


def run(diff):
    flags = []

    checks = [
        ("print(", "[DEBUG] print() statement detected"),
        ("console.log", "[DEBUG] console.log statement detected"),
        ("TODO", "[WARN] Unresolved TODO"),
        ("FIXME", "[WARN] Unresolved FIXME"),
        ("password", "[CRITICAL] Possible hardcoded credential"),
        ("secret", "[CRITICAL] Possible hardcoded secret"),
        ("token", "[WARN] Hardcoded token reference"),
    ]

    lowered = diff.lower()
    for pattern, message in checks:
        if pattern.lower() in lowered:
            flags.append(message)

    prompt = f"""Check this diff for policy issues. Reply with max 3 bullet points.
Each bullet: one short phrase only (under 10 words). No sentences. No explanations.
Topics: security, naming, missing tests, docs.
If nothing notable, reply with exactly: No issues found.

DIFF:
{diff[:3000]}"""

    llm_out = call_llm(prompt, system_prompt="You are a static analysis tool. Be terse.")
    llm_lines = []
    for line in llm_out.strip().splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped[0] in "-*":
            llm_lines.append(stripped)
            continue
        if stripped[0].isdigit() and "." in stripped[:3]:
            llm_lines.append(stripped)

    llm_section = "\n".join(llm_lines[:3]) if llm_lines else llm_out.strip().splitlines()[0]

    if flags:
        return "\n".join(flags) + "\n" + llm_section
    return llm_section
