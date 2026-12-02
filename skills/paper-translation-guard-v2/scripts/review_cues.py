"""Identify narrow bilingual contradictions and clauses that need semantic review."""
import re


BOUND_CUES = (
    ("le", r"\b(?:at most|at or below|no more than|not more than|no greater than|not greater than)\b|最多|至多|不超过|不高于|≤|<="),
    ("ge", r"\b(?:at least|at or above|no less than|not less than|no fewer than)\b|至少|不低于|不少于|≥|>="),
    ("lt", r"(?<!不)(?<!等于)(?<!或)\b(?:less than|below|under)\b|(?<!不)(?<!或)低于|(?<!不)小于|<(?![=])"),
    ("gt", r"\b(?:greater than|above|over)\b|(?<!不)(?<!或)高于|(?<!不)大于|>(?![=])"),
)
BOUNDS = re.compile(
    "|".join(f"(?P<{kind}>{expression})" + r"\s*(?:(?:运行|维持|持续|保持|保留)\s*)?(?=[+-]?(?:\d|\.\d))"
             for kind, expression in BOUND_CUES),
    re.IGNORECASE,
)
BOUND_VALUE = re.compile(r"[+-]?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?")
EN_CHANGE = re.compile(
    r"(?P<negative>\b(?:no|not a|without)\s+)?\b(?:a\s+)?(?:statistically\s+)?"
    r"significant\s+(?P<change>increase|rise|decrease|reduction|decline)\b",
    re.IGNORECASE,
)
ZH_CHANGE = re.compile(r"显著(?:性)?(?:的)?(?P<change>增加|上升|下降|降低|减少)")
ZH_NEGATION = re.compile(r"未(?:观察到|发现|检出|见|出现|达到|能证实)|没有|无显著|不显著")
EN_GROUP = re.compile(
    r"\bgroup\s+(?P<left>[a-z])\b(?P<value>[^.;,]{0,60}?)"
    r"\b(?P<direction>lower|higher|greater|less)\b[^.;,]{0,40}?\bthan\s+group\s+(?P<right>[a-z])\b",
    re.IGNORECASE,
)
ZH_GROUP = re.compile(
    r"(?P<left>[A-Za-z])\s*组(?P<value>[^。；，、]{0,38}?)"
    r"(?P<direction>低于|高于|小于|大于)\s*(?P<right>[A-Za-z])\s*组",
)
COMPLEX = re.compile(r"\b(?:but|however|whereas|although|unless|not|neither)\b|但是|然而|但|除非|并非", re.I)
RESTRICTION = re.compile(
    r"\b(?:only when|only if|provided that|unless|cannot rule out|not necessarily)\b|"
    r"仅(?:在|当|限)|只有|才成立|除非|不能排除|尚不能|不一定", re.I,
)
RISK = {
    "threshold": re.compile(r"\b(?:at least|at most|threshold|no more than|no less than)\b|至少|至多|最多|[≤≥]", re.I),
    "negation_or_significance": re.compile(r"\b(?:no|not|without|significan\w*)\b|未(?:观察|发现|检出|达)|没有|无显著|显著", re.I),
    "comparison": re.compile(r"\b(?:lower|higher|greater|less)\b.{0,45}\bthan\b|低于|高于|大于|小于", re.I),
    "scope_or_exception": RESTRICTION,
}


def bounds(text):
    return [(match.lastgroup, BOUND_VALUE.match(text[match.end():]).group()) for match in BOUNDS.finditer(text)]


def changes(text):
    results = []
    for clause in re.split(r"[。；;.!?！？,，]", text):
        for match in EN_CHANGE.finditer(clause):
            if not match["negative"] and re.search(r"\b(?:not|without|no|cannot|may|might)\b", clause, re.I):
                continue
            change = "increase" if match["change"].lower() in {"increase", "rise"} else "decrease"
            results.append((change, not bool(match["negative"])))
        for match in ZH_CHANGE.finditer(clause):
            if re.search(r"可能|尚未|难以|不能|除非|仅在", clause):
                continue
            change = "increase" if match["change"] in {"增加", "上升"} else "decrease"
            results.append((change, not bool(ZH_NEGATION.search(clause))))
    return results


def comparisons(text):
    if COMPLEX.search(text):
        return []
    results = []
    for pattern in (EN_GROUP, ZH_GROUP):
        for match in pattern.finditer(text):
            left, right = match["left"].upper(), match["right"].upper()
            if left == right or re.search(r"\b(?:no|not|never)\b|不|未", match["value"], re.I):
                continue
            higher = match["direction"].lower() in {"higher", "greater", "高于", "大于"}
            if left > right:
                left, right, higher = right, left, not higher
            results.append(((left, right), higher))
    return results


def review_pair(source, target):
    review = sorted(kind for kind, pattern in RISK.items() if pattern.search(source) or pattern.search(target))
    issues = []
    for kind, rule, key_index in (("threshold", bounds, 1), ("significance_polarity", changes, 0),
                                  ("group_direction", comparisons, 0)):
        original, translated = rule(source), rule(target)
        if len(original) == len(translated) == 1:
            before, after = original[0], translated[0]
            if before[key_index] == after[key_index] and before != after:
                issues.append({"kind": kind, "source": before, "translated": after,
                               "action": "Check the source clause and referents before accepting or changing the translation."})
    return review, issues
