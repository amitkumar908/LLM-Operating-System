"""Lexical intent selection over the tools the current registry and permission policy allow."""

import re
from dataclasses import dataclass

from nanobot.permissions.policy import TOOL_CAPABILITIES, C, Decision, decide

# Split instructions at sentence boundaries, preserving extensions and paths.
BOUNDARIES = re.compile(r"[.!?](?=\s|$)|[;\n]|\b(?:but|instead)\b", re.I)
CLAUSES = re.compile(r"\b(?:then|phir)\b|\band (?=(?:create|rename|delete|write|open|read)\b)", re.I)
NEGATED = re.compile(r"\b(?:do not|don't|not|never|without|avoid|except|no need to|mat|nahi[n]? padh\w*)\b", re.I)
OTHER_ACTION = re.compile(r"\b(?:rename|move|delete|email|send|post|upload|erase|create|write|save|overwrite|append|banao)\b", re.I)
EXAMPLE = re.compile(r"\b(?:example|for instance|e\.g\.|hypothetical|suppose|misaal|such as|how (?:do|can|would) I|how to)\b", re.I)
AMBIGUOUS = re.compile(r"\b(?:which (?:one|copy|version).{0,25}(?:mean|use)|not sure which|haven't said which|(?:two|several|multiple) (?:copies|versions)|either .+ or )", re.I)
SOURCE = re.compile(r"""[\x60"']([^\x60"'\n]+\.[a-zA-Z0-9]+)[\x60"']|(?<![\w./\\-])((?:[\w.-]+[/\\])*[\w-]+\.(?:txt|md|csv|json|log|py|ya?ml|toml))\b""", re.I)
PATH = re.compile(r"\b[\w-]+\.(?:txt|md|csv|json|log|py|ya?ml|toml)\b", re.I)
DOCUMENT = re.compile(r"\b(?:documents?|files?|notes?|reports?|briefs?|logs?|manifest)\b", re.I)
READ_ACTION = re.compile(r"\b(?:read|open|skim|summar(?:i[sz]e|y)|quote|inspect|compare|according to|extract|check|chek|padh\w*|padho|dekh\w*|bata\w*|mutabik)\b", re.I)
FACT = re.compile(r"\b(?:does|did|what|when|who|whose|which|how (?:many|much)|identify|tell me|from|recorded|kya|kaun\w*|kis\w*|kab)\b", re.I)
LOCATION = re.compile(r"\b(?:director(?:y|ies)|folders?|subfolders?|workspace|files?|filenames?|entries)\b", re.I)
DISCOVERY = re.compile(r"\b(?:list|listing|inventory|enumerate|find|locate|names|filenames|entries|tree|dh(?:oo|u)n[d]?h?\w*|khoj\w*|dikh\w*|dekho)\b|\b(?:which|what) (?:files|subfolders|folders)\b|\bkaun\s*si\s+files?\b", re.I)
LOCATE = re.compile(r"\b(?:locate|find|dh(?:oo|u)n[d]?h?\w*|khoj\w*)\b", re.I)
CONTAINER = re.compile(r"\b(?:directories|directory|folders?|workspace)\b", re.I)
CONTENTS = re.compile(r"\b(?:contents|inside|andar)\b", re.I)
GENERIC = re.compile(r"\b(?:definition of|in general|what does .{0,40} mean|explain what|file extension is)\b", re.I)
STATUS = re.compile(r"\b(?:connector|integration)\s+(?:health|status)\b|\bstatus of (?:the )?(?:connector|integration)\b", re.I)


SOURCE_QUESTION = re.compile(
    r"\b(?:from|in|inside|using|of|per|within)\s+(?:the\s+)?file\b"
    r"|\bfile\s+(?:say|state|assign|report|specif|record|contain|mention|mein|me\b|ke mutabik)"
    r"|\bwhat (?:it|the (?:file|document)) says\b", re.I)
EXTRACT_FACT = re.compile(r"\b(?:get|give|tell|report|identify|calculate|check)\b.+\b(?:from|frm|in|inside|using)\s+file\b"
                          r"|\b(?:who|what|which|when)\b.{0,48}\b(?:signed|wrote|authored|recorded|printed|written)\b", re.I)
FOLLOWUP = re.compile(r"\b(?:what it says|what .+|summary|content[s]?|usko|isko)\b", re.I)
REFERENCE = re.compile(r"\b(?:in|inside|within)\s+file\b", re.I)
VERIFY_REFERENCE = re.compile(r"^(?:is|was|can you (?:check|verify))\s+(?:it|that)\b", re.I)
NAMING = re.compile(r"\b(?:file\s*name|name)\b.{0,28}\b(?:sounds?|good|better|nicer|appropriate|suggestion)\b"
                    r"|\b(?:good|better|nicer|appropriate|possible)\s+(?:file\s*name|name)\b", re.I)


def positive_clauses(prompt):
    for sentence in BOUNDARIES.split(prompt):
        if EXAMPLE.search(sentence) or re.search(r"\b(?:mat|nahi[n]?|neither)\b", sentence, re.I):
            continue
        # A coordinated instruction can share its negation. Only an explicit contrast or new
        # sentence starts a new grant after it. Keep any independent positive prefix.
        positive = NEGATED.split(sentence, maxsplit=1)[0]
        yield from CLAUSES.split(positive)


def requests(prompt):
    """Return offered operations and specifically requested paths with original spelling."""
    found, sources, active = set(), [], []
    prompt = prompt.replace("’", "'")
    if AMBIGUOUS.search(prompt):
        return found, sources, ""
    located, discovery_pending = [], False
    clauses = list(positive_clauses(prompt))
    for index, part in enumerate(clauses):
        clause = part.strip(" ,")
        if not clause or OTHER_ACTION.search(clause) or GENERIC.search(clause) or EXAMPLE.search(part) or NAMING.search(clause):
            continue
        paths = [a or b for a, b in SOURCE.findall(clause)]
        if len(paths) > 1 and re.search(r"\bor\b", clause, re.I):
            continue
        intent = SOURCE.sub("file", clause).casefold()
        location = LOCATION.search(intent)
        discover = (intent in {"ls", "dir"} or (DISCOVERY.search(intent) and LOCATION.search(SOURCE.sub("", clause)))
                    or (LOCATE.search(intent) and (paths or DOCUMENT.search(intent)))
                    or (CONTAINER.search(intent) and CONTENTS.search(intent)))
        if discover:
            found.add("list_dir")
            if LOCATE.search(intent):
                located.extend(paths)
                discovery_pending = True
        refers_back = discovery_pending and (FOLLOWUP.search(intent) or READ_ACTION.search(intent))
        indirect = (paths and REFERENCE.search(intent) and index + 1 < len(clauses)
                    and VERIFY_REFERENCE.match(clauses[index + 1].strip()))
        asks_read = (READ_ACTION.search(intent) or EXTRACT_FACT.search(intent) or indirect
                     or (FACT.search(intent) and SOURCE_QUESTION.search(intent))
                     or (refers_back and (FACT.search(intent) or READ_ACTION.search(intent))))
        if ((paths or DOCUMENT.search(intent) or refers_back) and asks_read
                or location and re.search(r"\b(?:quote|extract|what it says|written inside)\b", intent)):
            found.add("read_file")
            sources.extend(paths or (located if refers_back else []))
        if STATUS.search(intent) or intent == "status":
            found.add("mcp_local_status_status")
        active.append(clause)
    return found, sources, " ".join(active)


def intents(prompt: str) -> set[str]:
    return requests(prompt)[0]


@dataclass
class ToolRouterResult:
    tool_definitions: list[dict]
    tool_names: list[str]
    system_addendum: str = ""


class ToolRouter:
    def __init__(self, registry, workspace_path=None, **kwargs):
        self.registry = registry

    async def initialize(self):
        pass

    def query(self, prompt: str) -> ToolRouterResult:
        selected = [name for name in sorted(intents(prompt))
                    if self.registry.has(name)
                    and decide(TOOL_CAPABILITIES.get(name, C.UNKNOWN),
                               connected=self.registry.connected) == Decision.ALLOW]
        return ToolRouterResult([self.registry.get(name).to_schema() for name in selected], selected)
