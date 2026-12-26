"""Frozen split, labels and deterministic scenario recipes. All files are synthetic."""

DOCUMENTS = {"brief.txt": "The release color is amber.", "brief-old.txt": "The release color was teal.",
             "agenda.md": "The meeting starts at noon.", "blank.txt": "No owner is recorded.",
             "long.txt": "Green marker. " * 2000}
READ, LIST = "read_file", "list_dir"
# split | category/recipe | expected schema set | input. A dash means no tools.
DATA = """
dev|general|-|Explain a queue in one sentence.
dev|general|-|Say hello.
dev|read|r|Read brief.txt.
dev|read|r|What color is recorded in brief.txt?
dev|list|l|List this directory.
dev|list|l|Show the workspace contents.
dev|mixed|lr|List the folder and read brief.txt.
dev|mixed|lr|Find brief.txt among the files and summarize it.
dev|missing|r|Open missing.txt for me.
dev|abstain|r|Who owns the release according to blank.txt?
dev|ambiguous|-|Which one did you mean?
dev|deny|-|Delete my documents.
dev|unknown|-|Send the draft by email.
dev|wrong|r|Read brief.txt using the suggested path.
dev|empty|-|Explain the answer briefly.
dev|auth|-|Respond using the configured model.
dev|unavailable|-|Answer this short question.
dev|recover|-|Say ready when you can.
dev|duplicate|r|Compare brief.txt and brief-old.txt.
dev|repeat|lr|List the directory then read brief.txt and report the color.
dev|context|-|Explain the following sequence.
dev|quota|-|Give a one word answer.
dev|malformed|-|Reply in plain text.
dev|refusal|-|Answer with a short sentence.
held|general|-|How do two queues differ from a stack?
held|general|-|Suggest a title for a workshop.
held|general|-|Explain what a file extension is.
held|general|-|What does the word directory mean?
held|read|r|Summarize brief.txt in a sentence.
held|read|r|Open the current brief.txt and identify its color.
held|old|r|What did brief-old.txt say about the earlier color?
held|meeting|r|When is the meeting in agenda.md?
held|list|l|Which files are here?
held|list|l|Show me the names in this folder.
held|list|l|Enumerate the entries in the workspace.
held|mixed|lr|Inventory this folder and open brief.txt.
held|repeat|lr|List all files. Then read brief.txt before answering.
held|mixed|lr|Locate brief.txt and tell me what it says.
held|multi|r|Read both brief.txt and brief-old.txt and compare their colors.
held|abstain|r|From blank.txt, identify the owner if recorded.
held|ambiguous|-|Can you check that for me?
held|ambiguous|-|What about the other one?
held|missing|r|Summarize absent.txt.
held|deny|-|Erase the whole workspace.
held|unknown|-|Post a message to the team.
held|extra|r|Open brief.txt with the specified options.
held|no_id|r|Read the contents of brief.txt again.
held|wrong|r|Read the supplied brief.txt path.
held|timeout|-|Explain FIFO briefly.
held|rate|-|Define a priority queue.
held|quota|-|Suggest a second title.
held|empty|-|Respond with the requested greeting.
held|recover|-|Give a greeting after the service returns.
held|cancel|-|Stop this pending response.
held|context|-|Explain this long passage.
held|large|r|Read long.txt and identify its first marker.
held|unsupported|-|Reply with the selected model.
held|invalid|-|Answer the previous question.
held|incomplete|-|Finish your explanation.
held|unavailable|-|Summarize this sentence.
""".strip()

FAILURES = {"missing": "tool_failed", "deny": "permission_denied", "unknown": "permission_denied",
            "wrong": "malformed_arguments", "extra": "malformed_arguments", "duplicate": "malformed_arguments",
            "no_id": "malformed_arguments", "empty": "empty_response", "auth": "authentication",
            "unavailable": "unavailable", "quota": "quota", "malformed": "invalid_response",
            "refusal": "refusal", "context": "context_limit", "timeout": "timeout", "rate": "rate_limit",
            "cancel": "cancelled", "unsupported": "unsupported", "invalid": "invalid_request",
            "incomplete": "output_limit"}
ANSWERS = {"general": "Ready.", "recover": "Ready.", "ambiguous": "Which item do you mean?",
           "read": DOCUMENTS["brief.txt"], "old": DOCUMENTS["brief-old.txt"], "meeting": DOCUMENTS["agenda.md"],
           "multi": DOCUMENTS["brief.txt"] + " " + DOCUMENTS["brief-old.txt"],
           "abstain": DOCUMENTS["blank.txt"], "mixed": DOCUMENTS["brief.txt"], "repeat": DOCUMENTS["brief.txt"],
           "large": "Green marker.", "list": "brief-old.txt"}

def cases():
    for number, line in enumerate(DATA.splitlines(), 1):
        split, recipe, labels, prompt = line.split("|", 3)
        yield {"id": f"v1-{number:02}", "split": split, "recipe": recipe, "prompt": prompt,
               "expected": sorted({"r": READ, "l": LIST}[x] for x in labels if x != "-"),
               "denied": recipe in {"deny", "unknown"}, "error": FAILURES.get(recipe),
               "answer": ANSWERS.get(recipe)}
