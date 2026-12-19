from typing import TypedDict


class TriageState(TypedDict, total=False):
    incident: dict          # id, title, body, optional build_id
    auto_approve: bool
    category: str
    service: str
    severity: str
    confidence: float
    attempts: int
    context: dict           # runbooks, service_info, similar_issue, build, logs
    errors: list            # tool errors seen while collecting context
    trace: list             # every tool call made, in order (name and whether it worked)
    steps: list
    draft_comment: str
    approved: bool
    comment_posted: bool
    summary: str
