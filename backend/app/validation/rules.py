"""The data quality rules: what each one means, what is done about it, and why."""

from dataclasses import dataclass
from typing import Any, Literal

Action = Literal["fixed", "excluded", "flagged", "held"]


@dataclass(frozen=True)
class Rule:
    title: str
    action: Action
    why: str
    needs_source_fix: bool  # belongs on the list sent back to branches
    lowers_score: bool  # a row with this issue did not arrive clean


RULES: dict[str, Rule] = {
    "R01": Rule(
        "Exact duplicate row",
        "excluded",
        "Every column matches an earlier row. Counting it twice would overstate the totals.",
        True,
        True,
    ),
    "R02": Rule(
        "Amount stored as text",
        "fixed",
        "A spreadsheet total skips these amounts. The value is clear, so it is converted.",
        True,
        True,
    ),
    "R03": Rule(
        "Date stored as text",
        "fixed",
        "Text dates don't sort or filter by month. They are converted to real dates.",
        True,
        True,
    ),
    "R04": Rule(
        "Text date that could be read two ways",
        "flagged",
        "Read using the pattern proven by other dates in the file. Please confirm it.",
        True,
        False,
    ),
    "R05": Rule(
        "Zone name in the wrong case",
        "fixed",
        "The same place would otherwise appear as several zones.",
        True,
        True,
    ),
    "R06": Rule(
        "Gross profit missing",
        "fixed",
        "Gross profit is always revenue minus cost, so it can be calculated exactly.",
        True,
        True,
    ),
    "R07": Rule(
        "Salesperson missing",
        "flagged",
        'The job counts in the totals and is shown as "Unassigned". The name is never guessed.',
        True,
        True,
    ),
    "R08": Rule(
        "Customer missing",
        "flagged",
        'The job counts in the totals and is shown as "Unknown customer".',
        True,
        True,
    ),
    "R09": Rule(
        "Port code has the wrong length",
        "flagged",
        "Sea port codes have five letters. The value is kept, because the right code isn't known.",
        True,
        False,
    ),
    "R10": Rule(
        "LCL job with more than one container",
        "flagged",
        "LCL means sharing one container. The column may count something else, so it is kept.",
        False,
        False,
    ),
    "R11": Rule(
        "One city under several zone codes",
        "flagged",
        "The codes may be separate offices or repeats. They are never merged.",
        False,
        False,
    ),
    "R12": Rule(
        "Gap in the job number sequence",
        "flagged",
        "A job may be missing from the file, so the totals could be too low.",
        True,
        False,
    ),
    "R13": Rule(
        "Same job number with different details",
        "held",
        "It isn't clear which version is right, so every copy is left out until a branch confirms.",
        True,
        True,
    ),
    "R14": Rule(
        "Gross profit doesn't match revenue minus cost",
        "flagged",
        "The calculated value is used. The branch should check its three amounts.",
        True,
        True,
    ),
    "R15": Rule(
        "Value missing, unreadable or not in INR",
        "flagged",
        "The value is left empty, never 0. A job in another currency, or in none, is held.",
        True,
        True,
    ),
    "R16": Rule(
        "Payment dated before its invoice",
        "flagged",
        "The dates can't both be right, so the job is left out of payment-day averages.",
        True,
        True,
    ),
}


@dataclass(frozen=True)
class Issue:
    rule_code: str
    row_number: int | None  # None when the issue is about the whole file
    field: str | None = None
    raw_value: str | None = None
    clean_value: str | None = None
    reason: str = ""
    action: Action | None = None  # when it differs from the rule's usual action
    details: dict[str, Any] | None = None

    @property
    def rule(self) -> Rule:
        return RULES[self.rule_code]

    @property
    def final_action(self) -> Action:
        return self.action or self.rule.action

    @property
    def final_reason(self) -> str:
        return self.reason or self.rule.why
