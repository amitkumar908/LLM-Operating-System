"""Request-local evidence for the two read-only filesystem tools."""
import json
import os
import re
from pathlib import PurePosixPath

from nanobot.agent.tool_router import LOCATE, PATH, SOURCE, positive_clauses, requests
from nanobot.permissions.workspace import OUTPUT

INVENTORY = re.compile(r"\b(?:inventory|list|enumerate|names|filenames|which files|what files|entries|kaun\s*si files|andar)\b", re.I)
ROLE_QUESTION = re.compile(r"\b(?:own(?:s|er|ership)?|assigned|responsib\w*|zimma|zimmedar)\b", re.I)
FILTERED = re.compile(r"\b(?:only|except|exclude|matching|starting|ending|largest|newest|oldest|first \d+)\b|\*\.", re.I)
REFRESH = re.compile(r"\b(?:again|reread|re-read|refresh|twice|changes?|changed|updated)\b", re.I)


def mentions_name(answer, name):
    return re.search(r"(?<![\w.-])" + re.escape(name) + r"(?![\w-]|\.[\w.])", answer) is not None


def path_key(value):
    return os.path.normcase(os.path.normpath(value.replace("\\", "/")))


# Directory operands must occupy a path position. A noun after "directory" may
# describe the requested output (inventory, tree, names), rather than a location.
OPERAND = r"""(?:[\x60"']([^\x60"'\n]+)[\x60"']|([\w.-]+(?:[/\\][\w.-]+)*[/\\]?))"""
DIRECTORY_ARGUMENT = re.compile(
    r"\b(?:under|inside|within|in|folder named|directory named|ls|dir)\s+(?:the\s+)?" + OPERAND, re.I)
DIRECT_LIST = re.compile(r"^(?:(?:please|can you)\s+)?(?:list|show|enumerate)\s+(?:the\s+)?"
                         r"(?:(?:folder|directory)\s+)?" + OPERAND + r"(?:\s+(?:folder|directory))?$", re.I)
DIRECTORY_NOUN = re.compile(r"^(?:this|that|the|my|current|here|root|directory|folder|workspace|files?|entries|"
                            r"inventory|listing|contents|names|filenames|tree|all|each|every|in|inside)\Z", re.I)


def directory_targets(prompt, sources, locating):
    targets = set()
    for clause in positive_clauses(prompt):
        if "list_dir" not in requests(clause)[0]:
            continue
        # A named document in a second instruction cannot become a directory operand.
        text = SOURCE.sub("~", clause).strip(" ,")
        for pattern in (DIRECTORY_ARGUMENT, DIRECT_LIST):
            for match in pattern.finditer(text):
                quoted, bare = match.groups()
                if quoted or not DIRECTORY_NOUN.fullmatch(bare):
                    targets.add(path_key(quoted or bare))
        for bare in re.findall(r"(?<![\w./\\])([\w.-]+(?:[/\\][\w.-]+)*)[/\\](?=[\s.,;!?]|$)", text):
            targets.add(path_key(bare))
    if locating and not targets:
        targets.update(path_key(str(PurePosixPath(p.replace("\\", "/")).parent)) for p in sources)
    return targets or {path_key(".")}


FILE_REFERENCE = re.compile(r"(?<![\w./\\-])(?:[\w.-]+[/\\])*[\w-]+\.[A-Za-z][\w-]*\b")
CITATION = re.compile(r"(?:\[[^\]]+\]\([^)]+\)|\[\d+\]|\b(?:sources?|citations?|references?)\s*:|"
                      r"\b(?:according to|as (?:stated|reported|documented) in|I (?:opened|read|checked))\b)", re.I)


class TurnEvidence:
    def __init__(self, prompt, tools):
        self.required = set(tools)
        _, sources, positive = requests(prompt)
        self.paths = {path_key(source): source for source in sources} if "read_file" in tools else {}
        intent = PATH.sub("file", positive)
        self.inventory = ("list_dir" in tools and not FILTERED.search(intent)
                          and (INVENTORY.search(intent) or ("read_file" not in tools and not LOCATE.search(intent))))
        self.locating = "list_dir" in tools and bool(LOCATE.search(intent))
        self.role_question = bool(ROLE_QUESTION.search(intent))
        self.repaired_operation = None
        stem = re.fullmatch(r"\s*(?:read|open)\s+([\w-]+)[.!]?\s*", positive, re.I)
        self.stem = path_key(stem[1]) if stem else None
        self.directories = directory_targets(prompt, sources, self.locating)
        self.mentions = {path_key(a or b) for a, b in SOURCE.findall(prompt)}
        self.positive = positive.casefold()
        self.refresh = REFRESH.search(intent)
        self.seen = set()
        self.read = {}
        self.listings = {}
        self.incomplete_listings = set()
        self.sources = {}
        self.repair = False

    def observe(self, call, result, complete, reused):
        name, args = call.name, call.arguments
        self.seen.add(name)
        if name in {"read_file", "list_dir"}:
            self.sources[call.id] = {"tool": name, "path": args["path"], "complete": complete, "reused": reused}
        if name == "read_file" and not reused:
            self.read[path_key(args["path"])] = result if complete else None
        if name == "list_dir":
            path = args["path"]
            if complete:
                self.listings[path] = result
                self.incomplete_listings.discard(path)
            else:
                self.listings.pop(path, None)
                self.incomplete_listings.add(path)

    def permits_target(self, call):
        if call.name == "read_file":
            key = path_key(call.arguments["path"])
            if self.paths:
                return key in self.paths
            if self.stem and os.path.splitext(key)[0] == self.stem:
                return True
            excluded = {os.path.basename(p) for p in self.mentions}
            candidates = {path_key(os.path.join(folder, entry)) for folder, listing in self.listings.items()
                          for entry in listing.splitlines() if PATH.fullmatch(entry) and path_key(entry) not in excluded}
            if re.search(r"\b(?:only|sole|single) (?:file|document)\b", self.positive):
                return candidates == {key}
            # Discovery grants a name observation. An implicitly requested read also needs
            # a unique source identified by the user and the listing.
            matches = {p for p in candidates if mentions_name(self.positive, os.path.splitext(os.path.basename(p))[0].casefold())}
            return matches == {key}
        if call.name == "list_dir":
            return path_key(call.arguments["path"]) in self.directories
        return True

    def skipped_operation(self):
        """Only repair a single explicit read, or locate a file whose path was verified by a read."""
        missing_tools, missing_paths = self.missing()
        if len(self.paths) != 1 or self.refresh:
            return None
        key, path = next(iter(self.paths.items()))
        relative = PurePosixPath(path.replace("\\", "/"))
        if relative.is_absolute() or ".." in relative.parts or ":" in path:
            return None
        if missing_tools <= {"read_file"} and missing_paths == {key}:
            return "read_file", path
        if self.locating and missing_tools == {"list_dir"} and key in self.read:
            return "list_dir", str(relative.parent)
        return None

    def with_sources(self, context, limit):
        """Keep data in the tool role, with one compact source index for multi-operation synthesis."""
        if len(self.sources) < 2 or context[-1]["role"] != "tool":
            return context
        sources = json.dumps(self.sources, ensure_ascii=False, separators=(",", ":"))
        last = {**context[-1], "content": context[-1]["content"] + "\nObserved sources by call ID: " + sources}
        return [*context[:-1], last] if len(last["content"]) <= limit else context

    def missing(self):
        return self.required - self.seen, self.paths.keys() - self.read.keys()

    def ready(self, reused):
        missing_tools, missing_paths = self.missing()
        identified = bool(self.paths) or self.required == {"list_dir"}
        return bool(self.seen) and not missing_tools and not missing_paths and (bool(reused) or (not self.refresh and identified))

    def unattributed(self, answer):
        if len(self.paths) < 2:
            return []
        return [display for key, display in self.paths.items() if key in self.read
                and not mentions_name(answer.casefold(), display.casefold())
                and not (self.read[key] and self.read[key] in answer)]

    def partial(self):
        missing_tools, missing_paths = self.missing()
        pending = [self.paths[key] for key in sorted(missing_paths)]
        pending += [tool for tool in sorted(missing_tools) if tool != "read_file" or not pending]
        if pending:
            return "Partial result. Missing workspace evidence for " + ", ".join(pending) + "."
        return "Partial result. The observations were collected, but I could not finish the requested answer."

    def source_excerpt(self):
        parts = []
        for key, value in self.read.items():
            label = next(s["path"] for s in self.sources.values()
                         if s["tool"] == "read_file" and path_key(s["path"]) == key)
            if value is None:
                parts.append(f"{label} (incomplete observation)")
            else:
                excerpt = value[:700] + (" [excerpt]" if len(value) > 700 else "")
                parts.append(label + "\n" + "\n".join("> " + line for line in excerpt.splitlines()))
        return "\n\n".join(parts)

    def grounded(self, answer):
        # Listings attest to names only. The application renders inventory and
        # source-labelled excerpts itself when it cannot validate attribution.
        refs = {path_key(a or b) for a, b in SOURCE.findall(answer)}
        refs.update(path_key(m[0]) for m in FILE_REFERENCE.finditer(answer))
        if self.required == {"list_dir"} and self.inventory and self.listings:
            return ""
        if not self.required and not CITATION.search(answer):
            return answer
        unread = self.mentions - self.read.keys()
        for folder, listing in self.listings.items():
            unread.update(path_key(os.path.join(folder, name)) for name in listing.splitlines()
                          if path_key(os.path.join(folder, name)) not in self.read)
        read_stems = {os.path.splitext(os.path.basename(path))[0].casefold() for path in self.read}
        excluded_stems = {os.path.splitext(os.path.basename(path))[0].casefold() for path in unread} - read_stems
        ambiguous_claim = any(mentions_name(answer.casefold(), stem) for stem in excluded_stems if stem)
        if len(self.read) > 1 and all(self.read.values()):
            verbatim = " ".join(self.read.values())
            if answer.startswith(verbatim):
                # Preserve a verbatim multi-source answer and discard any unverified suffix.
                labels = [s["path"] for s in self.sources.values() if s["tool"] == "read_file" and not s["reused"]]
                return verbatim + "\n\nSource order: " + ", ".join(dict.fromkeys(labels))
        if not (refs - self.read.keys() or ambiguous_claim or CITATION.search(answer) or len(self.read) > 1):
            return answer
        excerpt = self.source_excerpt()
        if excerpt:
            return "Verified file observations\n" + excerpt
        return "I have no verified file contents to support that attribution."

    def render(self, answer, *, model_answer=True):
        if model_answer:
            answer = self.grounded(answer)
        if self.locating:
            for key, source in self.paths.items():
                relative = PurePosixPath(source.replace("\\", "/"))
                listing = next((v for p, v in self.listings.items() if path_key(p) == path_key(str(relative.parent))), "")
                if key in self.read and relative.name in listing.splitlines() and not mentions_name(answer, source):
                    answer += "\n\nLocated: " + source
        if not self.inventory:
            return answer[:OUTPUT]
        for path, listing in self.listings.items():
            # Match whole observed entries, so e.g. red.txt is not satisfied by infrared.txt.
            names = listing.splitlines()
            if not all(mentions_name(answer, name) for name in names):
                answer = (answer + "\n\n" if answer else "") + f"Directory listing ({path})\n" + listing
        if self.incomplete_listings:
            answer += "\n\nPartial inventory. The directory observation exceeded the processing limit."
        if len(answer) > OUTPUT:
            marker = "\n[Partial result: display limit reached]"
            return answer[:OUTPUT - len(marker)] + marker
        return answer
